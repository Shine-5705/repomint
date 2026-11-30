# Demo video

`pitch/video/RepoMint_demo.mp4` (2:35, silent, captioned) is rendered by `python pitch/video/make_demo.py <out.mp4>`.
Every terminal screen shows real text from committed files: the factory log, one task package
(instruction, patch, hidden tests), the first-attempt rejection log, the diversity summary and the
Docker CI reward lines. Scenes: title (0:00) · idea (0:09) · factory run (0:23) · package layout
(0:49) · instruction (1:01) · patch (1:17) · tests (1:30) · rejections (1:43) · variation (1:56) ·
Docker CI (2:12) · limits (2:30).

The live-recording script below is kept for a narrated version.


1. **0:00 Repo + rules (20 s).** README top: click 8.5.1 at `cf19179e…`, feature tasks only, unmodified base.
2. **0:20 Run the factory (40 s).** `scripts/setup_click.sh work/click 8.5.1` (shows hash check), then
   `python -m repomint factory --repo work/click --base-ref 8.5.1 --out out --only command-abbreviations`.
   Point at the log lines: baseline 2,410 stable / 0 flaky; each task's F2P count and mutants killed.
3. **1:00 One package (50 s).** `instruction.md` (numbered rules) → `solution/solution.patch` →
   `tests/test_feature.py` (ambiguous prefix test) → `task.toml` (`base_commit`, `variant_axes`,
   separate no-network verifier).
4. **1:50 Variation (30 s).** `python scripts/factory_table.py samples/click-8.5.1/factory_report.json`:
   9 blueprints, 7 families, axes column; then `python scripts/diversity.py samples/click-8.5.1`.
5. **2:20 Validation (40 s).** GitHub Actions `harbor-validate` run: nop 0.0 / oracle 1.0 per task;
   the first-run rejection log (range-step) showing the gates reject weak tests.
