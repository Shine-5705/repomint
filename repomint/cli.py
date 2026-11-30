"""RepoMint command line."""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from pathlib import Path

from .pipeline import Pipeline
from .target import Target

DEFAULT_BUDGET = {"removal": 40, "mutation": 60, "history": 60}
DEFAULT_MAX = {"removal": 8, "mutation": 10, "history": 6}


def cmd_mint(a):
    out = Path(a.out)
    (out / "tasks").mkdir(parents=True, exist_ok=True)
    budget = dict(DEFAULT_BUDGET); maxt = dict(DEFAULT_MAX)
    if a.max_per_kind:
        maxt = {k: a.max_per_kind for k in maxt}
        budget = {k: max(v, a.max_per_kind * 5) for k, v in budget.items()}
    all_tasks, summaries = [], []
    started = time.time()
    for cfg in a.targets:
        t = Target.load(Path(cfg), Path(a.root))
        p = Pipeline(t, out, seed=a.seed)
        tasks = p.run(budget, maxt)
        all_tasks += tasks
        summaries.append(p.summary())
        for task in tasks:
            d = out / "tasks" / task["instance_id"]
            d.mkdir(parents=True, exist_ok=True)
            (d / "problem.md").write_text(task["problem_statement"] + "\n")
            (d / "broken.patch").write_text(task["broken_patch"])
            (d / "solution.patch").write_text(task["patch"])
            (d / "task.json").write_text(json.dumps(task, indent=1))
    with open(out / "tasks.jsonl", "w") as fh:
        for task in all_tasks:
            fh.write(json.dumps(task) + "\n")
    fp = hashlib.sha256("".join(sorted(t["instance_id"] + t["patch"] + t["problem_statement"] + ",".join(t["FAIL_TO_PASS"]) for t in all_tasks)).encode()).hexdigest()
    (out / "run.json").write_text(json.dumps({"seed": a.seed, "targets": summaries, "n_tasks": len(all_tasks),
                                              "fingerprint": fp, "wall_seconds": round(time.time() - started, 1)},
                                             indent=1))
    print(f"minted {len(all_tasks)} tasks -> {out}  fingerprint={fp[:16]}")


def cmd_grade(a):
    from .grade import grade
    task = json.loads(Path(a.task).read_text())
    t = Target.load(Path(a.target), Path(a.root))
    patch = Path(a.patch).read_text() if a.patch != "-" else ""
    print(json.dumps(grade(t, task, patch), indent=1))


def cmd_selfcheck(a):
    """Reference solver must resolve every task; empty (null) solver must resolve none."""
    from .grade import grade
    out = Path(a.out)
    tasks = [json.loads(l) for l in open(out / "tasks.jsonl")]
    targets = {}
    for cfg in a.targets:
        t = Target.load(Path(cfg), Path(a.root)); targets[t.name] = t
    rows = []
    for task in tasks:
        t = targets[task["repo_name"]]
        ref = grade(t, task, task["patch"])
        null = grade(t, task, "")
        rows.append({"instance_id": task["instance_id"], "reference_resolved": ref["resolved"],
                     "null_resolved": null["resolved"], "ref_detail": ref, "null_detail": null})
        print(f"{task['instance_id']}: reference={ref['resolved']} null={null['resolved']}")
    summary = {"n": len(rows), "reference_resolved": sum(r["reference_resolved"] for r in rows),
               "null_resolved": sum(r["null_resolved"] for r in rows), "rows": rows}
    (out / "selfcheck.json").write_text(json.dumps(summary, indent=1))
    print(f"reference {summary['reference_resolved']}/{len(rows)} resolved; null {summary['null_resolved']}/{len(rows)}")


def cmd_site(a):
    from .report import export_site
    extra = json.loads(Path(a.extra).read_text()) if a.extra else None
    s = export_site(Path(a.out), Path(a.site), extra)
    print(json.dumps(s["metrics"], indent=1))


def cmd_factory(a):
    from .factory.pipeline import Factory, Repo
    root = Path(a.repo).resolve()
    repo = Repo(root, a.repo_url, str(Path(a.python).absolute()) if a.python else str(root / ".rmvenv/bin/python"),
                a.base_ref)
    f = Factory(repo, Path(a.out), seed=a.seed, mutant_limit=a.mutants)
    rep = f.run(only=a.only.split(",") if a.only else None)
    print(f"{len(rep.tasks)} task packages -> {Path(a.out) / 'tasks'}; {len(rep.rejected)} rejected")


def main(argv=None):
    ap = argparse.ArgumentParser("repomint", description="Mint validated coding tasks from real repositories.")
    ap.add_argument("--root", default=".", help="directory that target configs' `dir` is relative to")
    sub = ap.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("mint"); m.add_argument("targets", nargs="+"); m.add_argument("--out", default="out")
    m.add_argument("--seed", type=int, default=7); m.add_argument("--max-per-kind", type=int, default=0)
    m.set_defaults(fn=cmd_mint)
    g = sub.add_parser("grade"); g.add_argument("target"); g.add_argument("task"); g.add_argument("patch")
    g.set_defaults(fn=cmd_grade)
    s = sub.add_parser("selfcheck"); s.add_argument("targets", nargs="+"); s.add_argument("--out", default="out")
    s.set_defaults(fn=cmd_selfcheck)
    w = sub.add_parser("site"); w.add_argument("--out", default="out"); w.add_argument("--site", default="docs")
    w.add_argument("--extra", default=None); w.set_defaults(fn=cmd_site)
    fa = sub.add_parser("factory", help="generate Harbor feature-development tasks from a repo checkout")
    fa.add_argument("--repo", required=True, help="local clone checked out at the base commit")
    fa.add_argument("--repo-url", default="https://github.com/pallets/click.git")
    fa.add_argument("--base-ref", default="", help="human label for the base commit, e.g. a release tag")
    fa.add_argument("--python", default=None, help="interpreter with the repo installed (default <repo>/.rmvenv)")
    fa.add_argument("--out", default="out_factory"); fa.add_argument("--seed", type=int, default=7)
    fa.add_argument("--mutants", type=int, default=30); fa.add_argument("--only", default="")
    fa.set_defaults(fn=cmd_factory)
    a = ap.parse_args(argv)
    a.fn(a)


if __name__ == "__main__":
    main()
