"""Write a task as a Harbor 0.25.x package.

    <task>/
      instruction.md            the only file the solver sees
      task.toml                 metadata incl. base_commit, repo, licence
      environment/Dockerfile    builds the repo at base_commit (python + pytest)
      solution/solve.sh         oracle: applies solution.patch
      solution/solution.patch
      tests/test.sh             verifier: feature tests + regression suite -> /logs/verifier/reward.txt
      tests/results_plugin.py   records pytest outcomes per node id as JSON
      tests/grade.py            reward = 0 if any regression fails, else share of passing feature tests
      tests/test_feature.py     hidden feature tests
      tests/fail_to_pass.json   feature test ids
      tests/pass_to_pass.json   existing tests that must keep passing
"""
from __future__ import annotations

import json
from pathlib import Path

PLUGIN = Path(__file__).resolve().parent.parent / "_pytest_plugin.py"

DOCKERFILE = """# python:{py}-slim pinned by digest for reproducible builds
FROM python:{py}-slim@{digest}

ENV PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1 PYTHONDONTWRITEBYTECODE=1
RUN apt-get update && apt-get install -y --no-install-recommends git patch && rm -rf /var/lib/apt/lists/*

# Repository at the verified baseline commit (all existing tests pass here).
RUN git clone {repo_url} /app && cd /app && git checkout --detach {base_commit} && git log -1 --format=%H
WORKDIR /app
RUN pip install -e . "pytest=={pytest}"
# The coding agent works as an unprivileged user that owns the checkout.
RUN useradd --create-home --uid 1000 agent && chown -R agent:agent /app
"""

SOLVE = """#!/bin/bash
set -euo pipefail
cd /app
git apply --whitespace=nowarn /solution/solution.patch
git status --short
"""

TEST_SH = """#!/bin/bash
# Verifier: runs the existing regression suite and the hidden feature tests, then writes the reward.
# Outcomes are recorded per exact pytest node id by /tests/results_plugin.py (no output parsing).
mkdir -p /logs/verifier
export PYTHONPATH=/tests PYTHONDONTWRITEBYTECODE=1
cd /app
REPOMINT_RESULTS=/logs/verifier/regression.json python -m pytest -q -p no:cacheprovider -p results_plugin \\
  --continue-on-collection-errors -o addopts= -m "not stress" tests > /logs/verifier/regression.log 2>&1
cd /tests
REPOMINT_RESULTS=/logs/verifier/feature.json python -m pytest -q -p no:cacheprovider -p results_plugin \\
  -o addopts= --rootdir=/tests test_feature.py > /logs/verifier/feature.log 2>&1
python /tests/grade.py /logs/verifier/feature.json /logs/verifier/regression.json /tests/fail_to_pass.json \\
  /tests/pass_to_pass.json > /logs/verifier/reward.txt 2> /logs/verifier/grade.log
cat /logs/verifier/reward.txt /logs/verifier/grade.log
"""

GRADE_PY = '''"""reward = 0.0 if any pass_to_pass test does not pass; otherwise the share of fail_to_pass tests that pass."""
import json
import sys


def load(path):
    try:
        with open(path) as fh:
            return json.load(fh)
    except Exception:
        return {}


def passed(results, nid):
    return results.get(nid, {}).get("outcome") == "passed"


def main():
    feat_path, reg_path, f2p_path, p2p_path = sys.argv[1:5]
    f2p = json.load(open(f2p_path))
    p2p = json.load(open(p2p_path))
    feat, reg = load(feat_path), load(reg_path)
    broken = [n for n in p2p if not passed(reg, n)]
    ok = [n for n in f2p if passed(feat, n)]
    print(f"feature tests passing: {len(ok)}/{len(f2p)}; regression tests not passing: {len(broken)}/{len(p2p)}",
          file=sys.stderr)
    if broken:
        print("0.0")
        print(f"e.g. {broken[:5]}", file=sys.stderr)
        return
    print(f"{len(ok) / len(f2p):.4f}" if f2p else "0.0")


main()
'''

# Resolved from registry-1.docker.io (OCI image index digest) on 2026-11-30.
PY_DIGEST = {"3.12": "sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016"}


def toml_str(s: str) -> str:
    return json.dumps(s)


def write_task(dest: Path, *, task_id: str, title: str, instruction: str, patch: str, feature_tests: str,
               f2p: list[str], p2p: list[str], meta: dict, repo_url: str, base_commit: str, py: str = "3.12",
               pytest_version: str = "8.4.1") -> Path:
    d = dest / task_id
    for sub in ("environment", "solution", "tests"):
        (d / sub).mkdir(parents=True, exist_ok=True)
    footer = (f"\n## Environment\n\nThe `{meta.get('repo', 'pallets/click')}` repository is checked out at `/app` "
              f"(commit `{base_commit[:12]}`, installed in editable mode with pytest). Hidden tests exercise the public "
              "API described above.\n")
    (d / "instruction.md").write_text(instruction.rstrip("\n") + "\n" + footer)
    (d / "environment" / "Dockerfile").write_text(DOCKERFILE.format(py=py, digest=PY_DIGEST[py], repo_url=repo_url, base_commit=base_commit,
                                                                    pytest=pytest_version))
    (d / "solution" / "solution.patch").write_text(patch)
    (d / "solution" / "solve.sh").write_text(SOLVE)
    (d / "tests" / "test.sh").write_text(TEST_SH)
    (d / "tests" / "grade.py").write_text(GRADE_PY)
    (d / "tests" / "results_plugin.py").write_text(PLUGIN.read_text())
    (d / "tests" / "test_feature.py").write_text(feature_tests)
    (d / "tests" / "fail_to_pass.json").write_text(json.dumps(f2p, indent=1))
    (d / "tests" / "pass_to_pass.json").write_text(json.dumps(p2p, indent=1))
    for f in ("solution/solve.sh", "tests/test.sh"):
        (d / f).chmod(0o755)
    axes = "\n".join(f"{k} = {json.dumps(v)}" for k, v in meta.get("axes", {}).items())
    toml = f"""schema_version = "1.4"
artifacts = [{{ source = "/app/src" }}]

[task]
name = {toml_str("repomint/" + task_id)}
version = "1.0.0"
description = {toml_str(title)}
authors = [{{ name = "RepoMint (generated)" }}]
keywords = ["feature-development", "click", "python", {toml_str(meta["family"])}]

[metadata]
repo = "pallets/click"
repo_url = {toml_str(repo_url)}
base_commit = {toml_str(base_commit)}
base_ref = {toml_str(meta.get("base_ref", ""))}
repo_license = "BSD-3-Clause"
task_license = "BSD-3-Clause"
generator = "RepoMint feature factory"
generator_version = {toml_str(meta["generator_version"])}
blueprint = {toml_str(meta["blueprint"])}
variant = {toml_str(meta["variant"])}
family = {toml_str(meta["family"])}
seed = {meta["seed"]}
difficulty = {toml_str(meta["difficulty"])}
category = "software_engineering"
tags = ["feature", "python", "cli"]
fail_to_pass_count = {len(f2p)}
pass_to_pass_count = {len(p2p)}

[metadata.variant_axes]
{axes}

[verifier]
timeout_sec = 900.0
# The verifier runs in a fresh container built from the same Dockerfile; only the solver's changes
# to /app/src are carried over, so edits to the repository's own tests cannot affect grading.
environment_mode = "separate"
# Grading never needs the network.
network_mode = "no-network"

[agent]
timeout_sec = 3600.0
user = "agent"

[environment]
build_timeout_sec = 900.0
network_mode = "public"
os = "linux"
cpus = 1
memory_mb = 2048
"""
    (d / "task.toml").write_text(toml)
    return d
