# Walkthrough demo script (~3 min, optional video)

1. **0:00 Repo + rules (20 s).** README top: click 8.5.1 at `cf19179e…`, feature tasks only, unmodified base.
2. **0:20 Run the factory (40 s).** `scripts/setup_click.sh work/click 8.5.1` (shows hash check), then
   `python -m repomint factory --repo work/click --base-ref 8.5.1 --out out --only command-abbreviations`.
   Point at the log lines: baseline 2,410 stable / 0 flaky; each task's F2P count and mutants killed.
3. **1:00 One package (50 s).** `instruction.md` (numbered rules) → `solution/solution.patch` →
   `tests/test_feature.py` (ambiguous prefix test) → `task.toml` (`base_commit`, `variant_axes`,
   separate no-network verifier).
4. **1:50 Variation (30 s).** `python scripts/factory_table.py samples/click-8.5.1/factory_report.json`:
   6 blueprints, 4 families, axes column.
5. **2:20 Validation (40 s).** GitHub Actions `harbor-validate` run: nop 0.0 / oracle 1.0 per task;
   the first-run rejection log (range-step) showing the gates reject weak tests.
