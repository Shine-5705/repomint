"""Turn a validated candidate into an issue-style problem statement.

Deterministic templates by default (no API key needed). Every statement is
checked for solution leakage before a task is accepted.
"""
from __future__ import annotations

import re
import textwrap

HINT_LEVELS = ("function", "file", "none")


def _quote(text: str, limit: int = 900) -> str:
    text = textwrap.dedent(text).strip()
    if len(text) > limit:
        text = text[:limit].rsplit("\n", 1)[0] + "\n…"
    return "\n".join("> " + l if l else ">" for l in text.splitlines())


def _clean_msg(msg: str) -> str:
    msg = msg.strip().splitlines()[0] if msg.strip() else ""
    msg = re.sub(r"0x[0-9a-fA-F]{6,}", "0x…", msg)
    msg = re.sub(r"\s+", " ", msg)
    return msg[:220]


def removal(c, f2p: list[str], examples: list[str], class_doc: str | None = None) -> str:
    q = c.symbol
    out = [f"## Implement `{q}`", "",
           f"`{q}` in `{c.file}` is a stub that raises `NotImplementedError`. Implement it so the "
           "library behaves as its users expect.", "",
           f"**Signature**\n\n```python\n{c.meta['signature']}\n```", ""]
    if c.meta.get("docstring"):
        out += ["**Contract (the project's own docstring)**", "", _quote(c.meta["docstring"]), ""]
    if class_doc and not c.meta.get("docstring"):
        out += ["**Context (enclosing class docstring)**", "", _quote(class_doc, 600), ""]
    if examples:
        out += ["**Expected behaviour (examples taken from the project's usage)**", "", "```python"] + examples[:4] + ["```", ""]
    out += ["**Acceptance**", "",
            f"- {len(f2p)} hidden test(s) that exercise this behaviour must pass.",
            "- No existing test may regress. Do not edit tests."]
    return "\n".join(out)


def mutation(c, failures: list[tuple[str, str]], hint: str) -> str:
    q = c.symbol
    where = {"function": f"`{q}` (in `{c.file}`)", "file": f"code in `{c.file}`", "none": "the library"}[hint]
    out = [f"## Bug: wrong results from {where}", "",
           "A regression slipped in. The following checks from the project's test-suite now fail:", ""]
    for nid, msg in failures[:5]:
        out.append(f"- `{nid}`\n  - `{_clean_msg(msg) or 'fails'}`")
    if len(failures) > 5:
        out.append(f"- …and {len(failures) - 5} more")
    out.append("")
    if hint == "function" and c.meta.get("docstring"):
        out += ["**Intended behaviour (docstring)**", "", _quote(c.meta["docstring"], 600), ""]
    out += ["**Acceptance**", "", "- Fix the defect in library code; do not edit tests.",
            "- All listed checks pass and nothing else regresses."]
    return "\n".join(out)


def history(c, f2p: list[str], hint: str = "file", interface: list[str] | None = None,
            failures: list[tuple[str, str]] | None = None) -> str:
    m = c.meta
    body = m.get("body") or ""
    body = re.sub(r"(?im)^(signed-off-by|co-authored-by):.*$", "", body).strip()
    out = [f"## {m['subject']}", ""]
    if body:
        out += [body, ""]
    if interface:
        out += ["**Required interface** (names the hidden tests use)", "", "```python", "\n\n".join(interface), "```", ""]
    if len(body) < 60 and failures:
        # Terse commit message: add the observable symptoms so the task is specified by behaviour.
        out += ["**Observed failures** (from the project's test-suite)", ""]
        for nid, msg in failures[:4]:
            out.append(f"- `{nid}`" + (f"\n  - `{_clean_msg(msg)}`" if _clean_msg(msg) else ""))
        if len(failures) > 4:
            out.append(f"- …and {len(failures) - 4} more")
        out.append("")
    if hint in ("function", "file"):
        out += ["**Where to look:** " + ", ".join(f"`{f}`" for f in m["src_files"]), ""]
    out += [f"*Re-land this change from the project's history (originally {m['commit'][:10]}, {m['date'][:10]}).*", "",
            "**Acceptance**", "", f"- {len(f2p)} hidden test(s) covering the change must pass.",
            "- No existing test may regress. Do not edit tests."]
    return "\n".join(out)


def _norm(s: str) -> str:
    return re.sub(r"\s+", "", s)


def leaks(statement: str, solution_snippets: list[str], min_len: int = 24) -> list[str]:
    """Return solution lines that appear verbatim (whitespace-insensitive) in the statement."""
    ns = _norm(statement)
    hits = []
    for snip in solution_snippets:
        for line in snip.splitlines():
            n = _norm(line)
            if len(n) >= min_len and n in ns:
                hits.append(line.strip())
    return hits
