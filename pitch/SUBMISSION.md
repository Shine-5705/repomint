# Innodata submission texts (drafts — not submitted)

## Prototype Brief (1013 chars, limit 1024)

RepoMint is a task factory for Track 1. It reads an unmodified clone of pallets/click 8.5.1 (commit cf19179e, all 2,410 tests pass) and generates feature-development tasks, not bug fixes. Six blueprints bind parametric feature specs to click extension points: Duration and ByteSize types, IntRange/FloatRange step, option conflicts/requires, command aliases and prefix abbreviations. Seeded variants change the rules (units, value sources, help output, prefix length), and each renders requirements, a reference patch and oracle-derived tests. A variant ships only if its feature tests fail without the feature, pass twice with the reference, all regressions pass, and at least 60% of AST mutants of the new code are caught. Result: 17 Harbor 0.25 packages, 0 rejected in the final run, 399/438 mutants killed (91.1%), byte-identical regeneration, harbor lint clean. Each package has a digest-pinned Dockerfile, a separate no-network verifier, the grading rule from the brief, and nop/oracle checks in Docker CI.

## Tech Stack (991 chars, limit 1024)

Pipeline: Python 3.12 (standard library ast, subprocess, json; PyYAML), git for clone/checkout/diff. Target: pallets/click 8.5.1 (BSD-3-Clause), its own pytest suite, pytest 9.2.0, click.testing.CliRunner for feature tests. Task format: Harbor 0.25.x (schema 1.4 task.toml, instruction.md, solution/ patch, tests/ with fail_to_pass.json and pass_to_pass.json, environment/Dockerfile); validated with harbor lint --select ALL and harbor run -a nop / -a oracle. Containers: Docker, python:3.12-slim pinned by digest, separate verifier container with no network, non-root agent user. Validation: custom pytest results plugin (outcomes per node id), AST mutation engine (10 operators) on added lines, 3x baseline flake filter. CI: GitHub Actions (unit tests, determinism smoke test, Dockerised pipeline, Harbor nop/oracle over all tasks). Models: no LLM is called by the pipeline; the code was written with help from an AI coding assistant (Grok Bot). Licence: MIT (tasks inherit BSD-3-Clause).

## Other fields

* Challenge: Track 1 — Coding Task Factory
* GitHub: https://github.com/Shine-5705/repomint
* Deck PDF: pitch/RepoMint_Innodata_Track1_DRAFT.pdf (template-based)
* Demo video: optional; script in pitch/DEMO_SCRIPT.md
