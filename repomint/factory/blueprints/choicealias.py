"""Blueprint: aliases for `click.Choice` values (`Choice([...], aliases={"dev": "development"})`)."""
from __future__ import annotations

import random

from .base import TEST_HEADER, Blueprint, Edit, Variant

PRESETS = [
    dict(slug="exact-aliases-hidden", follow_case=False, in_errors=False, complete=False),
    dict(slug="case-following-listed-not-completed", follow_case=True, in_errors=True, complete=False),
    dict(slug="case-following-completed-only", follow_case=True, in_errors=False, complete=True),
]
INIT = ("    def __init__(\n        self, choices: cabc.Iterable[_ValueT_co], case_sensitive: bool = True\n    ) -> None:\n"
        "        self.choices = tuple(choices)\n        self.case_sensitive = case_sensitive\n")
CONVERT = ("        normed_value = self.normalize_choice(choice=value, ctx=ctx)\n"
           "        normalized_mapping = self._normalized_mapping(ctx=ctx)\n")
INVALID = "        choices_str = \", \".join(map(repr, self._normalized_mapping(ctx=ctx).values()))\n"
COMPLETE = "        return [CompletionItem(c) for c in matched]\n"


class ChoiceAliasBlueprint(Blueprint):
    name = "choice-aliases"
    family = "rule change in an existing type: choices"
    extension_point = "click.types.Choice (init, convert, errors, completion)"

    def variants(self, rng: random.Random) -> list[Variant]:
        return [Variant(self.name, self.family, p["slug"], "Add aliases to `click.Choice`", dict(p),
                        axes={"aliases_follow_case_sensitive": p["follow_case"],
                              "aliases_in_error_message": p["in_errors"], "aliases_completed": p["complete"]},
                        difficulty="medium" if p["follow_case"] else "easy") for p in PRESETS]

    def anchors(self):
        return [("src/click/types.py", a) for a in (INIT, CONVERT, INVALID, COMPLETE)]

    def edits(self, v: Variant) -> list[Edit]:
        p = v.params
        norm = "self.normalize_choice(alias, ctx)" if p["follow_case"] else "alias"
        key = "normed_value" if p["follow_case"] else "value"
        e = [
            Edit("src/click/types.py", INIT, "replace",
                 "    def __init__(\n        self,\n        choices: cabc.Iterable[_ValueT_co],\n"
                 "        case_sensitive: bool = True,\n        aliases: cabc.Mapping[str, _ValueT_co] | None = None,\n"
                 "    ) -> None:\n        self.choices = tuple(choices)\n        self.case_sensitive = case_sensitive\n"
                 "        #: Alternative spellings mapped to one of :attr:`choices`.\n"
                 "        self.aliases: dict[str, _ValueT_co] = dict(aliases or {})\n"
                 "        names = {self.normalize_choice(c, None) for c in self.choices}\n"
                 "        for alias, target in self.aliases.items():\n"
                 "            if target not in self.choices:\n"
                 "                raise ValueError(f\"Alias {alias!r} points to unknown choice {target!r}.\")\n"
                 "            if self.normalize_choice(alias, None) in names:\n"
                 "                raise ValueError(f\"Alias {alias!r} clashes with a choice.\")\n"),
            Edit("src/click/types.py", CONVERT, "after", f'''        if isinstance(value, str):
            for alias, target in self.aliases.items():
                if {norm} == {key}:
                    return target
'''),
        ]
        if p["in_errors"]:
            e.append(Edit("src/click/types.py", INVALID, "after",
                          "        if self.aliases:\n"
                          "            choices_str += _(\" (aliases: {aliases})\").format(\n"
                          "                aliases=\", \".join(map(repr, self.aliases))\n            )\n"))
        if p["complete"]:
            e.append(Edit("src/click/types.py", COMPLETE, "replace", '''        items = [CompletionItem(c) for c in matched]
        for alias in self.aliases:
            text = alias if self.case_sensitive else alias.lower()
            if text.startswith(incomplete):
                items.append(CompletionItem(alias))
        return items
'''))
        return e

    def instruction(self, v: Variant) -> str:
        p = v.params
        reqs = [
            "`click.Choice` accepts a new keyword argument `aliases`: a mapping from an alternative spelling to one of the choices (default: no aliases). It is stored as a dict in `Choice.aliases`.",
            "At construction, an alias whose target is not one of `choices` raises `ValueError(\"Alias 'x' points to unknown choice 'c'.\")`, and an alias that normalizes (see `normalize_choice`) to the same text as a choice raises `ValueError(\"Alias 'x' clashes with a choice.\")` (names shown with `repr`). `case_sensitive` keeps its default of `True`.",
            "`convert` returns the alias target when the input is a string that matches an alias. A normal choice match is tried first, so choices always win.",
            ("Alias matching follows the same normalization as choices: `ctx.token_normalize_func` and `case_sensitive=False` apply to aliases too."
             if p["follow_case"] else "Alias matching is always exact (case-sensitive, no `token_normalize_func`), even when `case_sensitive=False`."),
            ("The invalid-choice error message lists the aliases after the choices: the text ` (aliases: 'x', 'y')` (aliases in insertion order, shown with `repr`) is appended to the list of choices, so the message reads `'z' is not one of 'a', 'b' (aliases: 'x', 'y').`"
             if p["in_errors"] else "Error messages, the metavar and `--help` output are unchanged: aliases are not shown."),
            ("Shell completion offers matching aliases after the matching choices (prefix match, case-insensitive when `case_sensitive=False`)."
             if p["complete"] else "Shell completion is unchanged: only real choices are offered."),
            "Without aliases, `Choice` behaves exactly as before.",
        ]
        body = "\n".join(f"{i}. {r}" for i, r in enumerate(reqs, 1))
        return f"""# Aliases for `click.Choice`

Users type `--env prod` or `--env dev` instead of `production` / `development`. Let `Choice`
accept aliases that map to a canonical choice.

## Requirements

{body}

Existing behaviour must not change; all existing tests must keep passing. Only changes under `src/`
are evaluated.
"""

    def tests(self, v: Variant) -> str:
        p = v.params
        fc = p["follow_case"]
        src = TEST_HEADER + f'''

ALIASES = {{"dev": "development", "prod": "production"}}


def make_cli(case_sensitive=True, **ctx):
    @click.command(context_settings=ctx)
    @click.option("--env", type=click.Choice(["development", "production"], case_sensitive=case_sensitive,
                                             aliases=ALIASES))
    def cli(env):
        click.echo(env)

    return cli


def test_aliases_attribute():
    c = click.Choice(["a", "b"], aliases={{"x": "a"}})
    assert c.aliases == {{"x": "a"}}
    assert click.Choice(["a"]).aliases == {{}}
    assert c.case_sensitive is True


@pytest.mark.parametrize("given,expected", [("dev", "development"), ("prod", "production"), ("production", "production")])
def test_alias_resolves(given, expected):
    result = run(make_cli(), ["--env", given])
    assert result.exit_code == 0, result.output
    assert result.output.strip() == expected


def test_unknown_target_rejected():
    with pytest.raises(ValueError, match="Alias 'x' points to unknown choice 'c'."):
        click.Choice(["a", "b"], aliases={{"x": "c"}})


def test_alias_clashing_with_choice_rejected():
    with pytest.raises(ValueError, match="Alias 'b' clashes with a choice."):
        click.Choice(["a", "b"], aliases={{"b": "a"}})
    with pytest.raises(ValueError, match="clashes"):
        click.Choice(["a", "b"], case_sensitive=False, aliases={{"B": "a"}})


def test_choice_wins_and_non_alias_fails():
    result = run(make_cli(), ["--env", "staging"])
    assert result.exit_code == 2


def test_alias_case_insensitive_choice():
    result = run(make_cli(case_sensitive=False), ["--env", "PROD"])
    assert result.exit_code == {0 if fc else 2}, result.output
'''
        if fc:
            src += '''

def test_alias_token_normalize():
    result = run(make_cli(token_normalize_func=lambda s: s.lower()), ["--env", "Dev"])
    assert result.exit_code == 0 and result.output.strip() == "development"


def test_case_sensitive_alias_is_exact():
    assert run(make_cli(), ["--env", "DEV"]).exit_code == 2
'''
        else:
            src += '''

def test_alias_ignores_token_normalize():
    result = run(make_cli(token_normalize_func=lambda s: s.lower()), ["--env", "Dev"])
    assert result.exit_code == 2
    assert run(make_cli(token_normalize_func=lambda s: s.lower()), ["--env", "dev"]).output.strip() == "development"
'''
        if p["in_errors"]:
            src += '''

def test_error_lists_aliases():
    result = run(make_cli(), ["--env", "staging"])
    assert "'staging' is not one of 'development', 'production' (aliases: 'dev', 'prod')." in result.output
'''
        else:
            src += '''

def test_error_and_help_unchanged():
    result = run(make_cli(), ["--env", "staging"])
    assert "'staging' is not one of 'development', 'production'." in result.output
    assert "dev'" not in result.output.replace("'development'", "")
    assert "prod" not in run(make_cli(), ["--help"]).output.replace("production", "")
'''
        src += f'''

def _complete(choice, incomplete):
    cli = click.Command("x")
    ctx = click.Context(cli)
    param = click.Option(["--env"], type=choice)
    return [c.value for c in choice.shell_complete(ctx, param, incomplete)]


def test_completion():
    choice = click.Choice(["development", "production"], aliases=ALIASES)
    assert _complete(choice, "d") == {["development", "dev"] if p["complete"] else ["development"]}
    assert _complete(choice, "pro") == {["production", "prod"] if p["complete"] else ["production"]}
    assert _complete(choice, "x") == []
'''
        return src
