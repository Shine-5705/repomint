from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Candidate:
    kind: str                     # "removal" | "mutation" | "history"
    file: str                     # primary file (relative)
    symbol: str                   # qualified function name or commit sha
    broken: dict[str, str | None]  # relpath -> broken content (None = file absent)
    relevant_tests: set[str] | None
    meta: dict = field(default_factory=dict)

    @property
    def key(self) -> str:
        op = self.meta.get("operator", "")
        line = self.meta.get("line", "")
        return f"{self.kind}:{self.file}:{self.symbol}:{op}:{line}"
