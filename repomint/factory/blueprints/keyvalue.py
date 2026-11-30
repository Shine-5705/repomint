"""Blueprint: a new `click.KeyValue` parameter type for `key=value` style options."""
from __future__ import annotations

import random
import re

from .base import TEST_HEADER, Blueprint, Edit, Variant

PRESETS = [
    dict(slug="eq-str-empty-ok", sep="=", value="str", key_rule="nonempty", fold=False, strip=False, empty_value=True),
    dict(slug="colon-int-folded-keys", sep=":", value="int", key_rule="nonempty", fold=True, strip=False, empty_value=False),
    dict(slug="eq-float-identifier-strip", sep="=", value="float", key_rule="identifier", fold=False, strip=True, empty_value=False),
]
VALUE_META = {"str": "VALUE", "int": "INTEGER", "float": "FLOAT"}


def expected(p: dict, text: str):
    """Independent oracle for the test tables: (key, value) or an error tag."""
    if p["sep"] not in text:
        return "no_sep"
    key, value = text.split(p["sep"], 1)
    if p["strip"]:
        key, value = key.strip(), value.strip()
    if not key:
        return "empty_key"
    if p["key_rule"] == "identifier" and not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", key):
        return "bad_key"
    if p["fold"]:
        key = key.lower()
    if value == "" and not p["empty_value"]:
        return "empty_value"
    if p["value"] == "int":
        try:
            value = int(value)
        except ValueError:
            return "bad_value"
    elif p["value"] == "float":
        try:
            value = float(value)
        except ValueError:
            return "bad_value"
    return (key, value)


class KeyValueBlueprint(Blueprint):
    name = "keyvalue-type"
    family = "new parameter type: structured pairs"
    extension_point = "click.types.ParamType subclass + top-level export"

    def variants(self, rng: random.Random) -> list[Variant]:
        return [Variant(self.name, self.family, p["slug"], "Add a `click.KeyValue` parameter type", dict(p),
                        axes={"separator": p["sep"], "value_type": p["value"], "key_rule": p["key_rule"],
                              "case_folded_keys": p["fold"], "strip_whitespace": p["strip"],
                              "empty_value_allowed": p["empty_value"]},
                        difficulty="easy" if p["value"] == "str" else "medium") for p in PRESETS]

    def edits(self, v: Variant) -> list[Edit]:
        p = v.params
        sep = p["sep"]
        conv = {"str": "", "int": "INT", "float": "FLOAT"}[p["value"]]
        lines = [f'''

class KeyValue(ParamType[tuple[str, t.Any]]):
    """Parse ``KEY{sep}VALUE`` into a ``(key, value)`` tuple; use with ``multiple=True`` for
    repeated settings such as ``--set a{sep}1 --set b{sep}2``.
    """

    name = "key-value"
    separator = {sep!r}

    def get_metavar(self, param: Parameter, ctx: Context) -> str | None:
        return "KEY{sep}{VALUE_META[p["value"]]}"

    def convert(
        self, value: t.Any, param: Parameter | None, ctx: Context | None
    ) -> tuple[str, t.Any]:
        if isinstance(value, tuple):
            return value
        text = str(value)
        if self.separator not in text:
            self.fail(
                _("{{value!r}} is not a KEY{sep}VALUE pair.").format(value=text), param, ctx
            )
        key, raw = text.split(self.separator, 1)''']
        if p["strip"]:
            lines.append("        key, raw = key.strip(), raw.strip()")
        lines.append('''        if not key:
            self.fail(_("{value!r} has an empty key.").format(value=text), param, ctx)''')
        if p["key_rule"] == "identifier":
            lines.append('''        import re

        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", key):
            self.fail(_("{key!r} is not a valid key.").format(key=key), param, ctx)''')
        if p["fold"]:
            lines.append("        key = key.lower()")
        if not p["empty_value"]:
            lines.append('''        if raw == "":
            self.fail(_("Key {key!r} has no value.").format(key=key), param, ctx)''')
        if conv:
            lines.append(f'''        try:
            converted = {conv}.convert(raw, param, ctx)
        except BadParameter as e:
            self.fail(
                _("Invalid value for key {{key!r}}: {{message}}").format(key=key, message=e.message),
                param,
                ctx,
            )
        return (key, converted)''')
        else:
            lines.append("        return (key, raw)")
        code = "\n".join(lines) + "\n"
        return [
            Edit("src/click/types.py", "\n\nclass DateTimeInfoDict(ParamTypeInfoDict):", "before", code.rstrip("\n")),
            Edit("src/click/__init__.py", "from .types import IntRange as IntRange\n", "after",
                 "from .types import KeyValue as KeyValue\n"),
        ]

    def anchors(self):
        return [("src/click/types.py", "\n\nclass DateTimeInfoDict(ParamTypeInfoDict):"),
                ("src/click/__init__.py", "from .types import IntRange as IntRange\n"),
                ("src/click/types.py", "\nINT: t.Final[IntParamType] = IntParamType()\n"),
                ("src/click/types.py", "\nFLOAT: t.Final[FloatParamType] = FloatParamType()\n"),
                ("src/click/types.py", "from .exceptions import BadParameter\n")]

    def instruction(self, v: Variant) -> str:
        p = v.params
        sep = p["sep"]
        vt = {"str": "kept as a string", "int": "converted with `click.INT`", "float": "converted with `click.FLOAT`"}[p["value"]]
        reqs = [
            f"Add `click.KeyValue`, a `ParamType` exported from the top-level `click` package, with `name = \"key-value\"`.",
            f"`convert` splits the input at the **first** `{sep}` into a key and a value and returns the tuple `(key, value)`. Values that are already tuples are returned unchanged.",
            f"Input without `{sep}` fails with `'<input>' is not a KEY{sep}VALUE pair.` (input shown with `repr`).",
            ("Surrounding whitespace is stripped from the key and from the value before any other check." if p["strip"]
             else "Whitespace is significant and is not stripped."),
            "An empty key fails with `'<input>' has an empty key.`",
            ("Keys must be identifiers (`[A-Za-z_][A-Za-z0-9_]*`); other keys fail with `'<key>' is not a valid key.`"
             if p["key_rule"] == "identifier" else "Any non-empty key is accepted."),
            ("Keys are case-folded to lower case." if p["fold"] else "Keys keep their case."),
            ("An empty value is allowed and returned as `''`." if p["empty_value"]
             else "An empty value fails with `Key '<key>' has no value.`"),
            f"The value is {vt}." + ("" if p["value"] == "str" else
                                     " If that conversion fails, fail with `Invalid value for key '<key>': <message of the inner error>`."),
            f"`get_metavar` returns `KEY{sep}{VALUE_META[p['value']]}`, so `--help` shows e.g. `--set KEY{sep}{VALUE_META[p['value']]}`.",
            "All failures are usage errors raised through `self.fail` (exit code 2 on the command line).",
        ]
        body = "\n".join(f"{i}. {r}" for i, r in enumerate(reqs, 1))
        return f"""# `click.KeyValue` parameter type

CLIs often take repeated settings like `--set name{sep}value`. Add a reusable parameter type for them.

## Requirements

{body}

Existing behaviour must not change; all existing tests must keep passing. Only changes under `src/`
are evaluated.
"""

    def tests(self, v: Variant) -> str:
        p = v.params
        sep = p["sep"]
        cases = [f"name{sep}demo", f"Region{sep}EU", f"url{sep}http://x/?a=b", f"n{sep}42", f"k{sep}", f"{sep}v",
                 "novalue", f" pad {sep} 7 ", f"2fast{sep}1", f"x{sep}1.5", f"x{sep}abc", f"a{sep}b{sep}c"]
        if p["value"] == "int":
            cases += [f"retries{sep}-3"]
        good = [(c, expected(p, c)) for c in cases if isinstance(expected(p, c), tuple)]
        bad = [(c, expected(p, c)) for c in cases if not isinstance(expected(p, c), tuple)]
        msg = {"no_sep": f"is not a KEY{sep}VALUE pair.", "empty_key": "has an empty key.",
               "bad_key": "is not a valid key.", "empty_value": "has no value.", "bad_value": "Invalid value for key"}
        src = TEST_HEADER + f'''

def make_cli():
    @click.command()
    @click.option("--set", "settings", type=click.KeyValue(), multiple=True)
    def cli(settings):
        click.echo(repr(list(settings)))

    return cli


@pytest.mark.parametrize("text,expected", {good!r})
def test_valid_pairs(text, expected):
    assert click.KeyValue().convert(text, None, None) == expected


@pytest.mark.parametrize("text,fragment", {[(c, msg[e]) for c, e in bad]!r})
def test_invalid_pairs(text, fragment):
    with pytest.raises(click.BadParameter) as exc:
        click.KeyValue().convert(text, None, None)
    assert fragment in exc.value.message


def test_cli_multiple():
    result = run(make_cli(), ["--set", {good[0][0]!r}, "--set", {good[-1][0]!r}])
    assert result.exit_code == 0, result.output
    assert result.output.strip() == repr([{good[0][1]!r}, {good[-1][1]!r}])


def test_cli_error_exit_code():
    result = run(make_cli(), ["--set", "novalue"])
    assert result.exit_code == 2
    assert "is not a KEY{sep}VALUE pair." in result.output


def test_metavar_in_help():
    assert "--set KEY{sep}{VALUE_META[p["value"]]}" in run(make_cli(), ["--help"]).output


def test_tuple_passthrough_and_name():
    assert click.KeyValue().convert(("a", 1), None, None) == ("a", 1)
    assert click.KeyValue.name == "key-value"
'''
        return src
