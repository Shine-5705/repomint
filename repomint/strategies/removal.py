"""Feature removal: blank out a covered function body; the task is to re-implement it."""
from __future__ import annotations

import ast
from pathlib import Path

from ..astutil import cyclomatic, iter_functions
from ..candidate import Candidate
from ..coverage_map import tests_for_range
from ..target import Target


def generate(t: Target, line_map, min_body_lines: int = 3, max_body_lines: int = 80) -> list[Candidate]:
    cands: list[Candidate] = []
    for fp in t.source_files():
        rel = str(fp.relative_to(t.path))
        src = fp.read_text()
        lines = src.splitlines(keepends=True)
        try:
            tree = ast.parse(src)
        except SyntaxError:
            continue
        for fn in iter_functions(tree, [l.rstrip("\n") for l in lines]):
            name = fn.qualname.split(".")[-1]
            if name.startswith("__") and name != "__call__":
                continue
            body_len = fn.end - fn.body_start + 1
            if body_len < min_body_lines or body_len > max_body_lines:
                continue
            if fn.body_start == fn.start:  # one-liner def
                continue
            tests = tests_for_range(line_map, rel, fn.body_start, fn.end)
            if not tests:
                continue
            first_line = lines[fn.body_start - 1]
            indent = first_line[: len(first_line) - len(first_line.lstrip())]
            stub = f'{indent}raise NotImplementedError("RepoMint task: implement {fn.qualname}")\n'
            new_lines = lines[: fn.body_start - 1] + [stub] + lines[fn.end:]
            removed = "".join(lines[fn.body_start - 1: fn.end])
            cands.append(Candidate(
                kind="removal", file=rel, symbol=fn.qualname,
                broken={rel: "".join(new_lines)}, relevant_tests=tests,
                meta={"line": fn.start, "body_lines": body_len, "docstring": fn.docstring,
                      "signature": fn.signature, "removed_code": removed,
                      "cyclomatic": cyclomatic(fn.node)},
            ))
    return cands
