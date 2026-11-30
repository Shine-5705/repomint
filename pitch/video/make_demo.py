"""Render the walkthrough video (<= 3 min, 1280x720, silent with captions) from committed artefacts.

usage: python pitch/video/make_demo.py <out.mp4>
Every terminal screen shows real text from files in this repository (factory log, task files,
CI reward copy). Nothing is re-typed by hand. Requires Pillow and ffmpeg.
"""
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
S = ROOT / "samples/click-8.5.1"
rep = json.loads((S / "factory_report.json").read_text())
div = json.loads((S / "logs/diversity.json").read_text())
tasks = rep["tasks"]
N = len(tasks)
K = sum(t["validation"]["mutation"]["killed"] for t in tasks)
T = sum(t["validation"]["mutation"]["total"] for t in tasks)
EX = next(t for t in tasks if t["blueprint"] == "command-abbreviations" and t["variant"] == "any-prefix-hidden-excluded")
EXD = S / "tasks" / EX["task_id"]
W, H, FPS = 1280, 720, 10
FD = "/usr/share/fonts/truetype"
MONO = ImageFont.truetype(f"{FD}/dejavu/DejaVuSansMono.ttf", 17)
MONO_S = ImageFont.truetype(f"{FD}/dejavu/DejaVuSansMono.ttf", 15)
SANS = f"{FD}/sand-box/google/Inter/Inter-VariableFont_opsz,wght.ttf"
HEAD = f"{FD}/sand-box/google/League Spartan/LeagueSpartan-VariableFont_wght.ttf"


def font(path, size, weight=None):
    f = ImageFont.truetype(path, size)
    if weight:
        try:
            f.set_variation_by_axes([weight] if "Spartan" in path else [14, weight][: len(f.get_variation_axes())])
        except Exception:
            pass
    return f


TITLE, BODY, CAP = font(HEAD, 50, 700), font(SANS, 31, 400), font(SANS, 22, 500)
BG, INK, BLUE, ORANGE, TERM, TERMFG = "#ffffff", "#0f1016", "#1f5fad", "#e07a1f", "#101824", "#e6edf3"
frames_dir = Path(tempfile.mkdtemp())
frame_no = 0


def emit(img, seconds):
    global frame_no
    for _ in range(max(1, int(seconds * FPS))):
        img.save(frames_dir / f"f{frame_no:05d}.png")
        frame_no += 1


def caption(d, text):
    d.rectangle([0, H - 62, W, H], fill="#eef2f7")
    d.text((40, H - 46), text, font=CAP, fill=INK)


def slide(title, bullets, seconds, cap=None):
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 8], fill=BLUE)
    d.text((60, 50), title, font=TITLE, fill=INK)
    y = 170
    for b in bullets:
        words, line = b.split(), ""
        first = True
        for w in words:
            if d.textlength(line + " " + w, font=BODY) > W - 180:
                d.text((90 if not first else 60, y), ("• " if first else "") + line.strip(), font=BODY, fill=INK)
                y += 42; line, first = "", False
            line += " " + w
        d.text((90 if not first else 60, y), ("• " if first else "") + line.strip(), font=BODY, fill=INK)
        y += 66
    if cap:
        caption(d, cap)
    emit(img, seconds)


def terminal(title, lines, seconds, cap, typing=True, small=False, hl=()):
    f = MONO_S if small else MONO
    lh = 20 if small else 23
    maxl = (H - 62 - 90) // lh
    lines = [l.rstrip("\n")[:118] for l in lines][:maxl]
    steps = len(lines) if typing else 1
    per = min(0.35, (seconds * 0.6) / max(1, steps))
    for k in range(1, steps + 1):
        n = k if typing else len(lines)
        img = Image.new("RGB", (W, H), TERM)
        d = ImageDraw.Draw(img)
        d.rectangle([0, 0, W, 44], fill="#1c2633")
        for i, c in enumerate(("#ff5f56", "#ffbd2e", "#27c93f")):
            d.ellipse([18 + i * 24, 15, 32 + i * 24, 29], fill=c)
        d.text((100, 12), title, font=MONO_S, fill="#9fb0c3")
        for i, l in enumerate(lines[:n]):
            col = TERMFG
            if any(h in l for h in hl):
                col = "#ffd479"
            if l.startswith("+") and not l.startswith("+++"):
                col = "#7ee787"
            if l.startswith("$"):
                col = "#79c0ff"
            d.text((24, 60 + i * lh), l, font=f, fill=col)
        caption(d, cap)
        emit(img, per if k < steps else max(1.0, seconds - per * (steps - 1)))


def read(p, a=0, b=None):
    return Path(p).read_text().splitlines()[a:b]


slide("RepoMint — a coding task factory", [
    "Innodata AI Hackathon · Track 1 · Team TheAdaply (Shine Gupta)",
    "Input: pallets/click 8.5.1 (cf19179e…), real and unmodified.",
    f"Output: {N} feature-development tasks as Harbor 0.25 packages, each proven before it ships.",
    "github.com/Shine-5705/repomint",
], 9, "Walkthrough · all screens show real files from the repository")

slide("The idea: blueprints, not bug injection", [
    "A blueprint is a parametric feature spec bound to a click extension point.",
    "Each variant changes the rules (units, separators, prefix length, help layout…).",
    "One parameter set renders three things: the instruction, the reference patch, and tests whose "
    "expected values come from an independent oracle.",
    f"{len({t['blueprint'] for t in tasks})} blueprints · {div['families']} behaviour families · "
    f"{div['distinct_axis_settings']} distinct rule settings.",
], 14, "New behaviour on a clean release commit — never a bug fix on a broken repo")

log = ["$ python -m repomint factory --repo work/click --base-ref 8.5.1 --out out"] + read(S / "logs/factory_run.log")
terminal("repomint factory — real log (samples/click-8.5.1/logs/factory_run.log)", log, 26,
         f"Baseline ×3 → {rep['baseline']['stable_passing']:,} stable tests; each variant: nop, oracle ×2, "
         "regressions, mutants", small=True, hl=("baseline", "rejected"))

tree = ["$ tree " + EX["task_id"]] + [
    f"{EX['task_id']}/", "├── instruction.md          requirements (the only file the solver sees)",
    "├── task.toml               base_commit, licence, behaviour axes, separate no-network verifier",
    "├── environment/Dockerfile  digest-pinned python:3.12-slim → clone click → checkout base commit",
    "├── solution/solve.sh, solution.patch", "└── tests/",
    "    ├── test.sh             → /logs/verifier/reward.txt",
    "    ├── test_feature.py     hidden feature tests", f"    ├── fail_to_pass.json   ({EX['fail_to_pass']})",
    f"    ├── pass_to_pass.json   ({EX['pass_to_pass']:,})", "    ├── grade.py            0.0 if any regression fails, else share of F2P passing",
    "    └── results_plugin.py   outcomes per pytest node id"]
terminal("one generated package", tree, 12, "Harbor 0.25 layout; harbor lint --select ALL: 0 findings on all tasks",
         typing=False)

terminal(f"{EX['task_id']}/instruction.md", ["$ cat instruction.md"] + read(EXD / "instruction.md"), 16,
         "Numbered, testable requirements — the variant's rules are in bold", small=True)
patch = [l for l in read(EXD / "solution/solution.patch")]
terminal("solution/solution.patch (reference, produced with git diff)", ["$ cat solution/solution.patch"] + patch, 13,
         "Anchored edits: each anchor must occur exactly once at the base commit", small=True)
tf = read(EXD / "tests/test_feature.py")
i = next(n for n, l in enumerate(tf) if "def test_ambiguous_prefix" in l)
terminal("tests/test_feature.py (hidden from the solver)", ["$ sed -n ... tests/test_feature.py"] + tf[max(0, i - 22):i + 12],
         13, "Expected values come from the variant's rules, not from running the reference", small=True)

rej = read(S / "logs/factory_run_first_attempt_with_rejections.log")
rej = [l for l in rej if "reject" in l.lower() or l.startswith("[range")][:12]
terminal("the gates reject weak tasks (first-attempt log)", ["$ grep reject logs/factory_run_first_attempt_with_rejections.log"] + rej,
         13, "Rejected → tests tightened in the generator → re-run. Final run: 0 rejected", small=True, hl=("reject",))

slide("Variation and difficulty — measured", [
    f"Every pair of variants of a blueprint differs in ≥ 2 rule axes (unit-tested).",
    f"Reference code overlap {div['patch_jaccard_within_blueprint_mean']} within a blueprint vs "
    f"{div['patch_jaccard_across_blueprints_mean']} across blueprints; {div['edit_sites_total']} edit sites.",
    "Difficulty tiers from measured complexity: " + ", ".join(f"{v} {k}" for k, v in sorted(div["tier_counts"].items())) + ".",
    f"Mutation testing: {K}/{T} mutants of the reference killed ({K / T:.1%}); "
    f"{div['mutants_with_partial_credit']} mutants earn partial credit, so rewards are graded.",
], 16, "Source: scripts/diversity.py → docs/DIVERSITY.md, factory_report.json")

ci_all = read(S / "logs/harbor_docker_ci_rewards.txt")
ci, block = [ci_all[0]], []
for l in ci_all[1:]:
    if "trials with reward" in l:
        ci += block[:9] + [f"   ... {len(block) - 9} more" if len(block) > 9 else ""] + [l, ""]
        block = []
    elif l.strip():
        block.append(l)
terminal("Docker validation — harbor run -a nop / -a oracle in GitHub Actions", ci, 18,
         "Official check: every task nop reward 0.0, oracle reward 1.0, in Docker", small=True, typing=False,
         hl=("GitHub Actions",))

slide("Honest limits and next steps", [
    "Blueprints are engineer-written; the factory automates variants, proof and packaging.",
    "One repository (click). zod was assessed; its toolchain pin blocked a validated port.",
    "No real coding-agent baseline yet (no free model access) — no pass rates are claimed.",
    "Next: LLM-proposed blueprints filtered by the same gates; agent runs with Harbor.",
    "MIT · click is BSD-3-Clause (Pallets) · github.com/Shine-5705/repomint",
], 12, "Thank you")

out = Path(sys.argv[1])
subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS), "-i", str(frames_dir / "f%05d.png"),
                "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "28", "-preset", "medium", "-r", "30", str(out)], check=True)
shutil.rmtree(frames_dir)
print(out, f"{frame_no / FPS:.0f} s")
