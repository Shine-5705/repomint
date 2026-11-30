# RepoMint

**Verified coding tasks, minted from real repositories.**

RepoMint reads an existing Python repository, proposes candidate coding tasks, and ships only the ones that survive a stack of validation gates. Each task has a realistic issue, a hidden reference solution, fail-to-pass and pass-to-pass tests, and a grader. The output uses SWE-bench-style JSONL, so it plugs into existing evaluation harnesses.

Live dashboard (every number comes from the committed run): https://shine-5705.github.io/repomint/

Built for the Innodata AI Hackathon, *Coding Task Factory* track.

---

## Why

Coding benchmarks go stale and leak into training data. Hand-written tasks are slow to make. LLM-written tasks are often unsolvable, flaky, or give away the answer. RepoMint treats each task as a claim that must be **proven** before it ships:

* the target tests **fail** in the broken state and **pass** with the reference solution;
* the failure is **deterministic** (two identical broken-state runs);
* the change is **contained** (no more than 50% of the suite breaks, and no import or collection breakage);
* the issue text **does not leak** the solution;
* the task is **specified** (docstring, test-derived examples, class context, required interface, or observed failures);
* no two tasks test the **same behaviour**.

## How it works

```
repo ──► baseline ×3 (keep stable passing tests, drop flaky)
     ──► coverage map (coverage.py dynamic contexts: test ⇄ lines)
     ──► candidate strategies
           removal   re-implement a covered function from its spec
           mutation  single-line AST bug: compare/binop/boolop/not/off-by-one/slice
           history   re-land a real commit: source reverted, tests kept at HEAD,
                     the commit message becomes the issue
     ──► gates: quick relevant run → 2 full broken runs (determinism) → blast radius
               → collection check → reference restore → dedupe → spec check → leakage
     ──► statement writer (hint level chosen deterministically: function / file / none)
     ──► tasks.jsonl + per-task folder + run.json (funnel, timings) + grader
```

Each task folder `out/tasks/<instance_id>/` contains `problem.md`, `broken.patch` (applied to HEAD to set up the task), `solution.patch` (reference) and `task.json`.

`tasks.jsonl` fields: `instance_id, repo, repo_name, base_commit, problem_statement, broken_patch, patch, FAIL_TO_PASS, PASS_TO_PASS, kind, file, symbol, difficulty, meta` (hint level, operator, source commit…), `license, generator, seed`.

**Difficulty** is a heuristic tier (easy/medium/hard) built from patch size, files touched, F2P count, cyclomatic complexity and hint level. It has **not yet been calibrated against an LLM solver.** That calibration is on the roadmap and needs model API access.

## Quick start

```bash
pip install -e .                         # RepoMint itself needs only Python 3.10+ and PyYAML
./setup_targets.sh targets               # clones targets at pinned commits; one uv venv per target (needs uv, git)
python3 -m repomint --root targets mint configs/tinyshop.yaml --out out_demo --seed 7
python3 -m repomint --root targets selfcheck configs/tinyshop.yaml --out out_demo
python3 -m repomint --root targets grade configs/tinyshop.yaml out_demo/tasks/<instance_id>/task.json my_fix.patch  # "-" = empty patch
ROOT=targets OUT=out_v2 ./run_all.sh     # the showcase run across all targets
python3 -m repomint site --out out_v2 --site docs   # refresh the dashboard data
```

To add a repository, write a YAML config like `configs/toolz.yaml` (dir, url, license, packages, test paths and args).

## Results

<!-- RESULTS -->
Showcase run (seed 7), committed as `docs/data/`:

| Repository | Commit | Stable tests | Candidates validated | Accepted |
|---|---|---|---|---|
| tinyshop | `ec1625a4` | 14 | 22 | 16 |
| cachetools | `321a3b6b` | 480 | 24 | 22 |
| toolz | `451af60d` | 187 | 31 | 23 |
| itsdangerous | `672971d6` | 297 | 32 | 18 |
| slugify | `061663ba` | 140 | 33 | 18 |
| humanize | `74f1c4ab` | 747 | 31 | 24 |
| **total** | | | **173** | **121** |

Rejections: no_failing_test (equivalent or untested change): 22; too_destructive (>50% of suite fails): 16; underspecified (no docstring, examples or class context): 10; breaks_import_or_collection: 3; duplicate_behaviour: 1.

Grader self-check: reference patch resolved **121/121** tasks; empty patch resolved **0/121**.
Mix: {'removal': 42, 'mutation': 59, 'history': 20} by strategy; hint levels {'function': 64, 'none': 16, 'file': 41}; heuristic tiers {'medium': 66, 'easy': 35, 'hard': 20}; 99 distinct functions in 30 files; mean pairwise issue-text Jaccard 0.254.
Reproducibility: re-minting tinyshop, toolz, slugify with the same seed gave 57/57 identical task fingerprints.
<!-- /RESULTS -->

## Reproducibility

Minting is deterministic for a fixed seed, pinned target commits and the same Python and dependency versions. `run.json` carries a sha256 fingerprint over every task's id, patch, statement and F2P set. The dashboard reports a same-seed re-mint compared task by task.

## Limitations (honest list)

* Python + pytest only. Execution happens in per-target virtualenvs, not containers.
* Difficulty tiers are heuristic and not solver-calibrated.
* Issue text is template + project text (docstrings, commit messages, test failures). No LLM rewriting is used, so wording variety is limited (mean pairwise Jaccard is reported on the dashboard).
* History tasks depend on the quality of the project's commit messages. Terse ones are enriched with observed failures or rejected.

## Roadmap

1. LLM-polished issue text behind the same leakage gate.
2. Solver-calibrated difficulty (pass@k across models).
3. Docker sandboxes, JS/TS and Java.
4. A continuous feed of fresh tasks from new commits, so benchmarks stay uncontaminated.

## Attribution and prior art

RepoMint is original code (MIT, see `LICENSE`). It **does not vendor** any target repository. Targets are cloned at pinned commits by `setup_targets.sh`, and generated tasks contain patches against them under their own licenses:

| Target | License | Pinned commit |
|---|---|---|
| [tkem/cachetools](https://github.com/tkem/cachetools) | MIT | `321a3b6b` |
| [pytoolz/toolz](https://github.com/pytoolz/toolz) | BSD-3-Clause | `451af60d` |
| [pallets/itsdangerous](https://github.com/pallets/itsdangerous) | BSD-3-Clause | `672971d6` |
| [un33k/python-slugify](https://github.com/un33k/python-slugify) | MIT | `061663ba` |
| [python-humanize/humanize](https://github.com/python-humanize/humanize) | MIT | `74f1c4ab` |
| tinyshop | MIT (generated by `examples/make_tinyshop.py`) | n/a |

The task format follows [SWE-bench](https://github.com/SWE-bench/SWE-bench) (Jimenez et al., 2023). The idea of synthesising tasks by breaking working code is in the spirit of [SWE-smith](https://github.com/SWE-bench/SWE-smith) (Yang et al., 2025) and classic mutation testing. No code from either project is used.
