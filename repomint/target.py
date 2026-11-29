"""Target repository description and a safe in-place file patching workspace."""
from __future__ import annotations

import contextlib
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

import yaml


@dataclass
class Target:
    name: str
    path: Path
    url: str
    packages: list[str]  # importable source dirs relative to path, e.g. ["src/cachetools"]
    python: str
    test_args: list[str] = field(default_factory=list)
    test_paths: list[str] = field(default_factory=lambda: ["tests"])
    license: str = ""
    timeout: int = 300

    @classmethod
    def load(cls, cfg_path: Path, root: Path) -> "Target":
        cfg = yaml.safe_load(Path(cfg_path).read_text())
        path = (root / cfg["dir"]).resolve()
        return cls(
            name=cfg["name"], path=path, url=cfg["url"], packages=cfg["packages"],
            python=str(path / cfg.get("python", ".rmvenv/bin/python")),
            test_args=cfg.get("test_args", []), test_paths=cfg.get("test_paths", ["tests"]),
            license=cfg.get("license", ""), timeout=cfg.get("timeout", 300),
        )

    def git(self, *args: str) -> str:
        return subprocess.run(["git", *args], cwd=self.path, capture_output=True, text=True, check=True).stdout

    @property
    def head(self) -> str:
        return self.git("rev-parse", "HEAD").strip()

    def source_files(self) -> list[Path]:
        files: list[Path] = []
        for pkg in self.packages:
            p = self.path / pkg
            files += [f for f in sorted(p.rglob("*.py")) if "test" not in f.name and "/tests/" not in str(f)]
        return files

    def is_test_path(self, rel: str) -> bool:
        return any(rel.startswith(tp.rstrip("/") + "/") or rel == tp for tp in self.test_paths) or "/tests/" in rel or Path(rel).name.startswith("test_")

    def assert_clean(self) -> None:
        dirty = self.git("status", "--porcelain", "--untracked-files=no").strip()
        if dirty:
            raise RuntimeError(f"{self.name}: working tree not clean:\n{dirty}")


@contextlib.contextmanager
def patched(root: Path, changes: dict[str, str | None]):
    """Temporarily write `changes` (relpath -> new content, None = delete) and always restore."""
    saved: dict[str, str | None] = {}
    try:
        for rel, content in changes.items():
            fp = root / rel
            saved[rel] = fp.read_text() if fp.exists() else None
            if content is None:
                if fp.exists():
                    fp.unlink()
            else:
                fp.parent.mkdir(parents=True, exist_ok=True)
                fp.write_text(content)
        yield
    finally:
        for rel, content in saved.items():
            fp = root / rel
            if content is None:
                if fp.exists():
                    fp.unlink()
            else:
                fp.write_text(content)
