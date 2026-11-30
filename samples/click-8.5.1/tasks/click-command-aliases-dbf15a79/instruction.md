# Command aliases for groups

Users expect short forms such as `tool ls` for `tool list`. Add alias support to Click groups.

## Requirements

1. `click.Command` accepts a new keyword argument `aliases` (a sequence of strings, default
   none) and stores it as a tuple in `Command.aliases` (empty tuple when not given). Because
   `@group.command(...)` and `@click.command(...)` forward keyword arguments to the command class,
   `@cli.command(aliases=["ls"])` must work.
2. `Group.get_command(ctx, name)` returns a registered command if `name` is either its registered
   name or one of its aliases. Registered names take precedence over aliases.
3. When a command is invoked through an alias, `ctx.invoked_subcommand` (and the subcommand
   context's `info_name`) is the command's **registered name**, not the alias.
4. `Group.add_command` raises `ValueError` if one of the new command's aliases equals its own
   name, the name of another registered command, or an alias of another registered command.
5. In the group's help, the `Commands` section keeps the plain name and appends ` [aliases: ls, l]` to the command's short help text (if the command has no help text, the row text is just `[aliases: ls, l]`).
6. When an unknown command is typed, the `Did you mean ...?` suggestions consider aliases as well as command names.

Existing behaviour must not change; all existing tests must keep passing. Only changes under `src/`
are evaluated.

## Environment

The `pallets/click` repository is checked out at `/app` (commit `cf19179e8e2f`, installed in editable mode with pytest). Hidden tests exercise the public API described above.
