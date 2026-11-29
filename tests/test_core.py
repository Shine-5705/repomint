import ast
import subprocess
import textwrap

from repomint import statement as st
from repomint.astutil import iter_functions
from repomint.grade import files_in_patch
from repomint.pipeline import changed_lines, udiff
from repomint.strategies.mutation import _mutants

SRC = textwrap.dedent('''
    def clamp(x, lo, hi):
        """Clamp x into [lo, hi]."""
        if x < lo:
            return lo
        if x > hi:
            return hi
        return x
''').lstrip()


def test_iter_functions_finds_body_after_docstring():
    fns = iter_functions(ast.parse(SRC), SRC.splitlines())
    assert [f.qualname for f in fns] == ["clamp"]
    assert fns[0].body_start == 3 and fns[0].docstring == "Clamp x into [lo, hi]."


def test_mutants_parse_and_change_code():
    tree = ast.parse(SRC)
    produced = [m for n in ast.walk(tree) for m in _mutants(n)]
    ops = {op.split(":")[0] for op, _ in produced}
    assert "compare" in ops
    for _, new in produced:
        ast.parse(new)


def test_udiff_roundtrips_with_git_apply(tmp_path):
    (tmp_path / "m.py").write_text(SRC)
    broken = SRC.replace("x < lo", "x <= lo")
    patch = udiff("m.py", SRC, broken)
    assert changed_lines(patch) == 2 and files_in_patch(patch) == ["m.py"]
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    subprocess.run(["git", "apply", "-"], cwd=tmp_path, input=patch, text=True, check=True)
    assert (tmp_path / "m.py").read_text() == broken


def test_leak_detector():
    secret = "    return sorted(items, key=lambda kv: kv[1], reverse=True)\n"
    assert st.leaks("Implement it like `return sorted(items, key=lambda kv: kv[1], reverse=True)`", [secret])
    assert not st.leaks("Implement ranking by value, highest first.", [secret])


def test_failure_message_scrubs_addresses():
    assert "0x…" in st._clean_msg("KeyError: <Foo object at 0x7f92d4330f20>")
