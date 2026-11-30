# Aliases for `click.Choice`

Users type `--env prod` or `--env dev` instead of `production` / `development`. Let `Choice`
accept aliases that map to a canonical choice.

## Requirements

1. `click.Choice` accepts a new keyword argument `aliases`: a mapping from an alternative spelling to one of the choices (default: no aliases). It is stored as a dict in `Choice.aliases`.
2. At construction, an alias whose target is not one of `choices` raises `ValueError("Alias 'x' points to unknown choice 'c'.")`, and an alias that normalizes (see `normalize_choice`) to the same text as a choice raises `ValueError("Alias 'x' clashes with a choice.")` (names shown with `repr`). `case_sensitive` keeps its default of `True`.
3. `convert` returns the alias target when the input is a string that matches an alias. A normal choice match is tried first, so choices always win.
4. Alias matching follows the same normalization as choices: `ctx.token_normalize_func` and `case_sensitive=False` apply to aliases too.
5. The invalid-choice error message lists the aliases after the choices: the text ` (aliases: 'x', 'y')` (aliases in insertion order, shown with `repr`) is appended to the list of choices, so the message reads `'z' is not one of 'a', 'b' (aliases: 'x', 'y').`
6. Shell completion offers matching aliases after the matching choices (prefix match, case-insensitive when `case_sensitive=False`).
7. Without aliases, `Choice` behaves exactly as before.

Existing behaviour must not change; all existing tests must keep passing. Only changes under `src/`
are evaluated.

## Environment

The `pallets/click` repository is checked out at `/app` (commit `cf19179e8e2f`, installed in editable mode with pytest). Hidden tests exercise the public API described above.
