"""Blueprint: command aliases for groups (`@group.command(aliases=[...])`)."""
from __future__ import annotations

import random

from .base import TEST_HEADER, Blueprint, Edit, Variant

PRESETS = [
    dict(slug="shown-in-help-canonical-name", show="inline", canonical=True, suggest=False),
    dict(slug="hidden-in-help-suggested", show="hidden", canonical=False, suggest=True),
    dict(slug="separate-column-canonical-suggested", show="suffix", canonical=True, suggest=True),
]


class CommandAliasesBlueprint(Blueprint):
    name = "command-aliases"
    family = "dispatch: subcommand resolution"
    extension_point = "click.core.Command.__init__ + Group.add_command/get_command/resolve_command/format_commands"

    def variants(self, rng: random.Random) -> list[Variant]:
        return [Variant(self.name, self.family, p["slug"], "Add command aliases to `click.Group`", dict(p),
                        axes={"help_display": p["show"], "invoked_name": "canonical" if p["canonical"] else "as typed",
                              "suggest_aliases_on_typo": p["suggest"]},
                        difficulty="hard" if p["show"] == "suffix" else "medium") for p in PRESETS]

    def edits(self, v: Variant) -> list[Edit]:
        p = v.params
        e = [
            Edit("src/click/core.py",
                 "        deprecated: bool | str = False,\n    ) -> None:\n        #: the name the command thinks it has.",
                 "replace",
                 "        deprecated: bool | str = False,\n        aliases: cabc.Sequence[str] | None = None,\n"
                 "    ) -> None:\n        #: the name the command thinks it has."),
            Edit("src/click/core.py", "        self.hidden = hidden\n        self.deprecated = deprecated\n", "after",
                 "        #: Alternative names under which a parent group resolves this command.\n"
                 "        self.aliases: tuple[str, ...] = tuple(aliases or ())\n"),
            Edit("src/click/core.py",
                 "        _check_nested_chain(self, name, cmd, register=True)\n        self.commands[name] = cmd\n",
                 "replace",
                 '''        _check_nested_chain(self, name, cmd, register=True)
        taken = set(self.commands) - {name}
        for other_name, other in self.commands.items():
            if other_name != name:
                taken.update(getattr(other, "aliases", ()))
        for alias in getattr(cmd, "aliases", ()):
            if alias in taken or alias == name:
                raise ValueError(
                    f"Alias {alias!r} of command {name!r} is already used by another command."
                )
        self.commands[name] = cmd
'''),
            Edit("src/click/core.py", "        return self.commands.get(cmd_name)\n", "replace",
                 '''        cmd = self.commands.get(cmd_name)
        if cmd is None:
            for candidate in self.commands.values():
                if cmd_name in getattr(candidate, "aliases", ()):
                    return candidate
        return cmd
'''),
        ]
        if p["canonical"]:
            e.append(Edit("src/click/core.py", "        return cmd_name if cmd else None, cmd, args[1:]\n", "replace",
                          '''        if cmd is not None and cmd_name not in self.commands:
            for registered_name, registered in self.commands.items():
                if registered is cmd:
                    cmd_name = registered_name
                    break
        return cmd_name if cmd else None, cmd, args[1:]
'''))
        if p["suggest"]:
            e.append(Edit("src/click/core.py",
                          "            raise NoSuchCommand(cmd_name, possibilities=self.commands, ctx=ctx)\n", "replace",
                          '''            possibilities = list(self.commands)
            for registered in self.commands.values():
                possibilities.extend(getattr(registered, "aliases", ()))
            raise NoSuchCommand(cmd_name, possibilities=possibilities, ctx=ctx)
'''))
        if p["show"] == "inline":
            e.append(Edit("src/click/core.py",
                          "            rows = []\n            for subcommand, cmd in commands:\n                help = cmd.get_short_help_str(limit)\n                rows.append((subcommand, help))\n",
                          "replace",
                          '''            rows = []
            for subcommand, cmd in commands:
                help = cmd.get_short_help_str(limit)
                if cmd.aliases:
                    subcommand = f"{subcommand} ({', '.join(cmd.aliases)})"
                rows.append((subcommand, help))
'''))
        elif p["show"] == "suffix":
            e.append(Edit("src/click/core.py",
                          "            rows = []\n            for subcommand, cmd in commands:\n                help = cmd.get_short_help_str(limit)\n                rows.append((subcommand, help))\n",
                          "replace",
                          '''            rows = []
            for subcommand, cmd in commands:
                help = cmd.get_short_help_str(limit)
                if cmd.aliases:
                    help = f"{help} [aliases: {', '.join(cmd.aliases)}]".lstrip()
                rows.append((subcommand, help))
'''))
        return e

    def instruction(self, v: Variant) -> str:
        p = v.params
        show = {
            "inline": "In the group's help, the `Commands` section shows aliases after the name in parentheses, comma-separated: `list (ls, l)`.",
            "hidden": "Aliases are **not** shown anywhere in the group's help output; the `Commands` section is unchanged.",
            "suffix": "In the group's help, the `Commands` section keeps the plain name and appends ` [aliases: ls, l]` to the command's short help text (if the command has no help text, the row text is just `[aliases: ls, l]`).",
        }[p["show"]]
        return f"""# Command aliases for groups

Users expect short forms such as `tool ls` for `tool list`. Add alias support to Click groups.

## Requirements

1. `click.Command` accepts a new keyword argument `aliases` (a sequence of strings, default
   none) and stores it as a tuple in `Command.aliases` (empty tuple when not given). Because
   `@group.command(...)` and `@click.command(...)` forward keyword arguments to the command class,
   `@cli.command(aliases=["ls"])` must work.
2. `Group.get_command(ctx, name)` returns a registered command if `name` is either its registered
   name or one of its aliases. Registered names take precedence over aliases.
3. When a command is invoked through an alias, `ctx.invoked_subcommand` (and the subcommand
   context's `info_name`) is {"the command's **registered name**, not the alias" if p["canonical"] else "the alias **as typed** by the user"}.
4. `Group.add_command` raises `ValueError` if one of the new command's aliases equals its own
   name, the name of another registered command, or an alias of another registered command.
5. {show}
6. {"When an unknown command is typed, the `Did you mean ...?` suggestions consider aliases as well as command names." if p["suggest"] else "The `No such command` error and its suggestions are unchanged (they consider command names only)."}

Existing behaviour must not change; all existing tests must keep passing. Only changes under `src/`
are evaluated.
"""

    def tests(self, v: Variant) -> str:
        p = v.params
        src = TEST_HEADER + '''

def make_cli():
    @click.group()
    @click.pass_context
    def cli(ctx):
        pass

    @cli.command(aliases=["ls", "l"], help="List all items.")
    @click.pass_context
    def list(ctx):
        click.echo(f"list invoked as {ctx.info_name} parent sees {ctx.parent.invoked_subcommand}")

    @cli.command(aliases=["rm"])
    @click.argument("name")
    def remove(name):
        click.echo(f"removed {name}")

    @cli.command()
    def status():
        click.echo("ok")

    return cli


def test_attribute_defaults():
    assert click.Command("x").aliases == ()
    assert click.Command("x", aliases=["a", "b"]).aliases == ("a", "b")


@pytest.mark.parametrize("token", ["list", "ls", "l"])
def test_alias_dispatch(token):
    result = run(make_cli(), [token])
    assert result.exit_code == 0, result.output
    assert result.output.startswith("list invoked")


def test_alias_with_arguments():
    assert run(make_cli(), ["rm", "foo"]).output.strip() == "removed foo"


def test_get_command_by_alias():
    cli = make_cli()
    with click.Context(cli) as ctx:
        assert cli.get_command(ctx, "rm") is cli.get_command(ctx, "remove")
        assert cli.get_command(ctx, "nope") is None


def test_name_beats_alias():
    @click.group()
    def cli():
        pass

    @cli.command(aliases=["st"])
    def stop():
        click.echo("stop")

    @cli.command(name="st2")
    def st2():
        click.echo("st2")

    assert run(cli, ["st"]).output.strip() == "stop"


@pytest.mark.parametrize("aliases,name", [(["status"], "x"), (["ls"], "y"), (["z"], "z")])
def test_conflicting_alias_rejected(aliases, name):
    cli = make_cli()
    with pytest.raises(ValueError):
        cli.add_command(click.Command(name, aliases=aliases))


def test_unaliased_commands_still_work():
    assert run(make_cli(), ["status"]).output.strip() == "ok"


def test_add_command_without_aliases_unchanged():
    cli = make_cli()
    cli.add_command(click.Command("extra"))
    with click.Context(cli) as ctx:
        assert cli.get_command(ctx, "extra") is not None
'''
        name_expect = "list" if p["canonical"] else "ls"
        src += f'''

def test_invoked_name():
    result = run(make_cli(), ["ls"])
    assert result.output.strip() == "list invoked as {name_expect} parent sees {name_expect}"
'''
        if p["show"] == "inline":
            src += '''

def test_help_shows_aliases_inline():
    out = run(make_cli(), ["--help"]).output
    assert "list (ls, l)" in out
    assert "remove (rm)" in out
    lines = [l.strip() for l in out.splitlines()]
    assert any(l.startswith("status") and "(" not in l for l in lines)
'''
        elif p["show"] == "hidden":
            src += '''

def test_help_hides_aliases():
    out = run(make_cli(), ["--help"]).output
    assert "ls" not in out
    assert "rm" not in out.replace("remove", "")
    assert "List all items." in out
'''
        else:
            src += '''

def test_help_appends_aliases():
    out = run(make_cli(), ["--help"]).output
    assert "List all items. [aliases: ls, l]" in out
    assert "[aliases: rm]" in out
    assert "list (" not in out
'''
        if p["suggest"]:
            src += '''

def test_suggestions_include_aliases():
    result = run(make_cli(), ["lss"])
    assert result.exit_code == 2
    assert "No such command 'lss'." in result.output
    assert "'ls'" in result.output
'''
        else:
            src += '''

def test_suggestions_ignore_aliases():
    result = run(make_cli(), ["rmm"])
    assert result.exit_code == 2
    assert "No such command 'rmm'." in result.output
    assert "'rm'" not in result.output
'''
        return src
