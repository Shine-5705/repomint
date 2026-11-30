"""Render the validation table for README/report from a factory_report.json."""
import json
import sys

rep = json.load(open(sys.argv[1]))
rows = ["| task | blueprint / variant | behaviour axes | F2P | P2P | nop feature tests failing | mutants killed |",
        "|---|---|---|---|---|---|---|"]
k = t = 0
for r in rep["tasks"]:
    v, m = r["validation"], r["validation"]["mutation"]
    k += m["killed"]; t += m["total"]
    axes = ", ".join(f"{a}={b}" for a, b in r["axes"].items())
    rows.append(f"| `{r['task_id']}` | {r['blueprint']} / {r['variant']} | {axes} | {r['fail_to_pass']} | "
                f"{r['pass_to_pass']} | {v['nop_feature_failing']}/{v['nop_feature_total']} | {m['killed']}/{m['total']} |")
print("\n".join(rows))
print(f"\n{len(rep['tasks'])} tasks, {len(rep['rejected'])} rejected; mutation score {k}/{t} = {k / t:.1%}")
