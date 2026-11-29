"""Map each source line to the tests that execute it (coverage.py dynamic contexts)."""
from __future__ import annotations

import json
import os
import subprocess
import tempfile
from collections import defaultdict
from pathlib import Path

from .runner import PLUGIN_DIR
from .target import Target


def build_line_map(t: Target) -> dict[str, dict[int, set[str]]]:
    """Return {relpath: {lineno: {test nodeid, ...}}}."""
    with tempfile.TemporaryDirectory() as td:
        data = Path(td) / ".coverage"
        cov_json = Path(td) / "cov.json"
        env = dict(os.environ, COVERAGE_FILE=str(data), PYTHONDONTWRITEBYTECODE="1")
        env["PYTHONPATH"] = str(PLUGIN_DIR) + os.pathsep + env.get("PYTHONPATH", "")
        env.pop("VIRTUAL_ENV", None)
        # Use our own coverage config: project configs (e.g. core = "sysmon") can disable dynamic contexts.
        rc = Path(td) / "coveragerc"
        rc.write_text("[run]\ncore = ctrace\n")
        env["COVERAGE_CORE"] = "ctrace"
        env["COVERAGE_RCFILE"] = str(rc)
        cov_args = [f"--cov-config={rc}"]
        for pkg in t.packages:
            cov_args.append(f"--cov={t.path / pkg}")
        cmd = [t.python, "-m", "pytest", "-q", "-p", "no:cacheprovider", "--no-header", "-o", "addopts=",
               *cov_args, "--cov-context=test", "--cov-report=", *t.test_args]
        subprocess.run(cmd, cwd=t.path, env=env, capture_output=True, text=True, timeout=t.timeout * 3)
        subprocess.run([t.python, "-m", "coverage", "json", "--show-contexts", f"--rcfile={rc}", "-o", str(cov_json)],
                       cwd=t.path, env=env, capture_output=True, text=True, check=True)
        raw = json.loads(cov_json.read_text())
    out: dict[str, dict[int, set[str]]] = {}
    for fname, info in raw["files"].items():
        rel = os.path.relpath(Path(fname) if os.path.isabs(fname) else t.path / fname, t.path)
        lines: dict[int, set[str]] = defaultdict(set)
        for ln, ctxs in (info.get("contexts") or {}).items():
            for c in ctxs:
                if not c:
                    continue
                nid = c.split("|")[0]
                lines[int(ln)].add(nid)
        out[rel] = dict(lines)
    return out


def tests_for_range(line_map: dict[str, dict[int, set[str]]], rel: str, start: int, end: int) -> set[str]:
    lines = line_map.get(rel, {})
    s: set[str] = set()
    for ln in range(start, end + 1):
        s |= lines.get(ln, set())
    return s
