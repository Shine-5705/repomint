"""Regenerate the README Results section from docs/data/summary.json (numbers are never typed by hand)."""
import json, re
from pathlib import Path
s = json.loads(Path("docs/data/summary.json").read_text())
run = s["run"]; m = s["metrics"]
rows, att, rej = [], 0, {}
for t in run["targets"]:
    g = t["gates"]
    a = sum(v for k, v in g["generated"].items() if k.endswith("_validated_attempts"))
    acc = sum(g["accepted"].values()); att += a
    for k, v in g["rejected"].items(): rej[k] = rej.get(k, 0) + v
    rows.append(f"| {t['target']} | `{t['base_commit'][:8]}` | {t['stable_passing_tests']} | {a} | {acc} |")
sc = s.get("selfcheck", {})
lines = [
    f"Showcase run (seed {run['seed']}), committed as `docs/data/`:",
    "",
    "| Repository | Commit | Stable tests | Candidates validated | Accepted |",
    "|---|---|---|---|---|", *rows,
    f"| **total** | | | **{att}** | **{m['n_tasks']}** |",
    "",
    "Rejections: " + "; ".join(f"{k}: {v}" for k, v in sorted(rej.items(), key=lambda x: -x[1])) + ".",
    "",
]
if sc:
    lines.append(f"Grader self-check: reference patch resolved **{sc.get('reference_resolved')}/{sc.get('n')}** tasks; empty patch resolved **{sc.get('null_resolved')}/{sc.get('n')}**.")
lines += [
    f"Mix: {m['by_kind']} by strategy; hint levels {m['by_hint_level']}; heuristic tiers {m['by_tier']}; "
    f"{m['unique_symbols']} distinct functions in {m['unique_files']} files; mean pairwise issue-text Jaccard {m['statement_jaccard_mean']}.",
]
if s.get("reproducibility"):
    r = s["reproducibility"]
    lines.append(f"Reproducibility: re-minting {', '.join(r['targets'])} with the same seed gave {r['identical']}/{r['compared']} identical task fingerprints.")
block = "<!-- RESULTS -->\n" + "\n".join(lines) + "\n<!-- /RESULTS -->"
readme = Path("README.md").read_text()
readme = re.sub(r"<!-- RESULTS -->(.*?<!-- /RESULTS -->)?", lambda m: block, readme, count=1, flags=re.S)
Path("README.md").write_text(readme)
print(block)
