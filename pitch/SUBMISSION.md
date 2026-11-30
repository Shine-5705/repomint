# Innodata submission texts (drafts — not submitted)

Numbers from: samples/click-8.5.1/factory_report.json; Docker CI run 46388887941.

## Prototype Brief (985 chars, limit 1024)

RepoMint is a Track 1 task factory. It reads an unmodified clone of pallets/click 8.5.1 (commit cf19179e, 2,410 stable tests) and generates feature-development tasks, never bug fixes. Nine blueprints in seven families bind parametric feature specs to click extension points: Duration, ByteSize and KeyValue types, range step, Choice aliases, option conflicts/requires, command aliases, prefix abbreviations and help sections. Each seeded variant changes the rules (every pair differs in 2+ axes) and renders requirements, a reference patch and oracle-derived tests. A variant ships only if its tests fail without the feature, pass twice with it, all regressions pass and 60%+ of AST mutants are caught. Result: 27 Harbor 0.25 packages, 0 rejected, 545/593 mutants killed (91.9%), graded partial credit, measured difficulty tiers (9/9/9), byte-identical regeneration, harbor lint clean, and Docker CI nop 0.0 / oracle 1.0 on 27 tasks. Separate no-network verifier, digest-pinned images.

## Tech Stack (996 chars, limit 1024)

Pipeline: Python 3.12 (standard library ast, subprocess, json; PyYAML), git for clone/checkout/diff. Target: pallets/click 8.5.1 (BSD-3-Clause), its own pytest suite, pytest 9.2.0, click.testing.CliRunner for feature tests. Task format: Harbor 0.25.x (schema 1.4 task.toml, instruction.md, solution/ patch, tests/ with fail_to_pass.json and pass_to_pass.json, environment/Dockerfile); checked with harbor lint --select ALL and harbor run -a nop / -a oracle. Containers: Docker, python:3.12-slim pinned by digest, separate no-network verifier, non-root agent user. Validation: pytest results plugin (outcomes per node id), AST mutation engine (10 operators) on added lines, 3x baseline flake filter, diversity/difficulty analysis script. CI: GitHub Actions (unit tests, determinism check, Dockerised pipeline, Harbor nop/oracle on all tasks). Models: no LLM is called by the pipeline; code written with help from an AI coding assistant (Grok Bot). Licence: MIT; tasks inherit click's BSD-3-Clause.

## Other fields

* Team name: TheAdaply (assumed — Shine's usual team name; the name registered on the Innodata portal was not found, check before submitting)
* Team leader: Shine Gupta
* Challenge: Track 1 — Coding Task Factory
* GitHub: https://github.com/Shine-5705/repomint · results page: https://shine-5705.github.io/repomint/
* Deck PDF: pitch/RepoMint_Innodata_Track1_DRAFT.pdf (official template, 11 slides, 0.97 MB)
* Demo video: pitch/video/RepoMint_demo.mp4 (2 min 35 s, 1280x720, silent with captions, 1.6 MB; rendered by pitch/video/make_demo.py from files in the repo). Not uploaded to YouTube.
