"""Feature factory pipeline: baseline -> blueprint variants -> synthesis -> validation matrix -> Harbor packages."""
from __future__ import annotations

import hashlib
import json
import random
import re
import subprocess
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path

from ..runner import Runner
from . import harbor
from .blueprints import ALL
from .blueprints.base import Blueprint, Variant, apply_edits
from .mutate import mutants

VERSION = "0.2.0"


def git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, check=True).stdout


@dataclass
class Repo:
    path: Path
    url: str
    python: str
    base_ref: str = ""

    @property
    def base_commit(self) -> str:
        return git(self.path, "rev-parse", "HEAD").strip()

    def clean(self) -> None:
        git(self.path, "checkout", "--", ".")
        git(self.path, "clean", "-fdq", "src", "tests")

    def assert_clean(self) -> None:
        dirty = [l for l in git(self.path, "status", "--porcelain").splitlines() if not l.startswith("??")]
        if dirty:
            raise RuntimeError(f"working tree not clean: {dirty}")


@dataclass
class Report:
    base_commit: str = ""
    base_ref: str = ""
    baseline: dict = field(default_factory=dict)
    tasks: list[dict] = field(default_factory=list)
    rejected: list[dict] = field(default_factory=list)
    timings: dict = field(default_factory=dict)


class Factory:
    def __init__(self, repo: Repo, out: Path, seed: int = 7, mutant_limit: int = 30, log=print):
        self.repo, self.out, self.seed, self.mutant_limit, self.log = repo, out, seed, mutant_limit, log
        self.runner = Runner(repo.python, timeout=900)
        self.report = Report()

    # ---- baseline -------------------------------------------------------------------------
    def baseline(self) -> set[str]:
        """Run the existing suite 3x at the base commit; P2P = tests that pass every time."""
        self.repo.assert_clean()
        runs = [self.runner.run(self.repo.path, extra_args=["-m", "not stress", "tests"]) for _ in range(3)]
        passed = set.intersection(*(r.passed() for r in runs))
        allids = set().union(*(r.outcomes for r in runs))
        flaky = sorted(set.union(*(r.passed() for r in runs)) - passed)
        failing = sorted(n for n in allids if n not in passed and n not in flaky and not n.startswith("__collection__"))
        self.report.base_commit = self.repo.base_commit
        self.report.base_ref = self.repo.base_ref
        self.report.baseline = {"stable_passing": len(passed), "flaky": flaky, "not_passing_here": failing,
                                "skipped_or_other": len(allids) - len(passed) - len(flaky) - len(failing),
                                "suite_seconds": round(sum(r.seconds for r in runs) / 3, 2)}
        self.log(f"baseline {self.report.base_commit[:12]}: {len(passed)} stable passing, {len(flaky)} flaky, "
                 f"{len(failing)} not passing in this environment")
        return passed

    # ---- helpers --------------------------------------------------------------------------
    def run_feature(self, test_src: str) -> dict[str, str]:
        with tempfile.TemporaryDirectory() as td:
            (Path(td) / "test_feature.py").write_text(test_src)
            r = self.runner.run(Path(td), extra_args=["--rootdir", td, "test_feature.py"])
            out = {k: v["outcome"] for k, v in r.outcomes.items()}
            if not out and r.collection_errors == []:
                out = {"__collection__::test_feature.py": "error"}
            return out

    def diff(self) -> str:
        return git(self.repo.path, "diff", "--no-color", "--no-ext-diff")

    # ---- per variant ----------------------------------------------------------------------
    def build(self, bp: Blueprint, v: Variant, p2p: set[str]) -> dict | None:
        key = f"{bp.name}/{v.slug}"
        t0 = time.time()
        self.repo.assert_clean()
        tests = bp.tests(v)
        instruction = bp.instruction(v)
        ev: dict = {"blueprint": bp.name, "variant": v.slug}

        # 1. nop: feature tests must fail on the untouched repository
        base = self.run_feature(tests)
        f2p = sorted(k for k in base if not k.startswith("__collection__"))
        if not f2p:
            # collection itself fails at baseline (e.g. import of the new name); collect ids after oracle
            pass
        # 2. oracle: apply reference implementation
        try:
            touched = apply_edits(self.repo.path, bp.edits(v))
            patch = self.diff()
            oracle = self.run_feature(tests)
            oracle2 = self.run_feature(tests)
            reg = self.runner.run(self.repo.path, extra_args=["-m", "not stress", "tests"])
        finally:
            pass
        try:
            f2p = sorted(k for k in oracle if not k.startswith("__collection__"))
            not_passing = [k for k in f2p if oracle.get(k) != "passed"]
            if not f2p or not_passing:
                return self._reject(key, "oracle_fails_feature_tests", not_passing[:5] or ["no tests collected"])
            if oracle != oracle2:
                return self._reject(key, "nondeterministic_feature_tests", [])
            reg_broken = sorted(n for n in p2p if reg.status(n) != "passed")
            if reg_broken:
                return self._reject(key, "reference_breaks_regressions", reg_broken[:5])
            base_passing = [k for k in f2p if base.get(k) == "passed"]
            if base_passing:
                return self._reject(key, "feature_tests_pass_without_feature", base_passing[:5])

            # 3. mutation testing on the lines the reference adds
            mres = self.mutation(tests, patch, f2p)
        finally:
            self.repo.clean()
        self.repo.assert_clean()
        if mres["total"] and mres["killed"] / mres["total"] < 0.6:
            return self._reject(key, "weak_tests_mutation_score_below_0.6", [mres["score"]])

        task_id = f"click-{bp.name}-{hashlib.sha256((key + patch + tests).encode()).hexdigest()[:8]}"
        meta = {"family": bp.family, "blueprint": bp.name, "variant": v.slug, "axes": v.axes, "seed": self.seed,
                "difficulty": v.difficulty, "generator_version": VERSION, "base_ref": self.repo.base_ref}
        p2p_sorted = sorted(p2p)
        harbor.write_task(self.out / "tasks", task_id=task_id, title=v.title, instruction=instruction, patch=patch,
                          feature_tests=tests, f2p=f2p, p2p=p2p_sorted, meta=meta, repo_url=self.repo.url,
                          base_commit=self.report.base_commit, pytest_version="9.2.0")
        added = sum(1 for l in patch.splitlines() if l.startswith("+") and not l.startswith("+++"))
        rec = {"task_id": task_id, "title": v.title, "blueprint": bp.name, "family": bp.family,
               "extension_point": bp.extension_point, "variant": v.slug, "axes": v.axes, "difficulty": v.difficulty,
               "touched_files": touched, "patch_added_lines": added, "fail_to_pass": len(f2p),
               "pass_to_pass": len(p2p_sorted),
               "validation": {"nop_feature_failing": sum(1 for k in f2p if base.get(k) != "passed"),
                              "nop_feature_total": len(f2p),
                              "nop_collection_error": any(k.startswith("__collection__") for k in base),
                              "oracle_feature_passing": len(f2p), "oracle_regressions_passing": len(p2p_sorted),
                              "oracle_repeat_identical": True, "mutation": mres,
                              "expected_reward_nop": 0.0, "expected_reward_oracle": 1.0},
               "seconds": round(time.time() - t0, 1)}
        self.report.tasks.append(rec)
        self.log(f"  + {task_id}  F2P={len(f2p)}  mutants killed {mres['killed']}/{mres['total']}")
        return rec

    def mutation(self, tests: str, patch: str, f2p: list[str]) -> dict:
        added: dict[str, set[int]] = {}
        cur, ln = None, 0
        for line in patch.splitlines():
            if line.startswith("+++ b/"):
                cur = line[6:]
            elif line.startswith("@@"):
                ln = int(re.search(r"\+(\d+)", line).group(1)) - 1
            elif cur and line.startswith("+"):
                ln += 1
                added.setdefault(cur, set()).add(ln)
            elif cur and not line.startswith("-"):
                ln += 1
        cands = []
        for f, lines in added.items():
            if not f.endswith(".py"):
                continue
            src = (self.repo.path / f).read_text()
            # skip docstring-only lines: mutating them cannot change behaviour
            cands += mutants(f, src, lines, limit=self.mutant_limit)
        cands = cands[: self.mutant_limit]
        killed, survived, invalid, shares = 0, [], 0, []
        for m in cands:
            p = self.repo.path / m.file
            orig = p.read_text()
            try:
                p.write_text(m.source)
                res = self.run_feature(tests)
                if any(k.startswith("__collection__") for k in res) and len(res) == 1:
                    invalid += 1
                    continue
                share = sum(1 for k in f2p if res.get(k) == "passed") / len(f2p)
                shares.append(round(share, 4))
                if share < 1:
                    killed += 1
                else:
                    survived.append({"file": m.file, "line": m.line, "op": m.op})
            finally:
                p.write_text(orig)
        total = killed + len(survived)
        return {"total": total, "killed": killed, "invalid": invalid,
                "score": round(killed / total, 3) if total else None, "survivors": survived[:10],
                "mutant_rewards": shares}

    def _reject(self, key: str, reason: str, detail: list) -> None:
        self.report.rejected.append({"variant": key, "reason": reason, "detail": [str(d) for d in detail]})
        self.log(f"  - {key}: {reason} {detail[:2]}")
        return None

    # ---- run ------------------------------------------------------------------------------
    def run(self, only: list[str] | None = None) -> Report:
        t0 = time.time()
        p2p = self.baseline()
        self.report.timings["baseline"] = round(time.time() - t0, 1)
        rng = random.Random(self.seed)
        for bp_cls in ALL:
            bp = bp_cls()
            if only and bp.name not in only:
                continue
            ok, why = bp.applicable(self.repo.path)
            if not ok:
                self._reject(bp.name, "blueprint_not_applicable_at_base_commit", [why])
                continue
            self.log(f"[{bp.name}] {bp.extension_point}")
            for v in bp.variants(rng):
                try:
                    self.build(bp, v, p2p)
                except Exception as e:  # never leave the repo modified
                    self.repo.clean()
                    self._reject(f"{bp.name}/{v.slug}", "generator_error", [repr(e)[:300]])
        self.report.timings["total"] = round(time.time() - t0, 1)
        (self.out).mkdir(parents=True, exist_ok=True)
        (self.out / "factory_report.json").write_text(json.dumps(self.report.__dict__, indent=1))
        return self.report
