"""End-to-end: candidates -> validation gates -> statements -> exported tasks."""
from __future__ import annotations

import difflib
import hashlib
import json
import random
import re
import time
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from . import statement as st
from .candidate import Candidate
from .coverage_map import build_line_map
from .difficulty import features
from .runner import Runner
from .strategies import history, mutation, removal
from .target import Target, patched

FAILED = {"failed", "error"}


def udiff(rel: str, a: str | None, b: str | None) -> str:
    a_lines = (a or "").splitlines(keepends=True)
    b_lines = (b or "").splitlines(keepends=True)
    fa = f"a/{rel}" if a is not None else "/dev/null"
    fb = f"b/{rel}" if b is not None else "/dev/null"
    d = "".join(difflib.unified_diff(a_lines, b_lines, fa, fb))
    if d and not d.endswith("\n"):
        d += "\n\\ No newline at end of file\n"
    return f"diff --git a/{rel} b/{rel}\n" + d if d else ""


def changed_lines(patch: str) -> int:
    return sum(1 for l in patch.splitlines() if (l.startswith("+") or l.startswith("-")) and not l.startswith(("+++", "---")))


@dataclass
class GateStats:
    generated: Counter = field(default_factory=Counter)
    rejected: Counter = field(default_factory=Counter)
    accepted: Counter = field(default_factory=Counter)

    def to_dict(self):
        return {"generated": dict(self.generated), "rejected": dict(self.rejected), "accepted": dict(self.accepted)}


def _examples(t: Target, f2p: list[str], name: str, limit: int = 4) -> list[str]:
    seen, out = set(), []
    for nid in f2p:
        tf = t.path / nid.split("::")[0]
        if not tf.exists() or tf in seen:
            continue
        seen.add(tf)
        for line in tf.read_text().splitlines():
            s = line.strip()
            if s.startswith(("assert", "self.assert")) and re.search(rf"\b{re.escape(name)}\(", s) and len(s) < 160:
                out.append(s)
                if len(out) >= limit:
                    return out
    return out


def _interface(t: Target, c: Candidate, f2p: list[str]) -> tuple[list[str], list[str]]:
    """Public API (signatures + docstrings) introduced by the change and used by the hidden tests."""
    import ast
    test_text = ""
    for nid in {n.split("::")[0] for n in f2p}:
        fp = t.path / nid
        if fp.exists():
            test_text += fp.read_text()
    blocks, raw_lines = [], []
    for rel, broken in c.broken.items():
        fp = t.path / rel
        if not fp.exists():
            continue
        new_src = fp.read_text()
        new_lines = new_src.splitlines()
        old = set((broken or "").splitlines())
        added = {i + 1 for i, l in enumerate(new_lines) if l not in old}
        tree = ast.parse(new_src)
        parents = {}
        for par in ast.walk(tree):
            for ch in ast.iter_child_nodes(par):
                parents[ch] = par
        for node in ast.walk(tree):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                continue
            if node.lineno not in added or node.name.startswith("_"):
                continue
            if not re.search(rf"\b{re.escape(node.name)}\b", test_text):
                continue
            end = node.body[0].lineno - 1
            start = min([d.lineno for d in node.decorator_list] + [node.lineno])
            sig = new_lines[start - 1:end]
            doc = ast.get_docstring(node)
            raw_lines += sig
            if doc:
                d0 = node.body[0]
                raw_lines += new_lines[d0.lineno - 1:d0.end_lineno]
            import textwrap
            block = textwrap.dedent("\n".join(sig))
            if isinstance(node, ast.ClassDef):
                fields = [new_lines[n.lineno - 1].strip() for n in node.body
                          if isinstance(n, ast.AnnAssign) and n.lineno in added]
                raw_lines += fields
                block += "".join(f"\n    {f}" for f in fields)
            if doc:
                block += f'\n    """{doc}"""'
            par = parents.get(node)
            label = f"{par.name}.{node.name}" if isinstance(par, ast.ClassDef) else node.name
            blocks.append(f"# {rel} :: {label}\n" + block)
    return blocks, raw_lines


def _class_doc(t: Target, c: Candidate) -> str | None:
    import ast
    if "." not in c.symbol:
        return None
    cls = c.symbol.split(".")[-2]
    try:
        tree = ast.parse((t.path / c.file).read_text())
    except (SyntaxError, OSError):
        return None
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef) and node.name == cls:
            return ast.get_docstring(node)
    return None


class Pipeline:
    def __init__(self, t: Target, out_dir: Path, seed: int = 7, log=print):
        self.t, self.out, self.seed, self.log = t, Path(out_dir), seed, log
        self.runner = Runner(t.python, t.test_args, timeout=t.timeout)
        self.stats = GateStats()
        self.timings: dict[str, float] = {}

    # ---- baseline -------------------------------------------------------------------------
    def baseline(self, repeats: int = 3):
        t0 = time.time()
        runs = [self.runner.run(self.t.path) for _ in range(repeats)]
        all_ids = set().union(*(r.outcomes.keys() for r in runs))
        stable_pass, flaky = set(), set()
        for nid in all_ids:
            outs = {r.status(nid) for r in runs}
            if len(outs) > 1:
                flaky.add(nid)
            elif outs == {"passed"}:
                stable_pass.add(nid)
        self.stable_pass, self.flaky = stable_pass, flaky
        self.suite_seconds = sum(r.seconds for r in runs) / repeats
        self.timings["baseline"] = time.time() - t0
        self.log(f"[{self.t.name}] baseline: {len(stable_pass)} stable passing, {len(flaky)} flaky, "
                 f"{self.suite_seconds:.1f}s/run")
        if runs[0].collection_errors:
            self.log(f"[{self.t.name}] WARNING collection errors at HEAD: {runs[0].collection_errors[:3]}")

    # ---- validation -----------------------------------------------------------------------
    def validate(self, c: Candidate) -> dict | None:
        rel_tests = sorted((c.relevant_tests or set()) & self.stable_pass) if c.relevant_tests is not None else None
        if c.relevant_tests is not None and not rel_tests:
            self.stats.rejected["no_stable_covering_tests"] += 1
            return None
        with patched(self.t.path, c.broken):
            r1 = self.runner.run(self.t.path, rel_tests)
            if r1.timed_out:
                self.stats.rejected["timeout"] += 1
                return None
            if r1.collection_errors and not self._allowed_collection(c, r1):
                self.stats.rejected["breaks_import_or_collection"] += 1
                return None
            quick_fail = {n for n in (rel_tests or self.stable_pass) if r1.status(n) in FAILED or r1.status(n) == "missing"}
            if not quick_fail:
                self.stats.rejected["no_failing_test (equivalent or untested change)"] += 1
                return None
            full1 = self.runner.run(self.t.path)
            full2 = self.runner.run(self.t.path)
        f1 = {n for n in self.stable_pass if full1.status(n) != "passed"}
        f2 = {n for n in self.stable_pass if full2.status(n) != "passed"}
        if f1 != f2:
            self.stats.rejected["nondeterministic_failures"] += 1
            return None
        if full1.collection_errors and not self._allowed_collection(c, full1):
            self.stats.rejected["breaks_import_or_collection"] += 1
            return None
        if len(f1) > 0.5 * len(self.stable_pass):
            self.stats.rejected["too_destructive (>50% of suite fails)"] += 1
            return None
        f2p = sorted(f1)
        p2p = sorted(self.stable_pass - f1)
        failures = [(n, full1.outcomes.get(n, {}).get("message", "")) for n in f2p]
        # reference check: restored tree passes the F2P tests again
        ref = self.runner.run(self.t.path, f2p)
        if any(ref.status(n) != "passed" for n in f2p):
            self.stats.rejected["reference_does_not_restore"] += 1
            return None
        return {"f2p": f2p, "p2p": p2p, "failures": failures, "broken_seconds": full1.seconds}

    @staticmethod
    def _allowed_collection(c: Candidate, r) -> bool:
        """A replayed feature commit may legitimately make its *own* new tests uncollectable."""
        if c.kind != "history":
            return False
        own = set(c.meta.get("test_files", []))
        errs = [e.split("::", 1)[1] for e in r.collection_errors]
        return bool(errs) and all(e in own for e in errs)

    # ---- task assembly --------------------------------------------------------------------
    def assemble(self, c: Candidate, v: dict) -> dict | None:
        h = int(hashlib.sha256(c.key.encode()).hexdigest(), 16)
        hint = "function"
        if c.kind == "mutation":
            hint = ["function", "function", "file", "file", "none"][h % 5]
        if c.kind == "removal":
            ex = _examples(self.t, v["f2p"], c.symbol.split(".")[-1])
            class_doc = _class_doc(self.t, c)
            if not (c.meta.get("docstring") or ex or class_doc):
                self.stats.rejected["underspecified (no docstring, examples or class context)"] += 1
                return None
            text = st.removal(c, v["f2p"], ex, class_doc)
            secrets = [c.meta["removed_code"]]
        elif c.kind == "mutation":
            text = st.mutation(c, v["failures"], hint)
            secrets = [c.meta["original_segment"]] if len(c.meta["original_segment"]) >= 8 else []
            if secrets and secrets[0].replace(" ", "") in text.replace(" ", ""):
                self.stats.rejected["statement_leaks_solution"] += 1
                return None
        else:
            hint = ["file", "file", "none"][h % 3]
            iface, iface_lines = _interface(self.t, c, v["f2p"])
            body = (c.meta.get("body") or "").strip()
            has_msgs = any(st._clean_msg(m) for _, m in v["failures"])
            if len(body) < 60 and not iface and not has_msgs:
                self.stats.rejected["underspecified (no docstring, examples or class context)"] += 1
                return None
            text = st.history(c, v["f2p"], hint, iface, v["failures"])
            secrets = []
        broken_patch = "".join(udiff(f, (self.t.path / f).read_text() if (self.t.path / f).exists() else None, b)
                               for f, b in c.broken.items())
        solution_patch = "".join(udiff(f, b, (self.t.path / f).read_text() if (self.t.path / f).exists() else None)
                                 for f, b in c.broken.items())
        if c.kind == "history":
            allowed = {re.sub(r"\s+", "", x) for x in iface_lines}
            secrets = ["\n".join(l[1:] for l in solution_patch.splitlines()
                                 if l.startswith("+") and not l.startswith("+++") and re.sub(r"\s+", "", l[1:]) not in allowed)]
        hits = st.leaks(text, secrets)
        if hits:
            self.stats.rejected["statement_leaks_solution"] += 1
            return None
        tid = f"{self.t.name}__{c.kind}-{hashlib.sha256((c.key + solution_patch).encode()).hexdigest()[:10]}"
        diff = features(c.kind, changed_lines(solution_patch), len(v["f2p"]), len(c.broken),
                        c.meta.get("cyclomatic", 1), hint)
        return {
            "instance_id": tid, "repo": self.t.url, "repo_name": self.t.name, "base_commit": self.t.head,
            "kind": c.kind, "file": c.file, "symbol": c.symbol, "problem_statement": text,
            "broken_patch": broken_patch, "patch": solution_patch,
            "FAIL_TO_PASS": v["f2p"], "PASS_TO_PASS": v["p2p"], "difficulty": diff,
            "meta": {k: v2 for k, v2 in c.meta.items() if k not in ("removed_code", "docstring")},
            "license": self.t.license, "generator": "repomint", "seed": self.seed,
        }

    # ---- main -----------------------------------------------------------------------------
    def run(self, budget: dict[str, int], max_tasks: dict[str, int]) -> list[dict]:
        self.t.assert_clean()
        self.baseline()
        t0 = time.time()
        line_map = build_line_map(self.t)
        self.timings["coverage_map"] = time.time() - t0
        rng = random.Random(self.seed)
        pools = {
            "removal": removal.generate(self.t, line_map),
            "mutation": mutation.generate(self.t, line_map, seed=self.seed),
            "history": history.generate(self.t),
        }
        tasks: list[dict] = []
        seen_f2p: set[tuple] = set()
        for kind, pool in pools.items():
            pool = sorted(pool, key=lambda c: c.key)
            rng.shuffle(pool)
            self.stats.generated[kind] = len(pool)
            tried = 0
            t1 = time.time()
            for c in pool:
                if self.stats.accepted[kind] >= max_tasks.get(kind, 0) or tried >= budget.get(kind, 0):
                    break
                tried += 1
                v = self.validate(c)
                if v is None:
                    continue
                sig = (c.kind, c.symbol, tuple(v["f2p"]))
                if sig in seen_f2p:
                    self.stats.rejected["duplicate_behaviour"] += 1
                    continue
                task = self.assemble(c, v)
                if task is None:
                    continue
                seen_f2p.add(sig)
                self.stats.accepted[kind] += 1
                tasks.append(task)
                self.log(f"[{self.t.name}] + {task['instance_id']} ({kind}, {c.symbol}, F2P={len(v['f2p'])}, "
                         f"{task['difficulty']['tier']})")
            self.stats.generated[f"{kind}_validated_attempts"] = tried
            self.timings[f"validate_{kind}"] = time.time() - t1
        self.t.assert_clean()
        return tasks

    def summary(self) -> dict:
        return {"target": self.t.name, "repo": self.t.url, "base_commit": self.t.head,
                "stable_passing_tests": len(self.stable_pass), "flaky_tests": sorted(self.flaky),
                "suite_seconds": round(self.suite_seconds, 2), "gates": self.stats.to_dict(),
                "timings_s": {k: round(v, 1) for k, v in self.timings.items()}}
