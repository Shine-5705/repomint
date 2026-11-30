# RepoMint — Technical report (Innodata AI Hackathon, Track 1: Coding Task Factory)

Author: Shine Gupta · Repository: https://github.com/Shine-5705/repomint · Licence: MIT

## 1. What was built

`repomint factory` is a pipeline that reads a local clone of **pallets/click** checked out at
**8.5.1** (`cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`, tag dated 5 Nov 2026) and writes
feature-development task packages in the **Harbor 0.25.x** format. It produced **27 tasks from 9
blueprints in 7 behavioural families**; all passed the validation gates (section 5).

Scope rules followed:

* Every task asks for **new behaviour or a behaviour change**. No bug-fix tasks.
* Every task starts from the **real, unmodified release commit**: the Dockerfile clones click and
  checks out `base_commit`; nothing is removed or broken first.
* The generated features do **not exist upstream**. Checked in 8.5.1 and `origin/main`:
  `Duration`, `ByteSize`, `KeyValue`, range `step`, `Choice(aliases=)`, `conflicts_with`/`requires`,
  command `aliases`, `allow_abbreviations`, `Command(section=)`.
* Each task uses click's own language, dependencies and test runner (Python, `pip install -e .`, pytest).

## 2. Design decisions

**Blueprints rather than mutations of existing code.** Removing code or injecting bugs turns
every task into a bug fix on a modified repository, which Track 1 rules out. A blueprint instead
describes a *feature that click could plausibly ship*: a typed requirement, an extension point, a
reference implementation and an oracle for the expected behaviour. The factory's job is to make
variants, prove each one, and package it.

**One parameter set drives all three artefacts.** A variant's parameters (for example
`units=smhdw, compound=True, bare_number_unit=m, max=7d`) are rendered into the instruction text,
the reference edits *and* the expected values in the tests. Expected values come from a small
independent oracle per blueprint (for example `expected_seconds()`), not from running the
reference, so a wrong reference fails its own tests.

**Anchored edits.** Reference edits are inserted relative to exact text anchors in click's source.
Before generating, each blueprint checks that every anchor occurs exactly once. If click changes,
the blueprint reports `blueprint_not_applicable_at_base_commit` instead of producing a broken task.
The patch is produced with `git diff`, so `solution.patch` applies to the base commit by construction.

**Grading follows the brief exactly.** `tests/grade.py`: reward = 0.0 if any `pass_to_pass` test
does not pass; otherwise the fraction of `fail_to_pass` tests that pass. Outcomes are recorded per
exact pytest node id by a small plugin (`tests/results_plugin.py`). The first version parsed JUnit
XML and mis-mapped node ids that contain `::` inside parameters
(`test_ansi_re_matches_whole_sequence[\x1b[1;38:2::255:0:0m]`); the local Harbor simulation caught
this (oracle reward 0.0) and the grader was switched to node-id JSON.

**Tamper resistance.** The verifier runs in a *separate* container built from the same Dockerfile;
only `/app/src` is copied over from the agent's container (`artifacts = [{ source = "/app/src" }]`),
so editing click's tests, `conftest.py` or the hidden tests cannot change the grade. The agent runs as
a non-root `agent` user, the verifier has `network_mode = "no-network"`, and the base image is pinned
by digest. `harbor lint --select ALL` reports no findings.

## 3. Assumptions

* Generation needs Python 3.10+ and git; Docker is only needed for the Harbor checks.
* `pytest -m "not stress"` is click's own default (`addopts` in `pyproject.toml`). Without it, about
  31,000 stress tests run; the factory and the verifier keep the default marker.
* 49 tests do not pass in the generation environment (24 pager tests need `less`, which
  `python:3.12-slim` also lacks; Windows-only tests; `test_group_chaining`). They are excluded from
  `pass_to_pass` and listed in `factory_report.json → baseline.not_passing_here`.
* Each blueprint variant carries an authored difficulty label; in addition, `scripts/diversity.py`
  assigns a **measured tier** (terciles of a complexity score: added lines, edit sites, files,
  numbered requirements, feature tests): 9 easy / 9 medium / 9 hard. Neither is calibrated against
  solver pass rates (no model access, see section 8).

## 4. Variation strategy

Variation happens at two levels.

1. **Families and blueprints**: different parts of click and different kinds of work.

| family | blueprint | click extension point | files |
|---|---|---|---|
| new parameter type: quantity parsing | duration-type, bytesize-type | `ParamType` subclass + public export | `types.py`, `__init__.py` |
| new parameter type: structured pairs | keyvalue-type | `ParamType` subclass reusing `INT`/`FLOAT` conversion | `types.py`, `__init__.py` |
| rule change in an existing type: ranges | range-step | `_NumberRangeBase` (`IntRange`, `FloatRange`) | `types.py` |
| rule change in an existing type: choices | choice-aliases | `Choice.__init__`, `convert`, error text, `shell_complete` | `types.py` |
| parser interaction | option-relations | `Option.__init__` + `Command.parse_args` | `core.py` |
| dispatch | command-aliases, command-abbreviations | `Command`/`Group` resolution, help formatting, errors | `core.py` |
| help rendering | command-sections | `Command.__init__`, `Group.format_commands` (+ `section_order`) | `core.py` |

2. **Behaviour axes within a blueprint**: each variant changes *rules*, recorded in
   `task.toml [metadata.variant_axes]`. Examples:
   * duration: units `s/m/h/d` vs `ms…h` vs `s…w`; compound `1h30m` allowed or not; a bare number
     means seconds, minutes or is rejected; fractions; an upper bound.
   * option-relations: `conflicts_with` and/or `requires`; whether environment-variable and prompted
     values count as "provided" (defaults never do).
   * command-aliases: aliases shown inline, as a suffix, or hidden in help; whether the subcommand
     sees the canonical or the typed name; whether "did you mean" suggests aliases.
   * command-abbreviations: minimum prefix length 1, 2 or 3; hidden commands abbreviable or not;
     case-sensitive or case-insensitive prefixes.
   * keyvalue: separator `=` or `:`; values as str/int/float; empty values allowed or not; key case
     folding; identifier-only keys; whitespace stripping.
   * choice-aliases: aliases follow `case_sensitive` or are exact; listed in errors or hidden;
     offered in completion or not.
   * command-sections: sections by first appearance, alphabetically, or by explicit
     `section_order`; unsectioned commands first or last and under which heading.

   A unit test (`tests/test_factory.py`) asserts that no two variants of a blueprint share the same
   axes, so renaming alone cannot count as a variant.

3. **Measured diversity** (`scripts/diversity.py`, full output in `docs/DIVERSITY.md`):
   27 distinct axis settings, every pair within a blueprint at least 2 axes apart; 79 edit sites; reference-code overlap (added-line Jaccard) 0.69
   within a blueprint vs 0.03 across blueprints; 31 % of instruction lines differ on average between
   two variants of one blueprint (minimum 14.8 %, command-abbreviations). Instruction vocabulary overlaps strongly within a blueprint (token
   Jaccard 0.88) by design: variants are the same feature with different rules.

## 5. Validation evidence

Per variant, in this order (`repomint/factory/pipeline.py`):

| gate | rule | rejection reason |
|---|---|---|
| baseline | click suite ×3; only tests passing in all 3 runs enter `pass_to_pass` (2,410; 0 flaky) | — |
| nop | every feature test fails on the untouched repository | `feature_tests_pass_without_feature` |
| oracle | with the reference, every feature test passes; repeated run identical | `oracle_fails_feature_tests`, `nondeterministic_feature_tests` |
| regression | with the reference, all 2,410 `pass_to_pass` tests pass | `reference_breaks_regressions` |
| mutation | up to 30 AST mutants of the lines the reference **adds** (compare, binop, boolop, drop-not, flip-bool, off-by-one, string, return-none, negate-if, delete-call); feature tests must kill ≥ 60 % | `weak_tests_mutation_score_below_0.6` |

**Results (final run, seed 7):** 27 accepted, 0 rejected; 545/593 mutants killed (91.9 %; lowest
task 83 %), 439 feature tests in total. Across the 593 mutants, 528 leave a feature-test share
strictly between 0 and 1 (mean 0.65): the reward is graded, not all-or-nothing. Full table in the README and `samples/click-8.5.1/factory_report.json`.

**Failure cases and fixes (all fixes are to the generator, never to outputs):**

1. First full run: all 3 `range-step` variants rejected with `feature_tests_pass_without_feature`
   (two guard tests checked unchanged behaviour only). Fix: guard tests now also exercise the new
   parameter. Log: `samples/click-8.5.1/logs/factory_run_first_attempt_with_rejections.log`.
2. Duration tests referenced `click.Duration` at module level, so at nop the whole file failed to
   collect. Fix: CLIs are built inside a `make_cli()` helper so each test fails individually.
3. Overriding pytest `addopts` re-enabled ~31,000 stress tests and stalled the run. Fix: keep
   `-m "not stress"`.
4. JUnit node-id mapping bug in the grader (section 2). Fix: node-id JSON plugin.
5. `command-sections`, first run: all variants rejected with `feature_tests_pass_without_feature`
   (the "no sections means unchanged help" test also passed on the untouched repo). Fix: the test now
   passes `section=None` explicitly, which only the feature accepts.
6. `choice-aliases` passed the gate at 9/13 mutants; survivors showed the error messages and the
   `case_sensitive` default were untested. Tests were strengthened: 12/13, 17/18, 15/16.
7. The diversity analysis showed the two abbreviation variants differed in only two instruction
   lines. A third axis (case-insensitive prefixes) and a third variant were added and validated.
   It also found two pairs (range-step, choice-aliases) differing in a single rule axis; their
   presets were changed so every pair differs in at least 2 axes, and a unit test now enforces it.

**Harbor matrix.** `scripts/simulate_harbor.py` executes every package's own `tests/test.sh` with
container paths mapped to a local checkout: **27/27 tasks give nop = 0.0 and oracle = 1.0**
(`samples/click-8.5.1/logs/local_matrix_simulated.log`). This is not a Docker run.
The official check runs in GitHub Actions (`.github/workflows/harbor.yml`):
`harbor run -p samples/click-8.5.1/tasks -a nop|oracle -k 1`, then `scripts/check_harbor_rewards.py`
asserts reward 0.0/1.0 per trial and uploads all trial logs as the `harbor-jobs` artifact.
**Docker result: nop 27/27 tasks reward 0.0, oracle 27/27 tasks reward 1.0, 0 environment errors, `harbor lint --select ALL` clean** — [run 46388887941](https://github.com/Shine-5705/repomint/actions/runs/46388887941) (nop ~6 min, oracle ~6 min on a standard runner; reward lines copied to `samples/click-8.5.1/logs/harbor_docker_ci_rewards.txt`, full trial logs in the run's `harbor-jobs` artifact).

**Repeatability.** Two full runs from a clean checkout produced byte-identical patches, tests and task
ids. CI repeats two blueprints on a fresh clone and diffs the result against the committed samples.

## 6. Reused components, tools and models (declared)

* pallets/click 8.5.1 (BSD-3-Clause), pytest 9.2.0, Harbor 0.25 (format, `lint`, `run`, nop/oracle
  agents), Docker, git, GitHub Actions, Python standard library (`ast`, `subprocess`, `json`).
* **No LLM is called by the pipeline.** Generation is deterministic and needs no API key.
* The code was written with help from an AI coding assistant (Grok Bot).

## 7. Walkthrough

```bash
pip install -e .
scripts/setup_click.sh work/click 8.5.1        # verifies the commit hash
python -m repomint factory --repo work/click --base-ref 8.5.1 --out out
python scripts/factory_table.py out/factory_report.json
harbor run -p out/tasks -a nop -k 1 -o jobs/nop --no-delete -y
harbor run -p out/tasks -a oracle -k 1 -o jobs/oracle --no-delete -y
```

Open one package, for example `samples/click-8.5.1/tasks/click-command-abbreviations-7bb6bbc2/`:
`instruction.md` → `solution/solution.patch` → `tests/test_feature.py` → `task.toml`.

## 8. Limitations and next steps

* Blueprints are engineer-written; the factory automates variants, validation and packaging.
  Next: LLM-proposed blueprints (and new presets) filtered by the same gates.
* Mutation testing samples ≤ 30 mutants per task; most survivors are error-message string mutants
  or equivalent mutants.
* **No real agent baseline.** No free model access was available, so no solver pass rates are
  reported; tiers come from measured complexity. Running Harbor with a coding agent
  (`harbor run -a <agent> -m <model>`) on `samples/` is the first thing to do with credits.
* One repository. zod (the next candidate) was assessed: its current release pins the `nub`
  package manager, which pnpm/npm refuse, so it was not added rather than shipped unvalidated.
