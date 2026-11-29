"""Commit replay: undo the source half of a real historical commit at HEAD.

For a commit that touched both source and tests, we reverse-apply only its
source hunks on top of HEAD. If the (current) tests that the commit cared about
now fail, the task is to re-land the change; the human commit message becomes
the issue text. Everything is validated at HEAD, so one environment serves all
tasks.
"""
from __future__ import annotations

import subprocess
from pathlib import Path

from ..candidate import Candidate
from ..target import Target


def _git(t: Target, *args: str, check=True, input_text: str | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=t.path, capture_output=True, text=True, check=check, input=input_text)


def generate(t: Target, max_commits: int = 250, max_src_lines: int = 120) -> list[Candidate]:
    log = _git(t, "log", f"-{max_commits}", "--no-merges", "--format=%H%x1f%an%x1f%cI%x1f%s%x1f%b%x1e").stdout
    cands: list[Candidate] = []
    pkg_prefixes = tuple(p.rstrip("/") + "/" for p in t.packages)
    for entry in log.split("\x1e"):
        entry = entry.strip()
        if not entry:
            continue
        sha, author, date, subject, body = (entry.split("\x1f") + [""] * 5)[:5]
        files = _git(t, "show", "--numstat", "--format=", sha).stdout.split("\n")
        src, tests, added = [], [], 0
        for row in files:
            parts = row.split("\t")
            if len(parts) != 3 or parts[0] == "-":
                continue
            a, d, path = int(parts[0]), int(parts[1]), parts[2]
            if not path.endswith(".py"):
                continue
            if t.is_test_path(path):
                tests.append(path)
            elif path.startswith(pkg_prefixes):
                src.append(path)
                added += a + d
        if not src or not tests or added > max_src_lines or added < 2:
            continue
        diff = _git(t, "show", "--format=", "--no-color", sha, "--", *src).stdout
        chk = _git(t, "apply", "-R", "--check", "-", check=False, input_text=diff)
        if chk.returncode != 0:
            continue
        broken: dict[str, str | None] = {}
        # Compute reversed contents without touching the worktree: apply into a temp index copy.
        import tempfile, shutil, os
        with tempfile.TemporaryDirectory() as td:
            for f in src:
                dst = Path(td) / f
                dst.parent.mkdir(parents=True, exist_ok=True)
                cur = t.path / f
                if cur.exists():
                    shutil.copy(cur, dst)
            r = subprocess.run(["git", "apply", "-R", "--unsafe-paths", f"--directory=", "-"], cwd=td,
                               input=diff, capture_output=True, text=True)
            if r.returncode != 0:
                continue
            for f in src:
                dst = Path(td) / f
                broken[f] = dst.read_text() if dst.exists() else None
        if all((t.path / f).exists() and broken[f] == (t.path / f).read_text() for f in src):
            continue
        cands.append(Candidate(
            kind="history", file=src[0], symbol=sha[:12], broken=broken, relevant_tests=None,
            meta={"commit": sha, "author": author, "date": date, "subject": subject.strip(),
                  "body": body.strip()[:2000], "src_files": src, "test_files": tests, "changed_lines": added},
        ))
    return cands
