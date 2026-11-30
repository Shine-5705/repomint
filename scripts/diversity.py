"""Variation / diversity analysis of a generated task set.

usage: python scripts/diversity.py <out_dir> [report.md] [report.json]

Measures, from the packages themselves (no model involved):
  * coverage: families, blueprints, click functions changed by the reference patches
  * text overlap: token-set Jaccard similarity of instruction.md, within a blueprint vs across blueprints
  * code overlap: Jaccard similarity of the reference patches' added lines
  * behaviour: distinct variant-axis settings per blueprint
  * complexity score -> difficulty tier (terciles), from patch size, functions touched, files and F2P count
  * partial credit: feature-test pass share under each mutant of the reference
"""
import itertools
import json
import re
import statistics as st
import sys
from collections import Counter, defaultdict
from pathlib import Path

out = Path(sys.argv[1])
rep = json.loads((out / "factory_report.json").read_text())
tasks = rep["tasks"]


def tokens(text):
    return set(re.findall(r"[a-z_][a-z0-9_]+", text.lower()))


def jacc(a, b):
    return len(a & b) / len(a | b) if a | b else 1.0


info = {}
for t in tasks:
    d = out / "tasks" / t["task_id"]
    patch = (d / "solution/solution.patch").read_text()
    added = {l[1:].strip() for l in patch.splitlines() if l.startswith("+") and not l.startswith("+++") and l[1:].strip()}
    hunks = len(re.findall(r"^@@ ", patch, re.M))
    funcs = set()
    for m in re.finditer(r"^\+[ \t]*(?:def|class) (\w+)", patch, re.M):
        funcs.add(m.group(1))
    funcs -= set(re.findall(r"^-[ \t]*(?:def|class) (\w+)", patch, re.M))
    files = {l[6:] for l in patch.splitlines() if l.startswith("+++ b/")}
    instr = (d / "instruction.md").read_text()
    n_req = len(re.findall(r"^\d+\. ", instr, re.M))
    req_lines = {l.strip() for l in instr.splitlines() if l.strip()}
    info[t["task_id"]] = dict(bp=t["blueprint"], fam=t["family"], instr=tokens(instr), added=added, funcs=funcs,
                              files=files, n_req=n_req, hunks=hunks, lines_set=req_lines, f2p=t["fail_to_pass"], lines=t["patch_added_lines"],
                              axes=json.dumps(t["axes"], sort_keys=True), authored=t.get("difficulty"),
                              shares=t["validation"]["mutation"].get("mutant_rewards", []))

pairs_in, pairs_x, code_in, code_x, linediff_in = [], [], [], [], []
for a, b in itertools.combinations(info, 2):
    A, B = info[a], info[b]
    (pairs_in if A["bp"] == B["bp"] else pairs_x).append(jacc(A["instr"], B["instr"]))
    if A["bp"] == B["bp"]:
        linediff_in.append(1 - jacc(A["lines_set"], B["lines_set"]))
    (code_in if A["bp"] == B["bp"] else code_x).append(jacc(A["added"], B["added"]))

# complexity score: z-scored sum of patch lines, edit sites (hunks), files, requirements, F2P
keys = ["lines", "hunks", "files", "n_req", "f2p"]
vals = {k: [len(v[k]) if isinstance(v[k], set) else v[k] for v in info.values()] for k in keys}
mu = {k: st.mean(vals[k]) for k in keys}
sd = {k: (st.pstdev(vals[k]) or 1) for k in keys}
for tid, v in info.items():
    v["score"] = round(sum(((len(v[k]) if isinstance(v[k], set) else v[k]) - mu[k]) / sd[k] for k in keys), 2)
ranked = sorted(info, key=lambda x: info[x]["score"])
n = len(ranked)
for i, tid in enumerate(ranked):
    info[tid]["tier"] = "easy" if i < n / 3 else ("medium" if i < 2 * n / 3 else "hard")

by_bp = defaultdict(list)
for tid, v in info.items():
    by_bp[v["bp"]].append(tid)
all_funcs = set().union(*(v["funcs"] for v in info.values()))
all_shares = [s for v in info.values() for s in v["shares"]]
partial = [s for s in all_shares if 0 < s < 1]

summary = {
    "tasks": n, "blueprints": len(by_bp), "families": len({v["fam"] for v in info.values()}),
    "symbols_defined_by_reference_patches": sorted(all_funcs),
    "edit_sites_total": sum(v["hunks"] for v in info.values()),
    "distinct_axis_settings": len({v["axes"] for v in info.values()}),
    "instruction_jaccard_within_blueprint_mean": round(st.mean(pairs_in), 3),
    "instruction_jaccard_across_blueprints_mean": round(st.mean(pairs_x), 3),
    "instruction_jaccard_max_any_pair": round(max(pairs_in + pairs_x), 3),
    "instruction_lines_differing_within_blueprint_mean": round(st.mean(linediff_in), 3),
    "instruction_lines_differing_within_blueprint_min": round(min(linediff_in), 3),
    "patch_jaccard_within_blueprint_mean": round(st.mean(code_in), 3),
    "patch_jaccard_across_blueprints_mean": round(st.mean(code_x), 3),
    "tier_counts": dict(Counter(v["tier"] for v in info.values())),
    "mutants_evaluated": len(all_shares),
    "mutants_with_partial_credit": len(partial),
    "mutant_feature_share_mean": round(st.mean(all_shares), 3) if all_shares else None,
    "tasks_detail": {tid: {"blueprint": v["bp"], "authored": v["authored"], "tier": v["tier"], "complexity": v["score"], "added_lines": v["lines"],
                           "edit_sites": v["hunks"], "files": sorted(v["files"]), "defines": sorted(v["funcs"]), "requirements": v["n_req"], "f2p": v["f2p"]}
                     for tid, v in sorted(info.items(), key=lambda x: (x[1]["bp"], x[0]))},
}

md = [f"# Variation and diversity analysis ({n} tasks)", "",
      f"* {summary['families']} behavioural families, {summary['blueprints']} blueprints, "
      f"{summary['distinct_axis_settings']} distinct behaviour-axis settings (one per task).",
      f"* Reference patches make {summary['edit_sites_total']} edits (diff hunks) and define {len(all_funcs)} distinct "
      "functions/classes/methods: " + ", ".join(f"`{f}`" for f in sorted(all_funcs)) + ".",
      f"* Instruction text overlap (token Jaccard): mean {summary['instruction_jaccard_within_blueprint_mean']} within a "
      f"blueprint, {summary['instruction_jaccard_across_blueprints_mean']} across blueprints, max "
      f"{summary['instruction_jaccard_max_any_pair']} for any pair. Token sets are close within a blueprint because "
      "variants share vocabulary; at line level, a mean "
      f"{summary['instruction_lines_differing_within_blueprint_mean']} (min "
      f"{summary['instruction_lines_differing_within_blueprint_min']}) of instruction lines differ between two "
      "variants of the same blueprint.",
      f"* Reference code overlap (added-line Jaccard): mean {summary['patch_jaccard_within_blueprint_mean']} within a "
      f"blueprint, {summary['patch_jaccard_across_blueprints_mean']} across blueprints - variants of one blueprint "
      "share structure but differ in rules.",
      f"* Difficulty tiers (terciles of a complexity score from added lines, edit sites, files, numbered "
      f"requirements and F2P count), alongside each blueprint's authored difficulty label: {summary['tier_counts']}.",
      f"* Partial credit: under {summary['mutants_evaluated']} mutants of the reference, the mean share of feature "
      f"tests still passing is {summary['mutant_feature_share_mean']}; {summary['mutants_with_partial_credit']} mutants "
      "leave a feature-test share strictly between 0 and 1 (the reward such a solution would get if it kept the "
      "regression suite green; regressions are not re-run per mutant), so the grader gives graded partial credit "
      "rather than all-or-nothing.",
      "", "| task | blueprint | authored | measured tier | complexity | added lines | edit sites | files | requirements | F2P |",
      "|---|---|---|---|---|---|---|---|---|---|"]
for tid, v in summary["tasks_detail"].items():
    md.append(f"| `{tid}` | {v['blueprint']} | {v['authored']} | {v['tier']} | {v['complexity']} | {v['added_lines']} | "
              f"{v['edit_sites']} | {len(v['files'])} | {v['requirements']} | {v['f2p']} |")
text = "\n".join(md) + "\n"
print(text)
if len(sys.argv) > 2:
    Path(sys.argv[2]).write_text(text)
if len(sys.argv) > 3:
    Path(sys.argv[3]).write_text(json.dumps(summary, indent=1))
