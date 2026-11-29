"""Grade a candidate patch against a minted task (SWE-bench style resolved/unresolved)."""
from __future__ import annotations

import re
import subprocess
from pathlib import Path

from .runner import Runner
from .target import Target, patched


def files_in_patch(patch: str) -> list[str]:
    files = []
    for line in patch.splitlines():
        m = re.match(r"^\+\+\+ b/(.+)$", line) or re.match(r"^--- a/(.+)$", line)
        if m and m.group(1) not in files:
            files.append(m.group(1))
    return files


def _apply(root: Path, patch: str) -> tuple[bool, str]:
    if not patch.strip():
        return True, ""
    r = subprocess.run(["git", "apply", "--whitespace=nowarn", "-"], cwd=root, input=patch, capture_output=True, text=True)
    return r.returncode == 0, r.stderr


def grade(t: Target, task: dict, candidate_patch: str) -> dict:
    t.assert_clean()
    touched = sorted(set(files_in_patch(task["broken_patch"])) | set(files_in_patch(candidate_patch)))
    snapshot = {f: ((t.path / f).read_text() if (t.path / f).exists() else None) for f in touched}
    runner = Runner(t.python, t.test_args, timeout=t.timeout)
    with patched(t.path, snapshot):  # guarantees restore of every touched file
        ok, err = _apply(t.path, task["broken_patch"])
        if not ok:
            return {"instance_id": task["instance_id"], "resolved": False, "error": "broken_patch_failed: " + err}
        ok, err = _apply(t.path, candidate_patch)
        if not ok:
            return {"instance_id": task["instance_id"], "resolved": False, "error": "candidate_patch_failed: " + err[:300]}
        ids = task["FAIL_TO_PASS"] + task["PASS_TO_PASS"]
        r = runner.run(t.path, ids)
    f2p_ok = [n for n in task["FAIL_TO_PASS"] if r.status(n) == "passed"]
    p2p_bad = [n for n in task["PASS_TO_PASS"] if r.status(n) != "passed"]
    t.assert_clean()
    return {"instance_id": task["instance_id"], "resolved": len(f2p_ok) == len(task["FAIL_TO_PASS"]) and not p2p_bad,
            "fail_to_pass": f"{len(f2p_ok)}/{len(task['FAIL_TO_PASS'])}", "pass_to_pass_regressions": p2p_bad[:20],
            "seconds": round(r.seconds, 2)}
