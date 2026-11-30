"""Blueprint: a new `click.ByteSize` parameter type (unit system and rounding rules vary)."""
from __future__ import annotations

import math
import random
import re

from .base import TEST_HEADER, Blueprint, Edit, Variant

SI = {"b": 1, "kb": 10**3, "mb": 10**6, "gb": 10**9, "tb": 10**12}
IEC = {"kib": 2**10, "mib": 2**20, "gib": 2**30, "tib": 2**40}
BIN_SHORT = {"b": 1, "k": 2**10, "kb": 2**10, "m": 2**20, "mb": 2**20, "g": 2**30, "gb": 2**30, "t": 2**40, "tb": 2**40}

PRESETS = [
    dict(slug="si-and-iec-whole", units={**SI, **IEC}, bare=True, frac="whole", max=None, reject_iec=False,
         desc="decimal (kB, MB, ...) and binary (KiB, MiB, ...) units; a fractional result must be a whole number of bytes"),
    dict(slug="binary-short-max", units=BIN_SHORT, bare=True, frac="none", max=2**30, reject_iec=False,
         desc="powers of 1024 with short suffixes (K, M, G, T, optionally followed by B); whole numbers only; at most 1 GiB"),
    dict(slug="si-only-floor", units=SI, bare=False, frac="floor", max=None, reject_iec=True,
         desc="decimal units only, a unit is required, fractional results are rounded down"),
]


def oracle(p: dict, text: str):
    s = text.strip().lower()
    m = re.fullmatch(r"(\d+(?:\.\d+)?)\s*([a-z]*)", s)
    if not m:
        return ("invalid", None)
    num, unit = m.groups()
    if not unit:
        if not p["bare"]:
            return ("missing", None)
        unit = "b"
    if p["frac"] == "none" and "." in num:
        return ("invalid", None)
    if unit not in p["units"]:
        if p["reject_iec"] and unit in IEC:
            return ("iec", unit)
        return ("unknown", unit)
    from fractions import Fraction
    val = Fraction(num) * p["units"][unit]
    if val.denominator != 1:
        if p["frac"] == "whole":
            return ("notwhole", None)
        val = math.floor(val)
    val = int(val)
    if p["max"] is not None and val > p["max"]:
        return ("toobig", None)
    return ("ok", val)


class ByteSizeBlueprint(Blueprint):
    name = "bytesize-type"
    family = "new parameter type: quantity parsing"
    extension_point = "click.types.ParamType subclass + top-level export"

    def variants(self, rng: random.Random) -> list[Variant]:
        out = []
        for p in PRESETS:
            out.append(Variant(self.name, self.family, p["slug"], "Add a `click.ByteSize` parameter type", dict(p),
                               axes={"unit_system": p["slug"].split("-")[0], "bare_number": p["bare"],
                                     "fractions": p["frac"], "upper_bound": bool(p["max"]),
                                     "binary_units_rejected": p["reject_iec"]},
                               difficulty="medium"))
        return out

    def edits(self, v: Variant) -> list[Edit]:
        p = v.params
        frac_code = {
            "whole": """if value_bytes.denominator != 1:
                self.fail(
                    _("{value!r} is not a whole number of bytes.").format(value=value),
                    param,
                    ctx,
                )""",
            "floor": """if value_bytes.denominator != 1:
                value_bytes = Fraction(math.floor(value_bytes))""",
            "none": "",
        }[p["frac"]]
        code = f'''

class ByteSize(ParamType[int]):
    """Parse a size such as ``10MB`` into an integer number of bytes.

    Units: {p["desc"]}. Unit matching is case-insensitive and a single space is allowed
    between number and unit.
    """

    name = "byte size"
    _units: t.ClassVar[dict[str, int]] = {p["units"]!r}

    def convert(self, value: t.Any, param: Parameter | None, ctx: Context | None) -> int:
        import math
        import re
        from fractions import Fraction

        if isinstance(value, int) and not isinstance(value, bool):
            return value

        match = re.fullmatch(r"(\\d+(?:\\.\\d+)?)\\s*([a-z]*)", str(value).strip().lower())
        if match is None:
            self.fail(_("{{value!r}} is not a valid byte size.").format(value=value), param, ctx)
        number, unit = match.groups()
        if not unit:
            {"unit = 'b'" if p["bare"] else "self.fail(_('{value!r} is missing a unit.').format(value=value), param, ctx)"}
        {"" if p["frac"] != "none" else '''if "." in number:
            self.fail(_("{value!r} is not a valid byte size.").format(value=value), param, ctx)'''}
        if unit not in self._units:
            {"" if not p["reject_iec"] else '''if unit in ("kib", "mib", "gib", "tib"):
                self.fail(
                    _("{unit!r} is a binary unit; use decimal units such as MB.").format(
                        unit=unit
                    ),
                    param,
                    ctx,
                )'''}
            self.fail(_("{{unit!r}} is not a known size unit.").format(unit=unit), param, ctx)
        value_bytes = Fraction(number) * self._units[unit]
        {frac_code}
        result = int(value_bytes)
        {"" if not p["max"] else f'''if result > {p["max"]}:
            self.fail(
                _("{{value!r}} exceeds the maximum of {p["max"]} bytes.").format(value=value),
                param,
                ctx,
            )'''}
        return result

    def __repr__(self) -> str:
        return "BYTESIZE"
'''
        code = "\n".join(l for l in code.split("\n") if l.strip() or True)
        return [
            Edit("src/click/types.py", "\n\nclass DateTimeInfoDict(ParamTypeInfoDict):", "before", code.rstrip("\n")),
            Edit("src/click/__init__.py", "from .types import BOOL as BOOL\n", "after",
                 "from .types import ByteSize as ByteSize\n"),
        ]

    def instruction(self, v: Variant) -> str:
        p = v.params
        rows = "\n".join(f"| `{u}` | {m:,} |" for u, m in p["units"].items())
        rules = [
            "Input is a number immediately followed by an optional single space and a unit, e.g. `10MB` or `10 MB`. Unit matching is case-insensitive and surrounding whitespace is ignored.",
            "A number without unit is a number of bytes." if p["bare"] else "A unit is required. A bare number is rejected with `'<value>' is missing a unit.`",
            {"whole": "Decimal numbers are allowed (`1.5KiB`), but the result must be a whole number of bytes; otherwise fail with `'<value>' is not a whole number of bytes.`",
             "floor": "Decimal numbers are allowed (`1.5kB`); a fractional number of bytes is rounded down (`0.0015kB` is 1 byte).",
             "none": "Only whole numbers are allowed; `1.5M` is invalid."}[p["frac"]],
            "Values that already are `int` (e.g. defaults) are returned unchanged.",
            "Errors are normal Click usage errors (exit code 2) raised via `self.fail`:\n   - input that does not match the grammar: `'<value>' is not a valid byte size.`\n   - unknown unit: `'<unit>' is not a known size unit.` (the unit as typed, lower-cased)",
        ]
        if p["reject_iec"]:
            rules.append("Binary units (`KiB`, `MiB`, `GiB`, `TiB`) are rejected with `'<unit>' is a binary unit; use decimal units such as MB.` (unit lower-cased)")
        if p["max"]:
            rules.append(f"Sizes above {p['max']:,} bytes are rejected with `'<value>' exceeds the maximum of {p['max']} bytes.`")
        body = "\n".join(f"{i}. {r}" for i, r in enumerate(rules, 3))
        return f"""# Add a `click.ByteSize` parameter type

Tools that take sizes (`--max-upload 25MB`, `--cache 512M`) currently parse them by hand. Add a
parameter type for this.

## Requirements

1. Add a class `ByteSize` in `src/click/types.py`, exported as `click.ByteSize`, usable as
   `type=click.ByteSize()`. It converts to an `int` number of bytes. Its `name` is `"byte size"`.
2. Supported units ({p["desc"]}):

| Unit (case-insensitive) | Bytes |
|---|---|
{rows}

{body}

Existing behaviour must not change; all existing tests must keep passing. Only changes under `src/`
are evaluated.
"""

    def tests(self, v: Variant) -> str:
        p = v.params
        cands = ["10", "10b", "1kb", "1KB", "1 MB", "2kib", "1.5kib", "1.5kb", "0.0015kb", "3k", "512M", "1g", "2gb",
                 "1.5m", "5xb", "abc", "-1kb", "1tb", "1024mib", "1gib", " 7 kb ", "1.2.3"]
        ok, bad = [], {}
        for c in cands:
            kind, val = oracle(p, c)
            if kind == "ok":
                ok.append((c, val))
            else:
                bad.setdefault(kind, []).append((c, val))
        src = TEST_HEADER + f'''

def make_cli(**kw):
    @click.command()
    @click.option("--size", type=click.ByteSize(), **kw)
    def cli(size):
        click.echo(repr(size))

    return cli


def test_exported():
    assert issubclass(click.ByteSize, click.ParamType)
    assert click.ByteSize().name == "byte size"


@pytest.mark.parametrize("text,expected", {ok!r})
def test_valid_sizes(text, expected):
    result = run(make_cli(), ["--size", text])
    assert result.exit_code == 0, result.output
    assert result.output.strip() == repr(expected)


def test_int_default_passthrough():
    result = run(make_cli(default=4096), [])
    assert result.output.strip() == "4096"


def test_result_is_int():
    value = click.ByteSize().convert({ok[0][0]!r}, None, None)
    assert type(value) is int
'''
        msgs = {"invalid": "is not a valid byte size.", "unknown": "is not a known size unit.",
                "missing": "is missing a unit.", "notwhole": "is not a whole number of bytes.",
                "iec": "is a binary unit; use decimal units such as MB.",
                "toobig": f"exceeds the maximum of {p['max']} bytes."}
        for kind, items in bad.items():
            exp = []
            for c, unit in items:
                if kind in ("unknown", "iec"):
                    exp.append((c, f"'{unit}' " + msgs[kind]))
                else:
                    exp.append((c, f"'{c}' " + msgs[kind]))
            src += f'''

@pytest.mark.parametrize("text,message", {exp!r})
def test_rejected_{kind}(text, message):
    result = run(make_cli(), ["--size", text])
    assert result.exit_code == 2
    assert message in result.output
'''
        return src
