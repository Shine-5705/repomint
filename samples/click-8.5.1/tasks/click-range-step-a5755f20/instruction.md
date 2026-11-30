# Step constraint for range types

Options like `--port-offset` or `--percent` often accept only every *n*-th value
(`0, 5, 10, ...`). Add a `step` constraint to Click's range types.

## Requirements

1. `click.IntRange` accept a new keyword argument `step` (default `None`, meaning no step constraint), stored as `.step`. A `step` that is not greater than 0 raises `ValueError` at construction.
2. Only `IntRange` supports `step`: `FloatRange` keeps its current signature (passing `step` to it is a `TypeError`).
3. With a step, a value is valid only if `(value - origin)` is a whole multiple of `step`, where `origin` is `min` if given, otherwise `0`.
4. Invalid values fail with a usage error (exit code 2): `<value> is not a multiple of <step> counting from <origin>.` (values formatted with `str()` after conversion, e.g. `7 is not a multiple of 5 counting from 0.`). The range bounds are checked first, so out-of-range values keep the existing range error.
5. `clamp=True` keeps its existing meaning (only out-of-range values are clamped); an in-range value that is not on a step is still an error.
6. The range description used in help text, error messages and `repr()` gains a `, step <step>` suffix when a step is set, e.g. `0<=x<=100, step 5`; without a step it is unchanged.

Existing behaviour must not change; all existing tests must keep passing. Only changes under `src/`
are evaluated.

## Environment

The `pallets/click` repository is checked out at `/app` (commit `cf19179e8e2f`, installed in editable mode with pytest). Hidden tests exercise the public API described above.
