"""Blueprint: a `step=` constraint for `click.IntRange` / `click.FloatRange`."""
from __future__ import annotations

import random

from .base import TEST_HEADER, Blueprint, Edit, Variant

PRESETS = [
    dict(slug="int-reject-describe", types=("IntRange",), snap=False, describe=True),
    dict(slug="int-clamp-snaps-down", types=("IntRange",), snap=True, describe=False),
    dict(slug="int-and-float-reject-silent", types=("IntRange", "FloatRange"), snap=False, describe=False),
]

BASE_INIT = ("        max_open: bool = False,\n        clamp: bool = False,\n    ) -> None:\n        self.min = min\n"
             "        self.max = max\n        self.min_open = min_open\n        self.max_open = max_open\n        self.clamp = clamp\n")
RANGE_FAIL = ("        if lt_min or gt_max:\n            self.fail(\n                _(\"{value} is not in the range {range}.\").format(\n"
              "                    value=rv, range=self._describe_range()\n                ),\n                param,\n                ctx,\n"
              "            )\n\n        return rv\n")
DESCRIBE_END = ("        lop = \"<\" if self.min_open else \"<=\"\n        rop = \"<\" if self.max_open else \"<=\"\n"
                "        return f\"{self.min}{lop}x{rop}{self.max}\"\n")
FLOAT_INIT = ("        clamp: bool = False,\n    ) -> None:\n        super().__init__(\n"
              "            min=min, max=max, min_open=min_open, max_open=max_open, clamp=clamp\n        )\n")


class RangeStepBlueprint(Blueprint):
    name = "range-step"
    family = "rule change in an existing type: numeric ranges"
    extension_point = "click.types._NumberRangeBase (IntRange / FloatRange)"

    def variants(self, rng: random.Random) -> list[Variant]:
        return [Variant(self.name, self.family, p["slug"], "Add a `step` constraint to range types", dict(p),
                        axes={"types": "+".join(p["types"]), "clamp_snaps_to_step": p["snap"],
                              "step_in_range_description": p["describe"]},
                        difficulty="medium" if len(p["types"]) == 1 else "hard") for p in PRESETS]

    def edits(self, v: Variant) -> list[Edit]:
        p = v.params
        float_ok = "FloatRange" in p["types"]
        init_check = ""
        snap = '''
                if self.clamp:
                    return origin + math.floor(offset) * self.step  # type: ignore[return-value]''' if p["snap"] else ""
        e = [
            Edit("src/click/types.py", BASE_INIT, "replace",
                 "        max_open: bool = False,\n        clamp: bool = False,\n        step: _FloatValueT_co | None = None,\n"
                 "    ) -> None:\n        self.min = min\n        self.max = max\n        self.min_open = min_open\n"
                 "        self.max_open = max_open\n        self.clamp = clamp\n"
                 "        if step is not None and not step > 0:\n            raise ValueError(\"'step' must be greater than 0.\")"
                 + init_check + "\n        self.step = step\n"),
            Edit("src/click/types.py", RANGE_FAIL, "replace",
                 RANGE_FAIL.replace("\n        return rv\n", f'''
        if self.step is not None:
            import math

            origin = min if min is not None else 0
            offset = (rv - origin) / self.step
            if abs(offset - round(offset)) > 1e-9:{snap}
                self.fail(
                    _("{{value}} is not a multiple of {{step}} counting from {{origin}}.").format(
                        value=rv, step=self.step, origin=origin
                    ),
                    param,
                    ctx,
                )

        return rv
''')),
        ]
        if p["describe"]:
            e.append(Edit("src/click/types.py", "    def _describe_range(self) -> str:\n        \"\"\"Describe the range for use in help text.\"\"\"\n",
                          "replace",
                          "    def _describe_range(self) -> str:\n        \"\"\"Describe the range for use in help text.\"\"\"\n"
                          "        text = self._describe_bounds()\n"
                          "        if self.step is not None:\n            text = f\"{text}, step {self.step}\"\n"
                          "        return text\n\n"
                          "    def _describe_bounds(self) -> str:\n"))
        if float_ok:
            e.append(Edit("src/click/types.py", FLOAT_INIT, "replace",
                          "        clamp: bool = False,\n        step: float | None = None,\n    ) -> None:\n        super().__init__(\n"
                          "            min=min, max=max, min_open=min_open, max_open=max_open, clamp=clamp, step=step\n        )\n"))
        return e

    def anchors(self):
        return [("src/click/types.py", BASE_INIT), ("src/click/types.py", RANGE_FAIL), ("src/click/types.py", FLOAT_INIT),
                ("src/click/types.py", "    def _describe_range(self) -> str:\n        \"\"\"Describe the range for use in help text.\"\"\"\n")]

    def instruction(self, v: Variant) -> str:
        p = v.params
        float_ok = "FloatRange" in p["types"]
        types = " and ".join(f"`click.{t}`" for t in p["types"])
        reqs = [
            f"{types} accept a new keyword argument `step` (default `None`, meaning no step constraint), stored as `.step`. A `step` that is not greater than 0 raises `ValueError` at construction.",
            "" if float_ok else "Only `IntRange` supports `step`: `FloatRange` keeps its current signature (passing `step` to it is a `TypeError`).",
            "With a step, a value is valid only if `(value - origin)` is a whole multiple of `step`, where `origin` is `min` if given, otherwise `0`." + (" For floats, a difference within `1e-9` of a whole multiple counts as a multiple." if float_ok else ""),
            "Invalid values fail with a usage error (exit code 2): `<value> is not a multiple of <step> counting from <origin>.` (values formatted with `str()` after conversion, e.g. `7 is not a multiple of 5 counting from 0.`). The range bounds are checked first, so out-of-range values keep the existing range error.",
            ("When `clamp=True`, a value inside the range that is not on a step is instead snapped **down** to the nearest valid step (`origin + floor((value - origin) / step) * step`) without error. Out-of-range values are clamped to the bound exactly as before (the bound itself is not re-snapped)." if p["snap"] else "`clamp=True` keeps its existing meaning (only out-of-range values are clamped); an in-range value that is not on a step is still an error."),
            ("The range description used in help text, error messages and `repr()` gains a `, step <step>` suffix when a step is set, e.g. `0<=x<=100, step 5`; without a step it is unchanged." if p["describe"] else "The range description used in help text and errors is unchanged."),
        ]
        reqs = [r for r in reqs if r]
        body = "\n".join(f"{i}. {r}" for i, r in enumerate(reqs, 1))
        return f"""# Step constraint for range types

Options like `--port-offset` or `--percent` often accept only every *n*-th value
(`0, 5, 10, ...`). Add a `step` constraint to Click's range types.

## Requirements

{body}

Existing behaviour must not change; all existing tests must keep passing. Only changes under `src/`
are evaluated.
"""

    def tests(self, v: Variant) -> str:
        p = v.params
        float_ok = "FloatRange" in p["types"]
        src = TEST_HEADER + f'''

def int_cli(**kw):
    @click.command()
    @click.option("--n", type=click.IntRange(**kw))
    def cli(n):
        click.echo(repr(n))

    return cli


def test_step_attribute():
    assert click.IntRange(0, 10, step=2).step == 2
    assert click.IntRange(0, 10).step is None


@pytest.mark.parametrize("step", [0, -5])
def test_non_positive_step(step):
    with pytest.raises(ValueError):
        click.IntRange(0, 10, step=step)


@pytest.mark.parametrize("value", ["0", "5", "100", "35"])
def test_multiples_accepted(value):
    result = run(int_cli(min=0, max=100, step=5), ["--n", value])
    assert result.exit_code == 0, result.output
    assert result.output.strip() == value


def test_origin_is_min():
    assert run(int_cli(min=3, max=30, step=4), ["--n", "7"]).output.strip() == "7"
    result = run(int_cli(min=3, max=30, step=4), ["--n", "8"])
    assert result.exit_code == 2
    assert "8 is not a multiple of 4 counting from 3." in result.output


def test_origin_zero_without_min():
    assert run(int_cli(max=50, step=10), ["--n", "-20"]).output.strip() == "-20"
    assert run(int_cli(max=50, step=10), ["--n", "-25"]).exit_code == 2


def test_out_of_range_error_takes_precedence():
    result = run(int_cli(min=0, max=100, step=5), ["--n", "103"])
    assert result.exit_code == 2
    assert "is not in the range" in result.output
    assert "multiple" not in result.output


def test_no_step_unchanged():
    assert click.IntRange(0, 100).step is None
    assert run(int_cli(min=0, max=100, step=None), ["--n", "7"]).output.strip() == "7"
'''
        if p["snap"]:
            src += '''

@pytest.mark.parametrize("value,expected", [("7", "5"), ("9", "5"), ("10", "10"), ("99", "95"), ("150", "100")])
def test_clamp_snaps_down(value, expected):
    result = run(int_cli(min=0, max=100, step=5, clamp=True), ["--n", value])
    assert result.exit_code == 0, result.output
    assert result.output.strip() == expected


def test_snap_uses_origin():
    assert run(int_cli(min=3, max=30, step=4, clamp=True), ["--n", "10"]).output.strip() == "7"


def test_without_clamp_still_errors():
    result = run(int_cli(min=0, max=100, step=5), ["--n", "7"])
    assert result.exit_code == 2
    assert "7 is not a multiple of 5 counting from 0." in result.output
'''
        else:
            src += '''

def test_clamp_does_not_snap():
    result = run(int_cli(min=0, max=100, step=5, clamp=True), ["--n", "7"])
    assert result.exit_code == 2
    assert "7 is not a multiple of 5 counting from 0." in result.output
    assert run(int_cli(min=0, max=100, step=5, clamp=True), ["--n", "150"]).output.strip() == "100"
'''
        if p["describe"]:
            src += '''

def test_description_mentions_step():
    assert click.IntRange(0, 100, step=5)._describe_range() == "0<=x<=100, step 5"
    assert repr(click.IntRange(0, 100, step=5)) == "<IntRange 0<=x<=100, step 5>"
    assert click.IntRange(0, 100)._describe_range() == "0<=x<=100"


def test_help_shows_step():
    @click.command()
    @click.option("--n", type=click.IntRange(0, 100, step=5))
    def cli(n):
        pass

    assert "0<=x<=100, step 5" in run(cli, ["--help"]).output
'''
        else:
            src += '''

def test_description_unchanged():
    assert click.IntRange(0, 100, step=5)._describe_range() == "0<=x<=100"
'''
        if float_ok:
            src += '''

def float_cli(**kw):
    @click.command()
    @click.option("--x", type=click.FloatRange(**kw))
    def cli(x):
        click.echo(repr(x))

    return cli


@pytest.mark.parametrize("value", ["0.5", "1.0", "0.3", "2.7"])
def test_float_steps(value):
    result = run(float_cli(min=0.0, max=3.0, step=0.1), ["--x", value])
    assert result.exit_code == 0, result.output


@pytest.mark.parametrize("value", ["0.25", "1.05"])
def test_float_off_step(value):
    result = run(float_cli(min=0.0, max=3.0, step=0.1), ["--x", value])
    assert result.exit_code == 2
    assert "is not a multiple of 0.1 counting from 0.0." in result.output


def test_float_step_attribute():
    assert click.FloatRange(0, 1, step=0.25).step == 0.25
'''
        else:
            src += '''

def test_float_range_has_no_step():
    assert click.IntRange(0, 1, step=1).step == 1
    with pytest.raises(TypeError):
        click.FloatRange(0, 1, step=0.25)
'''
        return src
