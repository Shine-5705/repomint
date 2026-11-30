"""Blueprint: unique-prefix abbreviation of subcommands (`click.Group(allow_abbreviations=...)`)."""
from __future__ import annotations

import random

from .base import TEST_HEADER, Blueprint, Edit, Variant

PRESETS = [
    dict(slug="any-prefix-hidden-excluded", min_len=1, include_hidden=False, ci=False),
    dict(slug="min3-prefix-hidden-included", min_len=3, include_hidden=True, ci=False),
    dict(slug="min2-caseless-hidden-excluded", min_len=2, include_hidden=False, ci=True),
]


class AbbreviationBlueprint(Blueprint):
    name = "command-abbreviations"
    family = "dispatch: subcommand resolution"
    extension_point = "click.core.Group.__init__ + Group.resolve_command"

    def variants(self, rng: random.Random) -> list[Variant]:
        return [Variant(self.name, self.family, p["slug"], "Allow unique-prefix abbreviations of subcommands", dict(p),
                        axes={"min_prefix": p["min_len"], "hidden_commands_abbreviable": p["include_hidden"],
                              "case_insensitive_prefix": p["ci"]},
                        difficulty="hard" if p["ci"] else "medium") for p in PRESETS]

    def edits(self, v: Variant) -> list[Edit]:
        p = v.params
        hidden = "" if p["include_hidden"] else " and not c.hidden"
        cond = "name.lower().startswith(cmd_name.lower())" if p["ci"] else "name.startswith(cmd_name)"
        return [
            Edit("src/click/core.py",
                 "        result_callback: t.Callable[..., t.Any] | None = None,\n        **kwargs: t.Any,\n    ) -> None:\n        super().__init__(name, **kwargs)\n",
                 "replace",
                 "        result_callback: t.Callable[..., t.Any] | None = None,\n        allow_abbreviations: bool = False,\n"
                 "        **kwargs: t.Any,\n    ) -> None:\n        super().__init__(name, **kwargs)\n"
                 "        #: Whether a unique prefix of a subcommand name selects that subcommand.\n"
                 "        self.allow_abbreviations = allow_abbreviations\n"),
            Edit("src/click/core.py",
                 "        if cmd is None and ctx.token_normalize_func is not None:\n            cmd_name = ctx.token_normalize_func(cmd_name)\n            cmd = self.get_command(ctx, cmd_name)\n",
                 "after",
                 f'''
        if (
            cmd is None
            and self.allow_abbreviations
            and len(cmd_name) >= {p["min_len"]}
            and not _split_opt(cmd_name)[0]
        ):
            matches = []
            for name in self.list_commands(ctx):
                if {cond}:
                    c = self.get_command(ctx, name)
                    if c is not None{hidden}:
                        matches.append(name)
            if len(matches) == 1:
                cmd_name = matches[0]
                cmd = self.get_command(ctx, cmd_name)
            elif len(matches) > 1 and not ctx.resilient_parsing:
                ctx.fail(
                    _("Ambiguous command {{name!r}}: could be {{matches}}.").format(
                        name=cmd_name, matches=", ".join(sorted(matches))
                    )
                )
'''),
        ]

    def instruction(self, v: Variant) -> str:
        p = v.params
        return f"""# Unique-prefix abbreviations for subcommands

Tools like `git` and `docker` style CLIs let users type `tool sta` for `tool status` when the
prefix is unambiguous. Add this as an opt-in feature of `click.Group`.

## Requirements

1. `click.Group` accepts a new keyword argument `allow_abbreviations` (default `False`), stored as
   `Group.allow_abbreviations`. It is passed through by `@click.group(...)`.
2. When enabled and the typed subcommand name does not match a command exactly (after the usual
   `token_normalize_func` handling), a typed token of **at least {p["min_len"]} character(s)** that is a prefix
   of exactly one candidate command name selects that command. Tokens that look like options (start
   with `-`) are never treated as abbreviations.
3. Candidates are the names returned by `list_commands`; {"hidden commands are **not** candidates" if not p["include_hidden"] else "hidden commands **are** candidates too"}.
   {"Prefix matching is **case-insensitive** (`STAT` and `Stat` select `status`); the error message shows the token as typed." if p["ci"] else "Prefix matching is **case-sensitive** (`STAT` does not select `status`)."}
4. An exact name match always wins over prefix matching (`stat` selects a command named `stat` even
   if `status` exists).
5. If the prefix matches more than one candidate, fail with a usage error (exit code 2):
   `Ambiguous command '<token>': could be <a>, <b>.` with candidate names sorted alphabetically and
   separated by `, `. During shell completion (`ctx.resilient_parsing`) no error is raised.
6. When a command is selected through an abbreviation, the subcommand is invoked under its full
   name (`ctx.invoked_subcommand` and the subcommand's `info_name` are the full name).
7. With `allow_abbreviations=False` (the default) behaviour is exactly as before, including the
   `No such command` error.

Existing behaviour must not change; all existing tests must keep passing. Only changes under `src/`
are evaluated.
"""

    def tests(self, v: Variant) -> str:
        p = v.params
        n = p["min_len"]
        src = TEST_HEADER + '''

def make_cli(enabled=True):
    @click.group(allow_abbreviations=enabled)
    @click.pass_context
    def cli(ctx):
        pass

    @cli.command()
    @click.pass_context
    def status(ctx):
        click.echo(f"status {ctx.info_name} {ctx.parent.invoked_subcommand}")

    @cli.command()
    def start():
        click.echo("start")

    @cli.command()
    def stop():
        click.echo("stop")

    @cli.command()
    def deploy():
        click.echo("deploy")

    @cli.command(hidden=True)
    def debugdump():
        click.echo("debugdump")

    return cli


def test_attribute():
    assert click.Group().allow_abbreviations is False
    assert click.Group(allow_abbreviations=True).allow_abbreviations is True


def test_unique_prefix_selects_command():
    assert run(make_cli(), ["stat"]).output.strip() == "status status status"


def test_full_names_still_work():
    assert run(make_cli(), ["start"]).output.strip() == "start"


def test_ambiguous_prefix():
    result = run(make_cli(), ["sta"])
    assert result.exit_code == 2
    assert "Ambiguous command 'sta': could be start, status." in result.output


def test_disabled_by_default():
    result = run(make_cli(enabled=False), ["stat"])
    assert result.exit_code == 2
    assert "No such command 'stat'." in result.output


def test_exact_match_beats_prefix():
    cli = make_cli()

    @cli.command(name="stat")
    def stat():
        click.echo("exact")

    assert run(cli, ["stat"]).output.strip() == "exact"


def test_options_not_abbreviated():
    result = run(make_cli(), ["--he"])
    assert result.exit_code == 2
    assert "Ambiguous" not in result.output


def test_no_error_during_completion():
    cli = make_cli()
    ctx = cli.make_context("cli", ["sta"], resilient_parsing=True)
    name, cmd, rest = cli.resolve_command(ctx, ["sta"])
    assert cmd is None
'''
        if n == 1:
            src += '''

def test_ambiguous_three_way():
    result = run(make_cli(), ["st"])
    assert result.exit_code == 2
    assert "could be start, status, stop." in result.output
'''
        src += f'''

def test_short_prefix_rule():
    result = run(make_cli(), ["dep"])
    assert result.exit_code == 0 and result.output.strip() == "deploy"
    result = run(make_cli(), ["d"])
    assert result.exit_code == {0 if n == 1 and not p["include_hidden"] else 2}, result.output
'''
        if n > 1:
            short = "deploy"[: n - 1]
            src += f'''

def test_prefix_below_minimum_is_unknown():
    result = run(make_cli(), ["{short}"])
    assert result.exit_code == 2
    assert "No such command '{short}'." in result.output
'''
        if p["ci"]:
            src += '''

def test_prefix_case_insensitive():
    assert run(make_cli(), ["STAT"]).output.strip() == "status status status"
    assert run(make_cli(), ["Dep"]).output.strip() == "deploy"


def test_ambiguous_case_insensitive_keeps_token():
    result = run(make_cli(), ["STA"])
    assert result.exit_code == 2
    assert "Ambiguous command 'STA': could be start, status." in result.output
'''
        else:
            src += '''

def test_prefix_case_sensitive():
    assert run(make_cli(), ["stat"]).output.strip() == "status status status"
    result = run(make_cli(), ["STAT"])
    assert result.exit_code == 2
    assert "No such command 'STAT'." in result.output
'''
        src += f'''

def test_hidden_command_prefix():
    result = run(make_cli(), ["debu"])
    assert result.exit_code == {0 if p["include_hidden"] else 2}, result.output
'''
        return src
