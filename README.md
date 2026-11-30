# RepoMint — a feature-development task factory for `pallets/click`

RepoMint reads a local clone of **pallets/click at release 8.5.1**
(`cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`, all 2,410 non-stress tests passing) and generates
**feature-development tasks** for evaluating AI coding systems. Every task is a self-contained
**Harbor 0.25.x** package with requirements, a reference implementation, hidden feature tests,
the existing regression suite and a Dockerfile that rebuilds the untouched base commit.

Built for the Innodata AI Hackathon, Track 1 *Coding Task Factory*.

* No bug-fix tasks and no modified starting repository: every task asks for **new behaviour** on
  the real, unmodified release commit. None of the generated features exists in click 8.5.1 or on
  `main` (checked: `aliases`, `allow_abbreviations`, `conflicts_with`/`requires`, `Duration`,
  `ByteSize`, range `step`).
* Tasks are produced by a pipeline, not written by hand. One command regenerates all of them,
  byte for byte.

## The strategy: blueprint-driven feature synthesis

A **blueprint** is a parametric feature specification bound to an *extension point* of click
(a `ParamType` subclass, `Option.__init__`/`Command.parse_args`, `Group.resolve_command`, …).
Each blueprint has several **variants** that differ in *behaviour rules*, not wording. For each
variant the blueprint renders three things from the same parameters:

1. `instruction.md` — numbered, testable requirements (the only file the solver sees);
2. the **reference implementation** — anchored source edits, which the factory applies to the
   checkout and turns into `solution/solution.patch` with `git diff`;
3. **feature tests** — `CliRunner` tests whose expected values come from an independent oracle
   for that variant's rules (for example `expected_seconds()` for durations).

Anchors must occur exactly once at the base commit, so a blueprint declares itself
*not applicable* instead of producing a broken task if the repository moves.

```
click@8.5.1 ──► baseline ×3 (keep only tests that pass in all 3 runs → pass_to_pass)
            ──► for each blueprint (applicability check on anchors)
                  for each variant (seeded, rule axes)
                    nop:     feature tests on the untouched repo   → must all FAIL
                    oracle:  apply reference edits → patch          → feature tests must all PASS, twice, identically
                    regress: full existing suite with the reference → every pass_to_pass test must PASS
                    mutate:  AST mutants of the lines the reference ADDS → feature tests must kill ≥ 60 %
                    write Harbor package; restore & assert clean checkout
            ──► factory_report.json (every accepted task + every rejection with its reason)
```

A variant is rejected with an explicit reason (`oracle_fails_feature_tests`,
`nondeterministic_feature_tests`, `reference_breaks_regressions`,
`feature_tests_pass_without_feature`, `weak_tests_mutation_score_below_0.6`,
`blueprint_not_applicable_at_base_commit`, `generator_error`). The first full run rejected all
three `range-step` variants because two guard tests passed without the feature; the tests were
tightened and the variants now pass (log kept in `samples/click-8.5.1/logs/`).

## Variation: 6 blueprints, 4 behavioural families, 17 tasks

| family | blueprint | what changes between variants |
|---|---|---|
| new parameter type: quantity parsing | `duration-type` — `click.Duration` → `timedelta` | unit set (s/m/h/d/w, ms), compound `1h30m` vs single unit, bare-number meaning, fractions, max bound |
| new parameter type: quantity parsing | `bytesize-type` — `click.ByteSize` → `int` | SI vs IEC vs both, short `k/M/G` meaning, fraction rounding, max size |
| rule change in an existing type | `range-step` — `IntRange/FloatRange(step=)` | which types support it, whether `clamp=True` snaps down, whether help/repr shows the step |
| parser interaction: cross-option constraints | `option-relations` — `Option(conflicts_with=, requires=)` | which constraint(s), which value sources (command line, environment, prompt) count as "provided" |
| dispatch: subcommand resolution | `command-aliases` — `Command(aliases=)` | help rendering of aliases, canonical vs typed `info_name`, aliases in "did you mean" |
| dispatch: subcommand resolution | `command-abbreviations` — `Group(allow_abbreviations=)` | minimum prefix length, whether hidden commands are candidates |

Tasks touch `types.py`/`__init__.py` (new public API) or `core.py` (parser and dispatch
internals), and range from ~20 to ~70 added lines.

## Validation results (seed 7, generated on this repo's `samples/`)

**Summary.** 17 tasks accepted, 0 rejected in the final run (3 rejected in the first run, see
above). Baseline: 2,410 tests stable across 3 runs, 0 flaky. Per task: every feature test fails
on the untouched repository (nop) and passes with the reference (oracle, run twice with identical
results); all 2,410 regression tests pass with the reference; **399 of 438 sampled mutants of the
added code were killed (91.1 %)**. A second full run from a clean checkout produced byte-identical
patches and tests (same task ids). Full run: ~4 min on one CPU.

| task | blueprint / variant | behaviour axes | F2P | P2P | nop feature tests failing | mutants killed |
|---|---|---|---|---|---|---|
| `click-duration-type-e4159636` | duration-type / smhd-compound-bare-s | units=smhd, compound=True, bare_number_unit=s, fractions=False, upper_bound=False | 27 | 2410 | 27/27 | 29/30 |
| `click-duration-type-c8d6d45a` | duration-type / ms-h-single-unit-required-frac | units=ms-h, compound=False, bare_number_unit=rejected, fractions=True, upper_bound=False | 29 | 2410 | 29/29 | 27/30 |
| `click-duration-type-d069d941` | duration-type / smhdw-compound-bare-m-max | units=smhdw, compound=True, bare_number_unit=m, fractions=False, upper_bound=True | 28 | 2410 | 28/28 | 28/30 |
| `click-bytesize-type-b2749b0a` | bytesize-type / si-and-iec-whole | unit_system=si, bare_number=True, fractions=whole, upper_bound=False, binary_units_rejected=False | 25 | 2410 | 25/25 | 26/30 |
| `click-bytesize-type-fced2bcd` | bytesize-type / binary-short-max | unit_system=binary, bare_number=True, fractions=none, upper_bound=True, binary_units_rejected=False | 25 | 2410 | 25/25 | 25/30 |
| `click-bytesize-type-2b142042` | bytesize-type / si-only-floor | unit_system=si, bare_number=False, fractions=floor, upper_bound=False, binary_units_rejected=True | 25 | 2410 | 25/25 | 27/30 |
| `click-range-step-a5755f20` | range-step / int-reject-describe | types=IntRange, clamp_snaps_to_step=False, step_in_range_description=True | 15 | 2410 | 15/15 | 19/20 |
| `click-range-step-f184f0cc` | range-step / int-clamp-snaps-down | types=IntRange, clamp_snaps_to_step=True, step_in_range_description=False | 20 | 2410 | 20/20 | 19/20 |
| `click-range-step-0108da9c` | range-step / int-and-float-reject | types=IntRange+FloatRange, clamp_snaps_to_step=False, step_in_range_description=True | 21 | 2410 | 21/21 | 19/20 |
| `click-option-relations-992d0433` | option-relations / conflicts-cli-and-env | conflicts_with=True, requires=False, explicit_sources=commandline+environment | 9 | 2410 | 9/9 | 18/20 |
| `click-option-relations-aa9a64bf` | option-relations / requires-cli-only | conflicts_with=False, requires=True, explicit_sources=commandline | 8 | 2410 | 8/8 | 20/22 |
| `click-option-relations-7c4b239f` | option-relations / both-cli-env-prompt | conflicts_with=True, requires=True, explicit_sources=commandline+environment+prompt | 16 | 2410 | 16/16 | 24/26 |
| `click-command-aliases-fe278a81` | command-aliases / shown-in-help-canonical-name | help_display=inline, invoked_name=canonical, suggest_aliases_on_typo=False | 15 | 2410 | 15/15 | 26/30 |
| `click-command-aliases-b452a86a` | command-aliases / hidden-in-help-suggested | help_display=hidden, invoked_name=as typed, suggest_aliases_on_typo=True | 15 | 2410 | 15/15 | 20/22 |
| `click-command-aliases-dbf15a79` | command-aliases / separate-column-canonical-suggested | help_display=suffix, invoked_name=canonical, suggest_aliases_on_typo=True | 15 | 2410 | 15/15 | 26/30 |
| `click-command-abbreviations-5c66d0d2` | command-abbreviations / any-prefix-hidden-excluded | min_prefix=1, hidden_commands_abbreviable=False | 11 | 2410 | 11/11 | 24/25 |
| `click-command-abbreviations-d78b30e5` | command-abbreviations / min3-prefix-hidden-included | min_prefix=3, hidden_commands_abbreviable=True | 11 | 2410 | 11/11 | 22/23 |

`F2P` = feature tests (`fail_to_pass.json`), `P2P` = regression tests (`pass_to_pass.json`). Source: `samples/click-8.5.1/factory_report.json`.

**Docker validation.** `.github/workflows/harbor.yml` builds every task with Harbor 0.25 and runs
the two official checks (`harbor run -p samples/click-8.5.1/tasks -a nop` and `-a oracle`),
asserting reward 0.0 and 1.0 per task and uploading all trial logs as an artifact.
**Result: nop 17/17 tasks reward 0.0, oracle 17/17 tasks reward 1.0, 0 environment errors** — [run 46371292058](https://github.com/Shine-5705/repomint/actions/runs/46371292058) (copy of the reward lines: `samples/click-8.5.1/logs/harbor_docker_ci_rewards.txt`; full trial logs in the run's `harbor-jobs` artifact).

`scripts/simulate_harbor.py` runs each package's own `tests/test.sh` without Docker (container
paths mapped to a local checkout) for quick checks; it is not a substitute for the Harbor run.

## Task package layout (Harbor 0.25.x)

```
click-command-abbreviations-5c66d0d2/
  instruction.md            requirements; the only file the solver sees
  task.toml                 schema 1.4; [metadata] repo, repo_url, base_commit (40 chars), base_ref, licences,
                            blueprint, variant, behaviour axes, seed, F2P/P2P counts; separate no-network verifier
  environment/Dockerfile    python:3.12-slim (digest-pinned) → git clone click → checkout base_commit → pip install -e . pytest==9.2.0
  solution/solve.sh         oracle: git apply /solution/solution.patch
  solution/solution.patch
  tests/test.sh             verifier → /logs/verifier/reward.txt
  tests/test_feature.py     hidden feature tests (fail_to_pass)
  tests/fail_to_pass.json   feature test node ids
  tests/pass_to_pass.json   2,410 existing click tests that must keep passing
  tests/results_plugin.py   records pytest outcomes per node id as JSON
  tests/grade.py            reward: 0.0 if any pass_to_pass test fails, else share of passing fail_to_pass
```

The verifier runs in a **separate** container built from the same Dockerfile; only the solver's
`/app/src` is carried over, so a solver cannot pass by editing click's tests or the hidden ones.
The agent runs as an unprivileged `agent` user, grading has no network, and no task needs
credentials. `harbor lint --select ALL` reports no findings on all 17 packages.

## Run it

```bash
pip install -e .                                   # RepoMint: Python ≥ 3.10, PyYAML
scripts/setup_click.sh work/click 8.5.1            # clone click, verify the commit, venv + pytest 9.2.0
python -m repomint factory --repo work/click --base-ref 8.5.1 --out out   # ~4 min on 1 CPU
python scripts/factory_table.py out/factory_report.json

pip install "harbor==0.25.*"                       # needs Docker
harbor run -p out/tasks -a nop    -k 1 -o jobs/nop    --no-delete -y
harbor run -p out/tasks -a oracle -k 1 -o jobs/oracle --no-delete -y
python scripts/check_harbor_rewards.py jobs/nop 0.0 && python scripts/check_harbor_rewards.py jobs/oracle 1.0
```

Or entirely in Docker: `docker build -t repomint . && docker run --rm -v "$PWD/out:/out" repomint`.
Options: `--only <blueprint,...>`, `--seed`, `--mutants <n>` (mutants per task, default 30).

Adding a feature family means writing one `Blueprint` subclass in
`repomint/factory/blueprints/` (anchors, variants, edits, instruction, tests) and adding it to `ALL`.

## Honest limitations

* Blueprints are written by an engineer; the factory then generates, validates and packages
  variants automatically. It does not invent new feature families on its own. LLM-proposed
  blueprints (checked by the same gates) are the next step.
* Variants come from a fixed set of seeded presets per blueprint (17 today); more presets are cheap,
  but each must still pass the gates.
* Mutation testing samples up to 30 AST mutants per task on added lines; survivors are listed per
  task in `factory_report.json` (mostly error-message string mutants and equivalent off-by-one
  mutants).
* Difficulty labels are heuristics, not calibrated against real solver pass rates.
* `pass_to_pass` is measured in the generation environment. On a host with `less` installed, 24 more
  pager tests pass (2,434 vs 2,410), so use the Docker image (same base as the task image) for
  canonical output; CI checks both.
* 49 click tests do not pass in the generation environment (24 pager tests need `less`, Windows-only
  tests, `test_group_chaining`); they are excluded from `pass_to_pass` and listed in the report.

## Tools, models and reuse (declared)

* No LLM or coding model is called by the pipeline; generation is deterministic Python.
  The pipeline code was written with the help of an AI coding assistant (Grok Bot).
* Reused: pallets/click 8.5.1 (BSD-3-Clause, unmodified; tasks and patches are derived from it and
  carry the same licence), Harbor 0.25 task format and CLI, pytest 9.2.0, Python `ast`, git.
* RepoMint itself is MIT licensed.

## Repository map

```
repomint/factory/          the Track 1 factory (pipeline.py, harbor.py, mutate.py, blueprints/)
samples/click-8.5.1/       17 generated packages + factory_report.json + logs
scripts/                   setup_click.sh, simulate_harbor.py, check_harbor_rewards.py, factory_table.py
.github/workflows/         unit tests + factory determinism smoke test; Harbor nop/oracle in Docker
legacy/                    the earlier SWE-style prototype (bug injection; out of scope for Track 1)
```
