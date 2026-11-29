"""Heuristic difficulty features. Calibrate against real solvers with `repomint calibrate`."""
from __future__ import annotations

import math


def features(kind: str, patch_lines: int, n_f2p: int, files: int, cyclo: int, hint: str) -> dict:
    score = (math.log2(1 + patch_lines) * 1.0 + math.log2(1 + cyclo) * 0.8 + (files - 1) * 1.5
             + {"function": 0.0, "file": 1.0, "none": 2.0}.get(hint, 0.0)
             + {"removal": 1.0, "mutation": 0.5, "history": 1.5}[kind] - math.log2(1 + n_f2p) * 0.3)
    tier = "easy" if score < 4 else "medium" if score < 6.5 else "hard"
    return {"patch_lines": patch_lines, "n_fail_to_pass": n_f2p, "files": files, "cyclomatic": cyclo,
            "hint_level": hint, "score": round(score, 2), "tier": tier}
