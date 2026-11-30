# `click.KeyValue` parameter type

CLIs often take repeated settings like `--set name=value`. Add a reusable parameter type for them.

## Requirements

1. Add `click.KeyValue`, a `ParamType` exported from the top-level `click` package, with `name = "key-value"`.
2. `convert` splits the input at the **first** `=` into a key and a value and returns the tuple `(key, value)`. Values that are already tuples are returned unchanged.
3. Input without `=` fails with `'<input>' is not a KEY=VALUE pair.` (input shown with `repr`).
4. Surrounding whitespace is stripped from the key and from the value before any other check.
5. An empty key fails with `'<input>' has an empty key.`
6. Keys must be identifiers (`[A-Za-z_][A-Za-z0-9_]*`); other keys fail with `'<key>' is not a valid key.`
7. Keys keep their case.
8. An empty value fails with `Key '<key>' has no value.`
9. The value is converted with `click.FLOAT`. If that conversion fails, fail with `Invalid value for key '<key>': <message of the inner error>`.
10. `get_metavar` returns `KEY=FLOAT`, so `--help` shows e.g. `--set KEY=FLOAT`.
11. All failures are usage errors raised through `self.fail` (exit code 2 on the command line).

Existing behaviour must not change; all existing tests must keep passing. Only changes under `src/`
are evaluated.

## Environment

The `pallets/click` repository is checked out at `/app` (commit `cf19179e8e2f`, installed in editable mode with pytest). Hidden tests exercise the public API described above.
