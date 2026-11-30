# Add a `click.Duration` parameter type

Command-line tools often take time spans (`--timeout 90s`, `--every 1h30m`). Click has no built-in
type for this, so every application re-implements the parsing. Add a reusable parameter type.

## Requirements

1. Add a new parameter type class `Duration` in `src/click/types.py` and export it as
   `click.Duration`. It must be usable as `type=click.Duration()` on options and arguments and must
   convert values to `datetime.timedelta`. Values that already are a `timedelta` (for example
   defaults) must be returned unchanged. The type's `name` is `"duration"`.
2. Accepted units (matching is case-insensitive, surrounding whitespace is ignored):

| Unit | Meaning | Size |
|---|---|---|
| `ms` | milliseconds | 0.001 s |
| `s` | seconds | 1 s |
| `m` | minutes | 60 s |
| `h` | hours | 3600 s |

3. A component is a number immediately followed by a unit, without spaces, e.g. `45m`.
   - Numbers may be whole or decimal (`1.5h`).
   - Exactly one component is allowed; `1h30m` must be rejected with the message `'<value>' has more than one component.`
   - A bare number without unit is rejected with the message `'<value>' is missing a unit.`
4. Invalid input is reported as a normal Click usage error (exit code 2) through `self.fail`:
   - unknown unit: `'<unit>' is not a known duration unit.`
   - anything else that does not match the grammar: `'<value>' is not a valid duration.`


Examples of valid input: `2h`, `45m`, `1.5h`.

Existing behaviour of Click must not change; all existing tests must keep passing.

## Environment

The `pallets/click` repository is checked out at `/app` (commit `cf19179e8e2f`, installed in editable mode with pytest). Hidden tests exercise the public API described above.
