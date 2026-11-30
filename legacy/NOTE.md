# Legacy v1 pipeline (not part of the Innodata Track 1 submission)

`repomint mint|selfcheck|grade|site` (code in `repomint/strategies`, `repomint/pipeline.py`, `configs/`, `docs/`)
is the first RepoMint prototype. It produced SWE-style tasks by removing functions, injecting AST bugs and
replaying commits on several small PyPI repositories. Under the official Track 1 rules those are bug-fix
tasks that start from a *modified* repository, so they are out of scope. It is kept only for history.
The submission is the `repomint factory` command described in the top-level README.
