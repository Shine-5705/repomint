"""Blueprint: a new `click.Duration` parameter type (parsing rules vary per variant)."""
from __future__ import annotations

import random

from .base import TEST_HEADER, Blueprint, Edit, Variant

UNIT_SETS = {
    "smhd": {"s": 1, "m": 60, "h": 3600, "d": 86400},
    "ms-h": {"ms": 0.001, "s": 1, "m": 60, "h": 3600},
    "smhdw": {"s": 1, "m": 60, "h": 3600, "d": 86400, "w": 604800},
}
UNIT_WORDS = {"ms": "milliseconds", "s": "seconds", "m": "minutes", "h": "hours", "d": "days", "w": "weeks"}

PRESETS = [
    # (unit set, compound, bare unit, fractions, max_seconds)
    ("smhd", True, "s", False, None),
    ("ms-h", False, None, True, None),
    ("smhdw", True, "m", False, 7 * 86400),
]


def expected_seconds(p: dict, text: str):
    """Independent spec oracle used only to build the test tables (None = must be rejected)."""
    import re
    units = UNIT_SETS[p["units"]]
    s = text.strip().lower()
    num = r"\d+(?:\.\d+)?" if p["fractions"] else r"\d+"
    if re.fullmatch(num, s):
        if p["bare"] is None:
            return None
        total = float(s) * units[p["bare"]]
    else:
        parts = re.findall(rf"({num})([a-z]+)", s)
        if not parts or "".join(a + b for a, b in parts) != s:
            return None
        if len(parts) > 1 and not p["compound"]:
            return None
        seen = []
        order = list(units)
        for n, u in parts:
            if u not in units or u in seen:
                return None
            seen.append(u)
        # compound parts must go from the largest unit to the smallest
        mags = [units[u] for _, u in parts]
        if mags != sorted(mags, reverse=True):
            return None
        total = sum(float(n) * units[u] for n, u in parts)
    if p["max"] is not None and total > p["max"]:
        return "too_big"
    return total


class DurationBlueprint(Blueprint):
    name = "duration-type"
    family = "new parameter type: quantity parsing"
    extension_point = "click.types.ParamType subclass + top-level export"

    def variants(self, rng: random.Random) -> list[Variant]:
        out = []
        for units, compound, bare, fractions, mx in PRESETS:
            p = dict(units=units, compound=compound, bare=bare, fractions=fractions, max=mx)
            slug = f"{units}-{'compound' if compound else 'single'}-{'bare-' + bare if bare else 'unit-required'}{'-frac' if fractions else ''}{'-max' if mx else ''}"
            out.append(Variant(self.name, self.family, slug, "Add a `click.Duration` parameter type", p,
                               axes={"units": units, "compound": compound, "bare_number_unit": bare or "rejected",
                                     "fractions": fractions, "upper_bound": bool(mx)},
                               difficulty="medium" if not mx else "hard"))
        return out

    def edits(self, v: Variant) -> list[Edit]:
        p = v.params
        units = UNIT_SETS[p["units"]]
        num = r"\d+(?:\.\d+)?" if p["fractions"] else r"\d+"
        code = f'''

class Duration(ParamType[timedelta]):
    """Parse a human-friendly duration such as ``{"1h30m" if p["compound"] else "90s"}`` into a
    :class:`datetime.timedelta`.

    Supported units: {", ".join(f"``{u}`` ({UNIT_WORDS[u]})" for u in units)}.
    {"A bare number is interpreted as " + UNIT_WORDS[p["bare"]] + "." if p["bare"] else "A unit is always required."}
    {"Several components may be combined, largest unit first, without spaces." if p["compound"] else "Only one number-unit component is allowed."}
    {"Fractional numbers such as ``1.5h`` are allowed." if p["fractions"] else "Only whole numbers are allowed."}
    {f"Durations longer than {p['max']} seconds are rejected." if p["max"] else ""}
    """

    name = "duration"
    _units: t.ClassVar[dict[str, float]] = {units!r}

    def convert(
        self, value: t.Any, param: Parameter | None, ctx: Context | None
    ) -> timedelta:
        import re

        if isinstance(value, timedelta):
            return value

        text = str(value).strip().lower()
        number = r"{num}"
        total = 0.0

        if re.fullmatch(number, text):
            {"total = float(text) * self._units[" + repr(p["bare"]) + "]" if p["bare"] else "self.fail(_('{value!r} is missing a unit.').format(value=value), param, ctx)"}
        else:
            parts = re.findall(rf"({{number}})([a-z]+)", text)
            if not parts or "".join(n + u for n, u in parts) != text:
                self.fail(
                    _("{{value!r}} is not a valid duration.").format(value=value), param, ctx
                )
            {"" if p["compound"] else '''if len(parts) > 1:
                self.fail(
                    _("{value!r} has more than one component.").format(value=value),
                    param,
                    ctx,
                )'''}
            previous = None
            for amount, unit in parts:
                if unit not in self._units:
                    self.fail(
                        _("{{unit!r}} is not a known duration unit.").format(unit=unit),
                        param,
                        ctx,
                    )
                size = self._units[unit]
                if previous is not None and size >= previous:
                    self.fail(
                        _("{{value!r}} is not a valid duration.").format(value=value),
                        param,
                        ctx,
                    )
                previous = size
                total += float(amount) * size
        {f"""
        if total > {p['max']}:
            self.fail(
                _("{{value!r}} is longer than the maximum of {p['max']} seconds.").format(
                    value=value
                ),
                param,
                ctx,
            )""" if p["max"] else ""}
        return timedelta(seconds=total)

    def __repr__(self) -> str:
        return "DURATION"
'''
        return [
            Edit("src/click/types.py", "from datetime import datetime\n", "replace",
                 "from datetime import datetime\nfrom datetime import timedelta\n"),
            Edit("src/click/types.py", "\n\nclass DateTimeInfoDict(ParamTypeInfoDict):", "before", code.rstrip("\n")),
            Edit("src/click/__init__.py", "from .types import DateTime as DateTime\n", "after",
                 "from .types import Duration as Duration\n"),
        ]

    def instruction(self, v: Variant) -> str:
        p = v.params
        units = UNIT_SETS[p["units"]]
        rows = "\n".join(f"| `{u}` | {UNIT_WORDS[u]} | {units[u]:g} s |" for u in units)
        ex_ok = "`2h`, `45m`" + (", `1h30m`" if p["compound"] else "") + (", `1.5h`" if p["fractions"] else "") + (f", `{90}` ({UNIT_WORDS[p['bare']]})" if p["bare"] else "")
        return f"""# Add a `click.Duration` parameter type

Command-line tools often take time spans (`--timeout 90s`, `--every 1h30m`). Click has no built-in
type for this, so every application re-implements the parsing. Add a reusable parameter type.

## Requirements

1. Add a new parameter type class `Duration` in `src/click/types.py` and export it as
   `click.Duration`. It must be usable as `type=click.Duration()` on options and arguments and must
   convert values to `datetime.timedelta`. Values that already are a `timedelta` (for example
   defaults) must be returned unchanged. The type's `name` is `"duration"`.
2. Accepted units (matching is case-insensitive, surrounding whitespace is ignored):

| Unit | Meaning | Size |
|---|---|---|
{rows}

3. A component is a number immediately followed by a unit, without spaces, e.g. `45m`.
   - {"Numbers may be whole or decimal (`1.5h`)." if p["fractions"] else "Numbers must be whole numbers; `1.5h` is invalid."}
   - {"Several components may be combined, from the largest unit to the smallest, each unit at most once (`1h30m`, `2d4h`). Components in the wrong order or repeated units (`30m1h`, `1h1h`) are invalid." if p["compound"] else "Exactly one component is allowed; `1h30m` must be rejected with the message `'<value>' has more than one component.`"}
   - {"A bare number without unit is interpreted as " + UNIT_WORDS[p["bare"]] + "." if p["bare"] else "A bare number without unit is rejected with the message `'<value>' is missing a unit.`"}
4. Invalid input is reported as a normal Click usage error (exit code 2) through `self.fail`:
   - unknown unit: `'<unit>' is not a known duration unit.`
   - anything else that does not match the grammar: `'<value>' is not a valid duration.`
{f"5. Durations longer than {p['max']} seconds ({p['max'] // 86400} days) are rejected with `'<value>' is longer than the maximum of {p['max']} seconds.`" if p["max"] else ""}

Examples of valid input: {ex_ok}.

Existing behaviour of Click must not change; all existing tests must keep passing.
"""

    def tests(self, v: Variant) -> str:
        p = v.params
        units = UNIT_SETS[p["units"]]
        biggest = list(units)[0] if p["units"] == "ms-h" else list(units)[-1]
        cand = ["2h", "45m", "1H", " 3s ", "0s", "1h30m", "2d4h", "30m1h", "1h1h", "1.5h", "90", "abc", "", "5x", "10 m",
                "1d", "1w", "250ms", "8d", "2w", "3d1s"]
        valid, invalid, toobig = [], [], []
        for c in cand:
            e = expected_seconds(p, c)
            if e is None:
                invalid.append(c)
            elif e == "too_big":
                toobig.append(c)
            else:
                valid.append((c, e))
        src = TEST_HEADER + f'''
from datetime import timedelta


def make_cli():
    @click.command()
    @click.option("--wait", type=click.Duration())
    def cli(wait):
        click.echo(repr(wait.total_seconds()) if wait is not None else "none")

    return cli


def test_exported_and_named():
    assert click.Duration().name == "duration"
    assert issubclass(click.Duration, click.ParamType)


@pytest.mark.parametrize("text,seconds", {valid!r})
def test_valid_values(text, seconds):
    result = run(make_cli(), ["--wait", text])
    assert result.exit_code == 0, result.output
    assert float(result.output.strip()) == pytest.approx(seconds)


@pytest.mark.parametrize("text", {invalid!r})
def test_invalid_values_are_usage_errors(text):
    result = run(make_cli(), ["--wait", text])
    assert result.exit_code == 2
    assert "Invalid value for '--wait'" in result.output


def test_returns_timedelta_and_passes_through_timedelta():
    t = click.Duration()
    assert t.convert("{"2h" }", None, None) == timedelta(hours=2)
    d = timedelta(minutes=5)
    assert t.convert(d, None, None) is d


def test_default_timedelta():
    @click.command()
    @click.option("--wait", type=click.Duration(), default=timedelta(seconds=7))
    def c(wait):
        click.echo(wait.total_seconds())

    assert run(c, []).output.strip() == "7.0"


def test_unknown_unit_message():
    result = run(make_cli(), ["--wait", "5x"])
    assert "'x' is not a known duration unit." in result.output


def test_bad_grammar_message():
    result = run(make_cli(), ["--wait", "abc"])
    assert "'abc' is not a valid duration." in result.output


def test_argument_usage():
    @click.command()
    @click.argument("span", type=click.Duration())
    def c(span):
        click.echo(int(span.total_seconds()))

    assert run(c, ["45m"]).output.strip() == "2700"
'''
        if not p["compound"]:
            src += '''

def test_compound_rejected_message():
    result = run(make_cli(), ["--wait", "1h30m"])
    assert result.exit_code == 2
    assert "'1h30m' has more than one component." in result.output
'''
        if p["bare"] is None:
            src += '''

def test_bare_number_needs_unit():
    result = run(make_cli(), ["--wait", "90"])
    assert result.exit_code == 2
    assert "'90' is missing a unit." in result.output
'''
        if p["max"]:
            src += f'''

@pytest.mark.parametrize("text", {toobig!r})
def test_upper_bound(text):
    result = run(make_cli(), ["--wait", text])
    assert result.exit_code == 2
    assert "is longer than the maximum of {p["max"]} seconds." in result.output


def test_exactly_max_is_allowed():
    result = run(make_cli(), ["--wait", "{p["max"] // 86400}d"])
    assert result.exit_code == 0, result.output
'''
        return src
