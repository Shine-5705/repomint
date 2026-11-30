# Help sections for subcommands

Large CLIs group their subcommands in the help page (for example *Development*, *Operations*).
Let commands declare a help section.

## Requirements

1. `click.Command` (and therefore `@group.command(...)` / `@click.command(...)`) accepts a new keyword
   argument `section` (default `None`), stored as `Command.section`.
2. `Group.format_commands` lists visible commands grouped by section. Each section is written with
   `formatter.section(<heading>)` (rendered as `<heading>:` followed by the indented command rows),
   and commands keep their `list_commands` order inside a section. Hidden commands are never
   listed, and a section that only contains hidden commands is not shown.
3. `click.Group` accepts a new keyword argument `section_order` (a sequence of headings, default empty), stored as a tuple in `Group.section_order` and passed through by `@click.group(...)`. Headings listed there come first, in that order (headings with no visible command are skipped); the remaining named sections follow in alphabetical order.
4. Commands without a section are listed under `Commands:`, placed **last** (before / after all named sections).
5. When no command has a section the help output is exactly as before.
6. The short-help text of every row is computed as before (same width limit for all rows).

Existing behaviour must not change; all existing tests must keep passing. Only changes under `src/`
are evaluated.

## Environment

The `pallets/click` repository is checked out at `/app` (commit `cf19179e8e2f`, installed in editable mode with pytest). Hidden tests exercise the public API described above.
