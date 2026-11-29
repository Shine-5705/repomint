# RepoMint: deck outline (8 slides)

1. **Title.** RepoMint: verified coding tasks, minted from real repositories. Shine Gupta, TheAdaply. Track: Coding Task Factory.
2. **Problem.** Coding evals saturate and leak. Hand-written tasks are slow; LLM-written tasks are often unsolvable, flaky or give away the answer. Labs pay for task data they can't trust.
3. **What RepoMint does.** Point it at any pytest repo and get SWE-style tasks (issue text, reference patch, fail-to-pass and pass-to-pass tests, grader) that have each passed a gate stack.
4. **How (architecture).** Coverage map → 3 strategies (feature removal, AST bug injection, commit replay) → gates (baseline ×3 flake filter, broken-state ×2 determinism, reference restore, ≤50% blast radius, leakage, dedupe) → statement writer → JSONL + grader + dashboard.
5. **Proof (real numbers from the run).** Candidates tried vs accepted per repo, rejection reasons, reference 100% / no-op 0% self-check, reproducibility fingerprint. Screenshot of the funnel.
6. **Variation.** Distribution charts: repo, strategy, operator, hint level, tier; issue-text similarity; unique functions. Why each axis matters for evaluation.
7. **Demo.** Brief's own example: tinyshop "add discount codes" commit becomes a validated feature task.
8. **Roadmap and impact.** LLM-written issue text with the same leakage gate; difficulty calibrated by real solver pass rates; Docker sandboxes and more languages; a continuous fresh-task feed so benchmarks don't go stale. Fit with Innodata's evaluation-data business.

Rules for every slide: only numbers from `out_v1/run.json`, `metrics.json` and `selfcheck.json`; no projected user or revenue figures.
