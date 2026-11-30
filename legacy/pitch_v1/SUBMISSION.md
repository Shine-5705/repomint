# Innodata AI Hackathon: submission checklist (Coding Task Factory)

Deadline: **6 Dec 2026, 11:59 PM IST**, via the Hack2skill participant dashboard. Shine registers and submits herself; nothing has been submitted.

| Required (FAQ) | Where |
|---|---|
| Source code | https://github.com/Shine-5705/repomint |
| Setup instructions | README → Quick start; `setup_targets.sh` |
| Sample outputs | `docs/data/tasks.json` (every task: issue, patches, F2P/P2P); live browser at https://shine-5705.github.io/repomint/ |
| Validation evidence | `docs/data/summary.json` (funnel per repo, rejection reasons, self-check, reproducibility) |
| Technical explanation | README → How it works, Limitations; `pitch/DECK_OUTLINE.md` |

How it maps to the judging criteria:
- **Working implementation (25):** a CLI that mints, grades and self-checks; the dashboard is built from a real run.
- **Accuracy & validation (25):** every task proven fail→pass; reference patch resolves 100% and an empty patch 0%; flake and determinism gates.
- **Meaningful variation (20):** 3 strategies, 5+ defect operators, 3 hint levels, 6 repos; entropy and issue-text similarity are measured.
- **Originality & engineering (15):** commit replay with interface extraction, leakage gate, coverage-context targeting.
- **Impact & clarity (15):** SWE-bench-compatible output that drops into existing eval harnesses.

Before submitting: record the video per `pitch/DEMO_SCRIPT.md`, read the full problem statement after logging in, and check for any extra format requirements.
