import itertools
"""Unit tests for the feature factory that do not need a click checkout or Docker."""
import ast
import json
import random
import subprocess
import sys
import textwrap

import pytest

from repomint.factory import harbor
from repomint.factory.blueprints import ALL
from repomint.factory.blueprints.base import Edit, apply_edits
from repomint.factory.mutate import mutants


def _grade(tmp_path, feat, reg, f2p, p2p):
    def dump(path, cases):
        path.write_text(json.dumps({n: {"outcome": "passed" if ok else "failed"} for n, ok in cases.items()}))

    dump(tmp_path / "f.json", feat)
    dump(tmp_path / "r.json", reg)
    (tmp_path / "f2p.json").write_text(json.dumps(f2p))
    (tmp_path / "p2p.json").write_text(json.dumps(p2p))
    (tmp_path / "grade.py").write_text(harbor.GRADE_PY)
    out = subprocess.run([sys.executable, str(tmp_path / "grade.py"), str(tmp_path / "f.json"), str(tmp_path / "r.json"),
                          str(tmp_path / "f2p.json"), str(tmp_path / "p2p.json")], capture_output=True, text=True)
    return float(out.stdout.split()[0])


F2P = ["test_feature.py::test_a", "test_feature.py::test_b[x]"]
P2P = ["tests/test_core.py::TestX::test_y", "tests/test_compat.py::test_ansi[\\x1b[1;38:2::255:0:0m]"]
REG_OK = {n: True for n in P2P}


def test_reward_all_pass(tmp_path):
    feat = {F2P[0]: True, F2P[1]: True}
    assert _grade(tmp_path, feat, REG_OK, F2P, P2P) == 1.0


def test_reward_partial(tmp_path):
    feat = {F2P[0]: True, F2P[1]: False}
    assert _grade(tmp_path, feat, REG_OK, F2P, P2P) == 0.5


def test_reward_zero_on_regression(tmp_path):
    feat = {F2P[0]: True, F2P[1]: True}
    assert _grade(tmp_path, feat, {P2P[0]: True, P2P[1]: False}, F2P, P2P) == 0.0


def test_reward_zero_when_regression_missing(tmp_path):
    feat = {F2P[0]: True, F2P[1]: True}
    assert _grade(tmp_path, feat, {}, F2P, P2P) == 0.0


def test_apply_edits_requires_unique_anchor(tmp_path):
    (tmp_path / "m.py").write_text("a = 1\na = 1\n")
    with pytest.raises(ValueError):
        apply_edits(tmp_path, [Edit("m.py", "a = 1\n", "after", "b = 2\n")])
    (tmp_path / "m.py").write_text("a = 1\n")
    apply_edits(tmp_path, [Edit("m.py", "a = 1\n", "after", "b = 2\n")])
    assert (tmp_path / "m.py").read_text() == "a = 1\nb = 2\n"


def test_mutants_only_touch_added_lines():
    src = textwrap.dedent("""
        def f(x):
            if x > 1:
                return x + 1
            return x - 1
    """).lstrip()
    ms = mutants("m.py", src, {2, 3}, limit=50)
    assert ms and all(m.line in {2, 3} for m in ms)
    assert all(m.source != src for m in ms)


@pytest.mark.parametrize("bp_cls", ALL, ids=lambda b: b.name)
def test_blueprints_render(bp_cls):
    bp = bp_cls()
    vs = bp.variants(random.Random(7))
    assert len(vs) >= 2
    axes = [json.dumps(v.axes, sort_keys=True) for v in vs]
    assert len(set(axes)) == len(axes), "variants must differ in behaviour axes, not only names"
    for a, b in itertools.combinations(vs, 2):
        keys = set(a.axes) | set(b.axes)
        assert sum(a.axes.get(k) != b.axes.get(k) for k in keys) >= 2, (a.slug, b.slug, "differ in < 2 rule axes")
    for v in vs:
        ast.parse(bp.tests(v))
        assert "## Requirements" in bp.instruction(v)
        for e in bp.edits(v):
            if e.file.endswith(".py") and e.op == "append":
                ast.parse(e.text)
