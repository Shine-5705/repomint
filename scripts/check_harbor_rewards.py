"""Assert Harbor trial rewards for a job directory.

usage: python scripts/check_harbor_rewards.py <jobs_dir> <expected_reward> [summary.json]
Walks every trial result.json under jobs_dir, prints task -> reward and exits 1 if any trial
errored or its reward differs from the expected value.
"""
import json
import sys
from pathlib import Path

jobs, expected = Path(sys.argv[1]), float(sys.argv[2])
rows, bad = [], 0
for f in sorted(jobs.rglob("result.json")):
    d = json.loads(f.read_text())
    if "task_name" not in d:  # job-level result
        continue
    vr = d.get("verifier_result") or {}
    reward = (vr.get("rewards") or {}).get("reward")
    exc = (d.get("exception_info") or {}).get("exception_type")
    ok = exc is None and reward is not None and abs(float(reward) - expected) < 1e-9
    bad += not ok
    rows.append({"task": d["task_name"], "agent": d["agent_info"]["name"], "reward": reward,
                 "exception": exc, "verifier_mode": d.get("verifier_environment_mode"), "ok": ok})
    print(f"{'OK ' if ok else 'BAD'} {d['task_name']:60s} reward={reward} exc={exc}")
if len(sys.argv) > 3:
    Path(sys.argv[3]).write_text(json.dumps(rows, indent=2))
print(f"{len(rows) - bad}/{len(rows)} trials with reward == {expected}")
sys.exit(1 if bad or not rows else 0)
