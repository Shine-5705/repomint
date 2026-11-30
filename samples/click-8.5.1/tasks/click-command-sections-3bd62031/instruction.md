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
3. Named sections appear in alphabetical order of their heading.
4. Commands without a section are listed under `Other Commands:`, placed **last** (before / after all named sections). When no visible command has a section, the single heading stays `Commands:` so existing help output is unchanged.
5. When no command has a section the help output is exactly as before.
6. The short-help text of every row is computed as before (same width limit for all rows).

Existing behaviour must not change; all existing tests must keep passing. Only changes under `src/`
are evaluated.

## Environment

The `pallets/click` repository is checked out at `/app` (commit `cf19179e8e2f`, installed in editable mode with pytest). Hidden tests exercise the public API described above.
