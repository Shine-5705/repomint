"""Run a target repository's pytest suite in a subprocess and collect outcomes."""
from __future__ import annotations

import json
import os
import subprocess
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path

PLUGIN_DIR = Path(__file__).resolve().parent


@dataclass
class RunResult:
    outcomes: dict[str, dict]
    returncode: int
    seconds: float
    timed_out: bool = False
    stderr_tail: str = ""

    def status(self, nid: str) -> str:
        rec = self.outcomes.get(nid)
        return rec["outcome"] if rec else "missing"

    @property
    def collection_errors(self) -> list[str]:
        return [k for k in self.outcomes if k.startswith("__collection__::")]

    def passed(self) -> set[str]:
        return {k for k, v in self.outcomes.items() if v["outcome"] == "passed"}


@dataclass
class Runner:
    python: str
    test_args: list[str] = field(default_factory=list)
    timeout: int = 300
    extra_env: dict[str, str] = field(default_factory=dict)

    def run(self, workdir: Path, node_ids: list[str] | None = None, extra_args: list[str] | None = None) -> RunResult:
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "results.json"
            env = dict(os.environ)
            env.update(self.extra_env)
            env["REPOMINT_RESULTS"] = str(out)
            env["PYTHONPATH"] = str(PLUGIN_DIR) + os.pathsep + env.get("PYTHONPATH", "")
            env["PYTHONDONTWRITEBYTECODE"] = "1"
            env.pop("VIRTUAL_ENV", None)
            cmd = [self.python, "-m", "pytest", "-q", "-p", "no:cacheprovider", "-p", "_pytest_plugin",
                   "--no-header", "--continue-on-collection-errors", "-o", "addopts=", *self.test_args, *(extra_args or [])]
            argfile = None
            if node_ids:
                argfile = Path(td) / "ids.txt"
                argfile.write_text("\n".join(node_ids))
                cmd.append(f"@{argfile}")
            t0 = time.time()
            try:
                proc = subprocess.run(cmd, cwd=workdir, env=env, capture_output=True, text=True, timeout=self.timeout)
                rc, timed_out, err = proc.returncode, False, (proc.stdout + proc.stderr)[-1500:]
            except subprocess.TimeoutExpired:
                rc, timed_out, err = -9, True, "timeout"
            secs = time.time() - t0
            outcomes = json.loads(out.read_text()) if out.exists() else {}
            return RunResult(outcomes, rc, secs, timed_out, err)
