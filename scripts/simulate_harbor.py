"""Docker-free approximation of `harbor run -a nop` / `-a oracle` for quick local checks.

It mirrors tests/test.sh on a local checkout at the task's base commit:
  nop    -> repository untouched
  oracle -> solution/solution.patch applied with `git apply`
then executes the task's own tests/test.sh (container paths mapped to local ones).

This is NOT the official validation (that is `harbor run` inside Docker, see
.github/workflows/harbor.yml); it exists so the matrix can be checked on machines without Docker.

usage: python scripts/simulate_harbor.py <tasks_dir> <click_checkout> <python> [out.json]
"""
import json
import shutil
import subprocess
import sys
import tempfile
import tomllib  # noqa: F401  (py>=3.11)
from pathlib import Path

tasks_dir, repo, py = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve(), sys.argv[3]
out = Path(sys.argv[4]) if len(sys.argv) > 4 else None


def sh(*cmd, cwd=None):
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)


def clean():
    sh("git", "checkout", "--", ".", cwd=repo)
    sh("git", "clean", "-fdq", "src", "tests", cwd=repo)


def reward(task: Path, mode: str) -> float | None:
    clean()
    try:
        if mode == "oracle":
            r = sh("git", "apply", "--whitespace=nowarn", str(task / "solution/solution.patch"), cwd=repo)
            if r.returncode:
                return None
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            shutil.copytree(task / "tests", tmp / "tests")
            # run the shipped verifier script with container paths mapped onto this machine
            script = (task / "tests/test.sh").read_text()
            script = (script.replace("/logs/verifier", f"{tmp}/logs").replace("/tests", f"{tmp}/tests")
                      .replace("/app", str(repo)).replace("python -m pytest", f"{py} -m pytest")
                      .replace("python /", f"{py} /"))
            (tmp / "test.sh").write_text(script)
            sh("bash", str(tmp / "test.sh"))
            txt = (tmp / "logs/reward.txt").read_text().strip() if (tmp / "logs/reward.txt").exists() else ""
            return float(txt) if txt else None
    finally:
        clean()


rows = []
for task in sorted(p for p in tasks_dir.iterdir() if (p / "task.toml").exists()):
    meta = tomllib.loads((task / "task.toml").read_text())["metadata"]
    head = sh("git", "rev-parse", "HEAD", cwd=repo).stdout.strip()
    assert head == meta["base_commit"], f"checkout {head} != base_commit {meta['base_commit']}"
    nop, oracle = reward(task, "nop"), reward(task, "oracle")
    ok = nop == 0.0 and oracle == 1.0
    rows.append({"task": task.name, "nop": nop, "oracle": oracle, "ok": ok})
    print(f"{'OK ' if ok else 'BAD'} {task.name:48s} nop={nop} oracle={oracle}", flush=True)
print(f"{sum(r['ok'] for r in rows)}/{len(rows)} tasks: nop == 0.0 and oracle == 1.0")
if out:
    out.write_text(json.dumps(rows, indent=1))
sys.exit(0 if all(r["ok"] for r in rows) else 1)
