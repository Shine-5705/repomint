# Declarative relations between options

Many CLIs need rules like "`--json` and `--csv` are mutually exclusive" or "`--password` needs
`--user`". Today every command has to check this by hand in its callback. Add declarative support
to `click.Option`.

## Requirements

1. `click.Option` (and therefore `@click.option(...)`) accepts the new keyword argument(s) below.
   Both default to an empty tuple and are stored on the option as tuples under the same attribute
   name.
- `conflicts_with`: a list of parameter names (the Python names, e.g. `"csv"` for `--csv`).
  If this option and any listed parameter are both *explicitly provided*, the command fails with a
  usage error (exit code 2): `Option '<this>' cannot be used together with '<other>'.`
  The relation only needs to be declared on one side.
- `requires`: a list of parameter names. If this option is explicitly provided but a listed
  parameter is not, the command fails with a usage error: `Option '<this>' requires '<other>'.`
  A default value does **not** satisfy the requirement.
2. An option counts as *explicitly provided* only if its value was given on the command line, read from an environment variable, entered at an interactive prompt
   (see `click.core.ParameterSource`). Values coming from defaults (or any other source) never
   trigger or satisfy a relation.
3. In messages, `<this>` and `<other>` are the first declared option string of each parameter
   (e.g. `--json`), and the checks run after all parameters were parsed, before the command
   callback is invoked. During shell completion (`ctx.resilient_parsing`) no check is performed.
4. A name that does not match any parameter of the command raises `ValueError` when the relation is
   checked.

Existing behaviour must not change; all existing tests must keep passing. Only changes under `src/`
are evaluated.

## Environment

The `pallets/click` repository is checked out at `/app` (commit `cf19179e8e2f`, installed in editable mode with pytest). Hidden tests exercise the public API described above.
