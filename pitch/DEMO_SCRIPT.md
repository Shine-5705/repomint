# RepoMint: demo video script (target 2:45)

Record in one take on a terminal and the dashboard. Shine narrates. Everything shown runs live; no mock output.

| Time | Screen | Say |
|---|---|---|
| 0:00 | Dashboard hero | "AI labs need coding tasks that are realistic, checkable and new. Most generated tasks are none of those. RepoMint is a factory that only ships a task after proving it." |
| 0:15 | Terminal: `python examples/make_tinyshop.py targets/tinyshop` then `git log --oneline` | "Here's the brief's own example, a small shopping app whose history includes 'add discount codes'." |
| 0:30 | `python -m repomint --root targets mint configs/tinyshop.yaml --out out_demo` (scroll the `+ task` lines) | "RepoMint maps tests to code, then proposes three kinds of tasks: re-implement a function, fix an injected bug, or re-land a real commit from its message." |
| 0:55 | Open `out_demo/tasks/tinyshop__history-*/problem.md` (discount codes) | "This is the discount-code feature. The issue is the human commit message plus the interface the hidden tests need. The implementation is held out; a leakage check rejects any statement that quotes it." |
| 1:15 | Show `solution.patch` and `task.json` FAIL_TO_PASS | "Reference solution, five fail-to-pass tests, and every other test as pass-to-pass." |
| 1:30 | `python -m repomint --root targets selfcheck configs/tinyshop.yaml --out out_demo` | "Our grader applies the reference: resolved. An empty patch: not resolved. Every task must pass both." |
| 1:50 | Dashboard: Validation funnel | "On five real open-source libraries the same pipeline tried N candidates and kept M. Each rejection has a reason: no failing test, flaky, too destructive, leaky." |
| 2:10 | Dashboard: Variation | "Variation is measured, not claimed: strategies, defect operators, location-hint levels, repos, and how different the issue texts are from each other." |
| 2:25 | Terminal: run `mint` again with the same seed, compare fingerprints | "Same seed, same tasks, byte for byte." |
| 2:35 | Dashboard task browser | "Output is SWE-bench-compatible JSONL with a grader, so it drops straight into an eval harness. That's RepoMint." |

Fill N and M from `out_v1/run.json` on recording day; do not round up.
