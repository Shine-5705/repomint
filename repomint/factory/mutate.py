"""Mutation testing of a reference implementation.

Only lines *added* by the reference patch are mutated, so a surviving mutant means the feature tests
do not pin down part of the requested behaviour. Operators are single-token AST edits.
"""
from __future__ import annotations

import ast
import copy
from dataclasses import dataclass

CMP_SWAP = {ast.Lt: ast.LtE, ast.LtE: ast.Lt, ast.Gt: ast.GtE, ast.GtE: ast.Gt, ast.Eq: ast.NotEq,
            ast.NotEq: ast.Eq, ast.In: ast.NotIn, ast.NotIn: ast.In, ast.Is: ast.IsNot, ast.IsNot: ast.Is}
BIN_SWAP = {ast.Add: ast.Sub, ast.Sub: ast.Add, ast.Mult: ast.Div, ast.Div: ast.Mult, ast.FloorDiv: ast.Mult,
            ast.Mod: ast.FloorDiv}


@dataclass
class Mutant:
    file: str
    line: int
    op: str
    source: str  # full mutated file text


class _Collector(ast.NodeVisitor):
    def __init__(self, lines: set[int]):
        self.lines = lines
        self.sites: list[tuple[str, ast.AST]] = []

    def generic_visit(self, node):
        ln = getattr(node, "lineno", None)
        if ln in self.lines:
            if isinstance(node, ast.Compare) and type(node.ops[0]) in CMP_SWAP:
                self.sites.append(("compare", node))
            elif isinstance(node, ast.BinOp) and type(node.op) in BIN_SWAP:
                self.sites.append(("binop", node))
            elif isinstance(node, ast.BoolOp):
                self.sites.append(("boolop", node))
            elif isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
                self.sites.append(("drop-not", node))
            elif isinstance(node, ast.Constant) and isinstance(node.value, bool):
                self.sites.append(("flip-bool", node))
            elif isinstance(node, ast.Constant) and type(node.value) is int:
                self.sites.append(("off-by-one", node))
            elif isinstance(node, ast.Constant) and isinstance(node.value, str) and 0 < len(node.value) <= 12:
                self.sites.append(("string", node))
            elif isinstance(node, ast.Return) and node.value is not None:
                self.sites.append(("return-none", node))
            elif isinstance(node, ast.If):
                self.sites.append(("negate-if", node))
            elif isinstance(node, ast.Expr) and isinstance(node.value, ast.Call):
                self.sites.append(("delete-call", node))
        super().generic_visit(node)


def _apply(op: str, node: ast.AST) -> None:
    if op == "compare":
        node.ops[0] = CMP_SWAP[type(node.ops[0])]()
    elif op == "binop":
        node.op = BIN_SWAP[type(node.op)]()
    elif op == "boolop":
        node.op = ast.Or() if isinstance(node.op, ast.And) else ast.And()
    elif op == "drop-not":
        pass  # handled by replacement below
    elif op == "flip-bool":
        node.value = not node.value
    elif op == "off-by-one":
        node.value = node.value + 1
    elif op == "string":
        node.value = node.value + "X"
    elif op == "return-none":
        node.value = ast.Constant(None)
    elif op == "negate-if":
        node.test = ast.UnaryOp(ast.Not(), node.test)
    elif op == "delete-call":
        pass


class _Replace(ast.NodeTransformer):
    def __init__(self, target, op):
        self.target, self.op = target, op

    def visit(self, node):
        if node is self.target:
            if self.op == "drop-not":
                return node.operand
            if self.op == "delete-call":
                return ast.Pass()
            _apply(self.op, node)
            return node
        return super().visit(node)


def mutants(file: str, source: str, added_lines: set[int], limit: int = 40) -> list[Mutant]:
    tree = ast.parse(source)
    col = _Collector(added_lines)
    col.visit(tree)
    out, seen = [], set()
    for idx, (op, _node) in enumerate(col.sites):
        t2 = copy.deepcopy(tree)
        c2 = _Collector(added_lines)
        c2.visit(t2)
        target = c2.sites[idx][1]
        t2 = _Replace(target, op).visit(t2)
        ast.fix_missing_locations(t2)
        try:
            new = ast.unparse(t2)
        except Exception:
            continue
        if new in seen:
            continue
        seen.add(new)
        out.append(Mutant(file, getattr(target, "lineno", 0), op, new))
    # spread the sample across the patch rather than taking the first N sites
    if len(out) > limit:
        step = len(out) / limit
        out = [out[int(i * step)] for i in range(limit)]
    return out
