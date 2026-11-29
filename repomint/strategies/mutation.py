"""Semantic bug injection: one small, realistic AST-level defect inside a covered function."""
from __future__ import annotations

import ast
import copy
import random

from ..astutil import cyclomatic, iter_functions, replace_segment
from ..candidate import Candidate
from ..coverage_map import tests_for_range
from ..target import Target

CMP = {ast.Lt: ast.LtE, ast.LtE: ast.Lt, ast.Gt: ast.GtE, ast.GtE: ast.Gt, ast.Eq: ast.NotEq,
       ast.NotEq: ast.Eq, ast.Is: ast.IsNot, ast.IsNot: ast.Is, ast.In: ast.NotIn, ast.NotIn: ast.In}
BIN = {ast.Add: ast.Sub, ast.Sub: ast.Add, ast.Mult: ast.FloorDiv, ast.FloorDiv: ast.Mult,
       ast.Mod: ast.FloorDiv, ast.BitAnd: ast.BitOr, ast.BitOr: ast.BitAnd}
BOOL = {ast.And: ast.Or, ast.Or: ast.And}


def _mutants(expr: ast.AST):
    """Yield (operator_name, new_source) for a single expression node."""
    if isinstance(expr, ast.Compare) and len(expr.ops) == 1 and type(expr.ops[0]) in CMP:
        m = copy.deepcopy(expr)
        m.ops = [CMP[type(expr.ops[0])]()]
        yield f"compare:{type(expr.ops[0]).__name__}->{type(m.ops[0]).__name__}", ast.unparse(m)
    elif isinstance(expr, ast.BinOp) and type(expr.op) in BIN:
        m = copy.deepcopy(expr)
        m.op = BIN[type(expr.op)]()
        yield f"binop:{type(expr.op).__name__}->{type(m.op).__name__}", ast.unparse(m)
    elif isinstance(expr, ast.BoolOp) and type(expr.op) in BOOL:
        m = copy.deepcopy(expr)
        m.op = BOOL[type(expr.op)]()
        yield f"boolop:{type(expr.op).__name__}->{type(m.op).__name__}", ast.unparse(m)
    elif isinstance(expr, ast.UnaryOp) and isinstance(expr.op, ast.Not):
        yield "drop-not", ast.unparse(expr.operand)
    elif isinstance(expr, ast.Constant) and type(expr.value) is int and not isinstance(expr.value, bool):
        yield f"off-by-one:{expr.value}->{expr.value + 1}", repr(expr.value + 1)
    elif isinstance(expr, ast.Subscript) and isinstance(expr.slice, ast.Slice):
        sl = expr.slice
        if sl.lower is None and sl.upper is not None and sl.step is None:
            m = copy.deepcopy(expr)
            m.slice.upper = ast.BinOp(left=m.slice.upper, op=ast.Sub(), right=ast.Constant(1))
            yield "slice-bound:-1", ast.unparse(m)


def _paren(text: str, node: ast.AST) -> str:
    return f"({text})" if isinstance(node, (ast.BoolOp, ast.Compare, ast.BinOp)) else text


def generate(t: Target, line_map, seed: int = 0, per_function: int = 2) -> list[Candidate]:
    rng = random.Random(seed)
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
            options = []
            body_nodes = fn.node.body[1:] if fn.docstring is not None else fn.node.body
            in_fstring = set()
            for stmt in body_nodes:
                for js in ast.walk(stmt):
                    if isinstance(js, ast.JoinedStr):
                        in_fstring |= {id(x) for x in ast.walk(js)}
            for stmt in body_nodes:
                for node in ast.walk(stmt):
                    if id(node) in in_fstring:
                        continue
                    if not hasattr(node, "lineno") or node.lineno != getattr(node, "end_lineno", -1):
                        continue
                    tests = tests_for_range(line_map, rel, node.lineno, node.lineno)
                    if not tests:
                        continue
                    for opname, new_src in _mutants(node):
                        options.append((node, opname, new_src, tests))
            rng.shuffle(options)
            for node, opname, new_src, tests in options[:per_function]:
                original = ast.get_source_segment(src, node) or ""
                new_lines = replace_segment(lines, node, _paren(new_src, node) if isinstance(node, ast.BoolOp) else new_src)
                if new_lines is None:
                    continue
                broken = "".join(new_lines)
                try:
                    ast.parse(broken)
                except SyntaxError:
                    continue
                if broken == src:
                    continue
                cands.append(Candidate(
                    kind="mutation", file=rel, symbol=fn.qualname, broken={rel: broken},
                    relevant_tests=tests,
                    meta={"line": node.lineno, "operator": opname, "original_segment": original,
                          "mutated_segment": new_src, "docstring": fn.docstring, "signature": fn.signature,
                          "cyclomatic": cyclomatic(fn.node)},
                ))
    rng.shuffle(cands)
    return cands
