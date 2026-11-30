# Unique-prefix abbreviations for subcommands

Tools like `git` and `docker` style CLIs let users type `tool sta` for `tool status` when the
prefix is unambiguous. Add this as an opt-in feature of `click.Group`.

## Requirements

1. `click.Group` accepts a new keyword argument `allow_abbreviations` (default `False`), stored as
   `Group.allow_abbreviations`. It is passed through by `@click.group(...)`.
2. When enabled and the typed subcommand name does not match a command exactly (after the usual
   `token_normalize_func` handling), a typed token of **at least 2 character(s)** that is a prefix
   of exactly one candidate command name selects that command. Tokens that look like options (start
   with `-`) are never treated as abbreviations.
3. Candidates are the names returned by `list_commands`; hidden commands are **not** candidates.
   Prefix matching is **case-insensitive** (`STAT` and `Stat` select `status`); the error message shows the token as typed.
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

## Environment

The `pallets/click` repository is checked out at `/app` (commit `cf19179e8e2f`, installed in editable mode with pytest). Hidden tests exercise the public API described above.
