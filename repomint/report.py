"""Compute variation/validation metrics for a minted set and export the static dashboard data."""
from __future__ import annotations

import itertools
import json
import math
import re
from collections import Counter
from pathlib import Path


def entropy(counter: Counter) -> float:
    n = sum(counter.values())
    return -sum((c / n) * math.log2(c / n) for c in counter.values() if c) if n else 0.0


def _tokens(text: str) -> set[str]:
    return set(re.findall(r"[a-zA-Z_][a-zA-Z0-9_]{2,}", text.lower()))


def metrics(tasks: list[dict]) -> dict:
    kinds = Counter(t["kind"] for t in tasks)
    repos = Counter(t["repo_name"] for t in tasks)
    tiers = Counter(t["difficulty"]["tier"] for t in tasks)
    hints = Counter(t["difficulty"]["hint_level"] for t in tasks)
    ops = Counter(t["meta"].get("operator", "").split(":")[0] for t in tasks if t["kind"] == "mutation")
    symbols = {(t["repo_name"], t["symbol"]) for t in tasks}
    files = {(t["repo_name"], t["file"]) for t in tasks}
    toks = [_tokens(t["problem_statement"]) for t in tasks]
    sims = [len(a & b) / len(a | b) for a, b in itertools.combinations(toks, 2) if a | b]
    patch_lines = sorted(t["difficulty"]["patch_lines"] for t in tasks)
    f2p = sorted(t["difficulty"]["n_fail_to_pass"] for t in tasks)
    med = lambda xs: xs[len(xs) // 2] if xs else 0
    return {
        "n_tasks": len(tasks), "by_kind": dict(kinds), "by_repo": dict(repos), "by_tier": dict(tiers),
        "by_hint_level": dict(hints), "mutation_operators": dict(ops),
        "unique_symbols": len(symbols), "unique_files": len(files),
        "entropy_bits": {"kind": round(entropy(kinds), 3), "repo": round(entropy(repos), 3),
                         "tier": round(entropy(tiers), 3), "operator": round(entropy(ops), 3)},
        "statement_jaccard_mean": round(sum(sims) / len(sims), 3) if sims else None,
        "patch_lines_median": med(patch_lines), "patch_lines_max": max(patch_lines) if patch_lines else 0,
        "fail_to_pass_median": med(f2p), "fail_to_pass_max": max(f2p) if f2p else 0,
    }


def export_site(out_dir: Path, site_dir: Path, extra: dict | None = None) -> dict:
    out_dir, site_dir = Path(out_dir), Path(site_dir)
    tasks = [json.loads(l) for l in open(out_dir / "tasks.jsonl")]
    run = json.loads((out_dir / "run.json").read_text())
    selfcheck = json.loads((out_dir / "selfcheck.json").read_text()) if (out_dir / "selfcheck.json").exists() else None
    m = metrics(tasks)
    data = site_dir / "data"
    data.mkdir(parents=True, exist_ok=True)
    sc = {r["instance_id"]: r for r in (selfcheck or {}).get("rows", [])}
    index = []
    for t in tasks:
        r = sc.get(t["instance_id"], {})
        index.append({k: t[k] for k in ("instance_id", "repo_name", "repo", "base_commit", "kind", "file", "symbol",
                                         "problem_statement", "broken_patch", "patch", "FAIL_TO_PASS", "difficulty")}
                     | {"n_pass_to_pass": len(t["PASS_TO_PASS"]), "operator": t["meta"].get("operator"),
                        "commit": t["meta"].get("commit"), "license": t["license"],
                        "reference_resolved": r.get("reference_resolved"), "null_resolved": r.get("null_resolved")})
    summary = {"run": run, "metrics": m,
               "selfcheck": {k: v for k, v in (selfcheck or {}).items() if k != "rows"} if selfcheck else None}
    if extra:
        summary.update(extra)
    (data / "summary.json").write_text(json.dumps(summary, indent=1))
    (data / "tasks.json").write_text(json.dumps(index))
    (out_dir / "metrics.json").write_text(json.dumps(m, indent=1))
    return summary
