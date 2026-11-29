"""AST helpers that keep the original formatting of untouched code."""
from __future__ import annotations

import ast
from dataclasses import dataclass


@dataclass
class Func:
    qualname: str
    node: ast.FunctionDef | ast.AsyncFunctionDef
    start: int          # def line (after decorators)
    end: int
    body_start: int     # first non-docstring statement line
    docstring: str | None
    signature: str


def iter_functions(tree: ast.Module, src_lines: list[str]) -> list[Func]:
    out: list[Func] = []

    def visit(node, prefix: str, in_func: bool):
        for child in ast.iter_child_nodes(node):
            if isinstance(child, ast.ClassDef):
                visit(child, f"{prefix}{child.name}.", in_func)
            elif isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                if not in_func:
                    body = child.body
                    doc = ast.get_docstring(child)
                    first = body[1] if (doc is not None and len(body) > 1) else body[0]
                    if doc is not None and len(body) == 1:
                        first = None
                    sig = []
                    for ln in range(child.lineno - 1, min(child.lineno + 12, len(src_lines))):
                        sig.append(src_lines[ln].rstrip())
                        if src_lines[ln].split("#")[0].rstrip().endswith(":"):
                            break
                    import textwrap as _tw
                    sig_line = _tw.dedent("\n".join(sig))
                    if first is not None:
                        out.append(Func(f"{prefix}{child.name}", child, child.lineno, child.end_lineno,
                                        first.lineno, doc, sig_line))
                visit(child, f"{prefix}{child.name}.", True)

    visit(tree, "", False)
    return out


def cyclomatic(node: ast.AST) -> int:
    c = 1
    for n in ast.walk(node):
        if isinstance(n, (ast.If, ast.For, ast.While, ast.AsyncFor, ast.IfExp, ast.ExceptHandler,
                          ast.With, ast.AsyncWith, ast.Assert, ast.comprehension, ast.match_case)):
            c += 1
        elif isinstance(n, ast.BoolOp):
            c += len(n.values) - 1
    return c


def replace_segment(src_lines: list[str], node: ast.AST, new_text: str) -> list[str] | None:
    """Replace a single-line expression node's exact source span."""
    if node.lineno != node.end_lineno:
        return None
    i = node.lineno - 1
    line = src_lines[i]
    b = line.encode()
    seg_start = len(b[: node.col_offset].decode(errors="ignore"))
    seg_end = len(b[: node.end_col_offset].decode(errors="ignore"))
    new_line = line[:seg_start] + new_text + line[seg_end:]
    out = list(src_lines)
    out[i] = new_line
    return out
