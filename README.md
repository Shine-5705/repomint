# RepoMint — a feature-development task factory for `pallets/click`

RepoMint reads a local clone of **pallets/click at release 8.5.1**
(`cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`, all 2,410 non-stress tests passing) and generates
**feature-development tasks** for evaluating AI coding systems. Every task is a self-contained
**Harbor 0.25.x** package with requirements, a reference implementation, hidden feature tests,
the existing regression suite and a Dockerfile that rebuilds the untouched base commit.

Built for the Innodata AI Hackathon, Track 1 *Coding Task Factory* (team TheAdaply). Results page:
<https://shine-5705.github.io/repomint/> · technical report: [`docs/TECHNICAL_REPORT.md`](docs/TECHNICAL_REPORT.md) ·
deck: [`pitch/RepoMint_Innodata_Track1_DRAFT.pdf`](pitch/RepoMint_Innodata_Track1_DRAFT.pdf) · 2:35 demo video:
[`pitch/video/RepoMint_demo.mp4`](pitch/video/RepoMint_demo.mp4).

* No bug-fix tasks and no modified starting repository: every task asks for **new behaviour** on
  the real, unmodified release commit. None of the generated features exists in click 8.5.1 or on
  `main` (checked: `aliases`, `allow_abbreviations`, `conflicts_with`/`requires`, `Duration`,
  `ByteSize`, `KeyValue`, range `step`, `Choice(aliases=)`, `Command(section=)`).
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

## Variation: 9 blueprints, 7 behavioural families, 27 tasks

| family | blueprint | what changes between variants |
|---|---|---|
| new parameter type: quantity parsing | `duration-type` — `click.Duration` → `timedelta` | unit set (s/m/h/d/w, ms), compound `1h30m` vs single unit, bare-number meaning, fractions, max bound |
| new parameter type: quantity parsing | `bytesize-type` — `click.ByteSize` → `int` | SI vs IEC vs both, short `k/M/G` meaning, fraction rounding, max size |
| new parameter type: structured pairs | `keyvalue-type` — `click.KeyValue` → `(key, value)` | separator, value type (str/int/float), empty values, key case folding, key validation, whitespace stripping |
| rule change in an existing type: numeric ranges | `range-step` — `IntRange/FloatRange(step=)` | which types support it, whether `clamp=True` snaps down, whether help/repr shows the step |
| rule change in an existing type: choices | `choice-aliases` — `Choice(aliases=)` | case handling of aliases, aliases listed in errors/help or hidden, aliases offered in shell completion |
| parser interaction: cross-option constraints | `option-relations` — `Option(conflicts_with=, requires=)` | which constraint(s), which value sources (command line, environment, prompt) count as "provided" |
| dispatch: subcommand resolution | `command-aliases` — `Command(aliases=)` | help rendering of aliases, canonical vs typed `info_name`, aliases in "did you mean" |
| dispatch: subcommand resolution | `command-abbreviations` — `Group(allow_abbreviations=)` | minimum prefix length, whether hidden commands are candidates, case-insensitive prefixes |
| help rendering: command sections | `command-sections` — `Command(section=)` | section order (first appearance / alphabetical / explicit `Group(section_order=)`), where unsectioned commands go and what the heading is called |

**Measured diversity** (`scripts/diversity.py` → [`docs/DIVERSITY.md`](docs/DIVERSITY.md)): 27
distinct behaviour-axis settings (every pair of variants of one blueprint differs in at least 2 rule axes, unit-tested); 79 edit sites across `types.py`, `core.py`, `__init__.py`;
reference code overlap (added-line Jaccard) 0.69 within a blueprint and 0.03 across blueprints;
on average 31 % of instruction lines differ between two variants of the same blueprint (minimum
14.8 %). Difficulty tiers are measured, not just labelled: terciles of a complexity score (added
lines, edit sites, files, numbered requirements, feature-test count) give 9 easy / 9 medium /
9 hard tasks.

Tasks touch `types.py`/`__init__.py` (new public API) or `core.py` (parser and dispatch
internals), and range from ~20 to ~70 added lines.

## Validation results (seed 7, generated on this repo's `samples/`)

**Summary.** 27 tasks accepted, 0 rejected in the final run. Earlier runs rejected variants and
the rejections led to better tests (range-step: guard tests passed without the feature;
command-sections: one test passed without the feature; choice-aliases: accepted at 9/13 mutants, then
strengthened to 12/13 by asserting error messages). Baseline: 2,410 tests stable across 3 runs, 0 flaky.
Per task: every feature test fails on the untouched repository (nop) and passes with the reference
(oracle, run twice with identical results); all 2,410 regression tests pass with the reference;
**545 of 593 sampled mutants of the added code were killed (91.9 %, lowest task 83 %)**. Two full
runs from a clean checkout produced byte-identical packages. Full run: ~6 min on one CPU
(330 s on this box).

**Partial credit.** Graded rewards are real: across the 593 mutants of the reference, 528 leave
a feature-test share strictly between 0 and 1 (mean 0.65), so a partly-correct solution gets a
partial reward instead of 0.

| task | blueprint / variant | behaviour axes | F2P | P2P | nop feature tests failing | mutants killed |
|---|---|---|---|---|---|---|
| `click-duration-type-e4159636` | duration-type / smhd-compound-bare-s | units=smhd, compound=True, bare_number_unit=s, fractions=False, upper_bound=False | 27 | 2410 | 27/27 | 29/30 |
| `click-duration-type-c8d6d45a` | duration-type / ms-h-single-unit-required-frac | units=ms-h, compound=False, bare_number_unit=rejected, fractions=True, upper_bound=False | 29 | 2410 | 29/29 | 27/30 |
| `click-duration-type-d069d941` | duration-type / smhdw-compound-bare-m-max | units=smhdw, compound=True, bare_number_unit=m, fractions=False, upper_bound=True | 28 | 2410 | 28/28 | 28/30 |
| `click-bytesize-type-b2749b0a` | bytesize-type / si-and-iec-whole | unit_system=si, bare_number=True, fractions=whole, upper_bound=False, binary_units_rejected=False | 25 | 2410 | 25/25 | 26/30 |
| `click-bytesize-type-fced2bcd` | bytesize-type / binary-short-max | unit_system=binary, bare_number=True, fractions=none, upper_bound=True, binary_units_rejected=False | 25 | 2410 | 25/25 | 25/30 |
| `click-bytesize-type-2b142042` | bytesize-type / si-only-floor | unit_system=si, bare_number=False, fractions=floor, upper_bound=False, binary_units_rejected=True | 25 | 2410 | 25/25 | 27/30 |
| `click-keyvalue-type-7e4ab270` | keyvalue-type / eq-str-empty-ok | separator==, value_type=str, key_rule=nonempty, case_folded_keys=False, strip_whitespace=False, empty_value_allowed=True | 16 | 2410 | 16/16 | 13/14 |
| `click-keyvalue-type-7bbde7b1` | keyvalue-type / colon-int-folded-keys | separator=:, value_type=int, key_rule=nonempty, case_folded_keys=True, strip_whitespace=False, empty_value_allowed=False | 17 | 2410 | 17/17 | 17/18 |
| `click-keyvalue-type-9c61059e` | keyvalue-type / eq-float-identifier-strip | separator==, value_type=float, key_rule=identifier, case_folded_keys=False, strip_whitespace=True, empty_value_allowed=False | 16 | 2410 | 16/16 | 20/21 |
| `click-range-step-a5755f20` | range-step / int-reject-describe | types=IntRange, clamp_snaps_to_step=False, step_in_range_description=True | 15 | 2410 | 15/15 | 19/20 |
| `click-range-step-f184f0cc` | range-step / int-clamp-snaps-down | types=IntRange, clamp_snaps_to_step=True, step_in_range_description=False | 20 | 2410 | 20/20 | 19/20 |
| `click-range-step-5fdb2add` | range-step / int-and-float-reject-silent | types=IntRange+FloatRange, clamp_snaps_to_step=False, step_in_range_description=False | 20 | 2410 | 20/20 | 15/16 |
| `click-choice-aliases-afef94d5` | choice-aliases / exact-aliases-hidden | aliases_follow_case_sensitive=False, aliases_in_error_message=False, aliases_completed=False | 11 | 2410 | 11/11 | 12/13 |
| `click-choice-aliases-7375445c` | choice-aliases / case-following-listed-not-completed | aliases_follow_case_sensitive=True, aliases_in_error_message=True, aliases_completed=False | 12 | 2410 | 12/12 | 14/15 |
| `click-choice-aliases-15745212` | choice-aliases / case-following-completed-only | aliases_follow_case_sensitive=True, aliases_in_error_message=False, aliases_completed=True | 12 | 2410 | 12/12 | 15/16 |
| `click-option-relations-992d0433` | option-relations / conflicts-cli-and-env | conflicts_with=True, requires=False, explicit_sources=commandline+environment | 9 | 2410 | 9/9 | 18/20 |
| `click-option-relations-aa9a64bf` | option-relations / requires-cli-only | conflicts_with=False, requires=True, explicit_sources=commandline | 8 | 2410 | 8/8 | 20/22 |
| `click-option-relations-7c4b239f` | option-relations / both-cli-env-prompt | conflicts_with=True, requires=True, explicit_sources=commandline+environment+prompt | 16 | 2410 | 16/16 | 24/26 |
| `click-command-aliases-fe278a81` | command-aliases / shown-in-help-canonical-name | help_display=inline, invoked_name=canonical, suggest_aliases_on_typo=False | 15 | 2410 | 15/15 | 26/30 |
| `click-command-aliases-b452a86a` | command-aliases / hidden-in-help-suggested | help_display=hidden, invoked_name=as typed, suggest_aliases_on_typo=True | 15 | 2410 | 15/15 | 20/22 |
| `click-command-aliases-dbf15a79` | command-aliases / separate-column-canonical-suggested | help_display=suffix, invoked_name=canonical, suggest_aliases_on_typo=True | 15 | 2410 | 15/15 | 26/30 |
| `click-command-abbreviations-7bb6bbc2` | command-abbreviations / any-prefix-hidden-excluded | min_prefix=1, hidden_commands_abbreviable=False, case_insensitive_prefix=False | 12 | 2410 | 12/12 | 24/25 |
| `click-command-abbreviations-fa936a92` | command-abbreviations / min3-prefix-hidden-included | min_prefix=3, hidden_commands_abbreviable=True, case_insensitive_prefix=False | 12 | 2410 | 12/12 | 22/23 |
| `click-command-abbreviations-239345b5` | command-abbreviations / min2-caseless-hidden-excluded | min_prefix=2, hidden_commands_abbreviable=False, case_insensitive_prefix=True | 13 | 2410 | 13/13 | 22/25 |
| `click-command-sections-1c239fce` | command-sections / appearance-default-first | section_order=appearance, unsectioned_title=Commands, unsectioned_position=first | 8 | 2410 | 8/8 | 11/11 |
| `click-command-sections-3bd62031` | command-sections / alphabetical-other-last | section_order=alphabetical, unsectioned_title=Other Commands, unsectioned_position=last | 8 | 2410 | 8/8 | 12/12 |
| `click-command-sections-51fee004` | command-sections / explicit-order-default-last | section_order=explicit, unsectioned_title=Commands, unsectioned_position=last | 10 | 2410 | 10/10 | 14/14 |

`F2P` = feature tests (`fail_to_pass.json`), `P2P` = regression tests (`pass_to_pass.json`). Source: `samples/click-8.5.1/factory_report.json`.

**Docker validation.** `.github/workflows/harbor.yml` builds every task with Harbor 0.25 and runs
the two official checks (`harbor run -p samples/click-8.5.1/tasks -a nop` and `-a oracle`),
asserting reward 0.0 and 1.0 per task and uploading all trial logs as an artifact.
**Result: nop 27/27 tasks reward 0.0, oracle 27/27 tasks reward 1.0, 0 environment errors, `harbor lint --select ALL` clean** — [run 46388887941](https://github.com/Shine-5705/repomint/actions/runs/46388887941) (nop ~6 min, oracle ~6 min on a standard runner; reward lines copied to `samples/click-8.5.1/logs/harbor_docker_ci_rewards.txt`, full trial logs in the run's `harbor-jobs` artifact).

`scripts/simulate_harbor.py` runs each package's own `tests/test.sh` without Docker (container
paths mapped to a local checkout) for quick checks; it is not a substitute for the Harbor run.

## Task package layout (Harbor 0.25.x)

```
click-command-abbreviations-7bb6bbc2/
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
credentials. `harbor lint --select ALL` reports no findings on all 27 packages.

## Run it

```bash
pip install -e .                                   # RepoMint: Python ≥ 3.10, PyYAML
scripts/setup_click.sh work/click 8.5.1            # clone click, verify the commit, venv + pytest 9.2.0
python -m repomint factory --repo work/click --base-ref 8.5.1 --out out   # ~6 min on 1 CPU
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
* Variants come from a fixed set of seeded presets per blueprint (3 per blueprint, 27 today); more
  presets are cheap, but each must still pass the gates. Variants of one blueprint share most of
  their instruction vocabulary (token Jaccard 0.88) and differ in the rules themselves.
* One target repository. A second (zod) was assessed and not added: at its current release the repo
  pins the `nub` package manager, which the standard toolchain refuses, and an unvalidated second
  repo would break the "every task is proven" rule.
* No real agent baseline: no free model access was available, so no solver pass rates are
  reported. Difficulty tiers come from measured task complexity, not from solver results.
* Mutation testing samples up to 30 AST mutants per task on added lines; survivors are listed per
  task in `factory_report.json` (mostly error-message string mutants and equivalent off-by-one
  mutants).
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
samples/click-8.5.1/       27 generated packages + factory_report.json + logs
scripts/                   setup_click.sh, simulate_harbor.py, check_harbor_rewards.py, factory_table.py, diversity.py
.github/workflows/         unit tests + factory determinism smoke test; Harbor nop/oracle in Docker
pitch/                     deck (+ builder), submission texts, demo video (+ renderer)
legacy/                    the earlier SWE-style prototype (bug injection; out of scope for Track 1)
```
