# Add a `click.ByteSize` parameter type

Tools that take sizes (`--max-upload 25MB`, `--cache 512M`) currently parse them by hand. Add a
parameter type for this.

## Requirements

1. Add a class `ByteSize` in `src/click/types.py`, exported as `click.ByteSize`, usable as
   `type=click.ByteSize()`. It converts to an `int` number of bytes. Its `name` is `"byte size"`.
2. Supported units (decimal units only, a unit is required, fractional results are rounded down):

| Unit (case-insensitive) | Bytes |
|---|---|
| `b` | 1 |
| `kb` | 1,000 |
| `mb` | 1,000,000 |
| `gb` | 1,000,000,000 |
| `tb` | 1,000,000,000,000 |

3. Input is a number immediately followed by an optional single space and a unit, e.g. `10MB` or `10 MB`. Unit matching is case-insensitive and surrounding whitespace is ignored.
4. A unit is required. A bare number is rejected with `'<value>' is missing a unit.`
5. Decimal numbers are allowed (`1.5kB`); a fractional number of bytes is rounded down (`0.0015kB` is 1 byte).
6. Values that already are `int` (e.g. defaults) are returned unchanged.
7. Errors are normal Click usage errors (exit code 2) raised via `self.fail`:
   - input that does not match the grammar: `'<value>' is not a valid byte size.`
   - unknown unit: `'<unit>' is not a known size unit.` (the unit as typed, lower-cased)
8. Binary units (`KiB`, `MiB`, `GiB`, `TiB`) are rejected with `'<unit>' is a binary unit; use decimal units such as MB.` (unit lower-cased)

Existing behaviour must not change; all existing tests must keep passing. Only changes under `src/`
are evaluated.

## Environment

The `pallets/click` repository is checked out at `/app` (commit `cf19179e8e2f`, installed in editable mode with pytest). Hidden tests exercise the public API described above.
