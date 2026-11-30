"""Fill the official Innodata hackathon template with RepoMint content (python-pptx).

usage: python pitch/build_deck.py <template.pptx> <out.pptx> [ci_note]
All numbers come from samples/click-8.5.1/factory_report.json and logs/.
"""
import json
import sys
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, MSO_AUTO_SIZE, PP_ALIGN
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parent.parent
rep = json.loads((ROOT / "samples/click-8.5.1/factory_report.json").read_text())
tasks = rep["tasks"]
killed = sum(t["validation"]["mutation"]["killed"] for t in tasks)
total = sum(t["validation"]["mutation"]["total"] for t in tasks)
SCORE = f"{killed / total:.1%}"
N = len(tasks)
NB = len({t["blueprint"] for t in tasks})
NF = len({t["family"] for t in tasks})
P2P = rep["baseline"]["stable_passing"]
DIV = json.loads((ROOT / "samples/click-8.5.1/logs/diversity.json").read_text())
TEAM = "TheAdaply"
EX = next(t for t in tasks if t["blueprint"] == "command-abbreviations" and t["variant"] == "any-prefix-hidden-excluded")
CI = sys.argv[3] if len(sys.argv) > 3 else "Docker run: GitHub Actions harbor-validate workflow"

INK, MUTED, BLUE, ORANGE, LIGHT = (RGBColor(0x0F, 0x10, 0x16), RGBColor(0x55, 0x5B, 0x66), RGBColor(0x1F, 0x5F, 0xAD),
                                    RGBColor(0xE0, 0x7A, 0x1F), RGBColor(0xEE, 0xF2, 0xF7))
HEAD, BODY, MONO = "League Spartan", "Inter", "DejaVu Sans Mono"

prs = Presentation(sys.argv[1])
S = list(prs.slides)


def text_shapes(slide):
    return [s for s in slide.shapes if s.has_text_frame and s.text_frame.text.strip()]


def set_lines(shape, lines, size=14, font=BODY, color=INK, first_bold=False, space=4):
    tf = shape.text_frame
    tf.word_wrap = True
    for p in list(tf.paragraphs)[1:]:
        p._p.getparent().remove(p._p)
    for i, line in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        for r in list(p.runs):
            r._r.getparent().remove(r._r)
        bold = False
        if isinstance(line, tuple):
            line, bold = line
        r = p.add_run()
        r.text = line
        r.font.size, r.font.name, r.font.color.rgb = Pt(size), font, color
        r.font.bold = bold or (first_bold and i == 0)
        p.space_after = Pt(space)


def box(slide, x, y, w, h, lines, size=12, font=BODY, color=INK, fill=None, line=None, align=PP_ALIGN.LEFT,
        shape=MSO_SHAPE.RECTANGLE, anchor=MSO_ANCHOR.TOP, bold_first=False):
    s = slide.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    if fill is None:
        s.fill.background()
    else:
        s.fill.solid(); s.fill.fore_color.rgb = fill
    if line is None:
        s.line.fill.background()
    else:
        s.line.color.rgb = line; s.line.width = Pt(1)
    s.shadow.inherit = False
    tf = s.text_frame
    tf.margin_left = tf.margin_right = Inches(0.08)
    tf.margin_top = tf.margin_bottom = Inches(0.04)
    tf.vertical_anchor = anchor
    set_lines(s, lines, size=size, font=font, color=color, first_bold=bold_first, space=2)
    for p in tf.paragraphs:
        p.alignment = align
    return s


def arrow(slide, x1, y1, x2, y2, color=MUTED):
    c = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
    c.line.color.rgb = color; c.line.width = Pt(1.5)
    ln = c.line._get_or_add_ln()
    from lxml import etree
    tail = etree.SubElement(ln, "{http://schemas.openxmlformats.org/drawingml/2006/main}tailEnd")
    tail.set("type", "triangle")
    return c


def heading(slide, title):
    sh = text_shapes(slide)[0]
    set_lines(sh, [title], size=20, font=HEAD, color=INK, first_bold=True)
    return sh


def body_shape(slide, x, y, w, h):
    sh = text_shapes(slide)[0]
    sh.left, sh.top, sh.width, sh.height = Inches(x), Inches(y), Inches(w), Inches(h)
    if h < 1:
        sh.text_frame.auto_size = MSO_AUTO_SIZE.NONE
        sh.text_frame.vertical_anchor = MSO_ANCHOR.TOP
        sh.text_frame.margin_top = sh.text_frame.margin_bottom = 0
    return sh


# ---- 1 title ---------------------------------------------------------------------------------------------
s = S[0]
vals = {"Team Name": TEAM, "Team Leader Name": "Shine Gupta",
        "Problem Statement": "Track 1 - Coding Task Factory (pallets/click)"}
for sh in text_shapes(s):
    key = sh.text_frame.text.split(":")[0].strip()
    if key in vals:
        set_lines(sh, [f"{key} : {vals[key]}"], size=16, font=HEAD, color=RGBColor(0x20, 0x27, 0x29))

# ---- 2 brief ----------------------------------------------------------------------------------------------
s = S[1]
shapes = text_shapes(s)
set_lines(shapes[0], ["Brief about the idea"], size=20, font=HEAD, first_bold=True)
shapes[1].left, shapes[1].top, shapes[1].width, shapes[1].height = Inches(0.45), Inches(1.45), Inches(5.6), Inches(3.8)
set_lines(shapes[1], [
    "RepoMint is a task factory: point it at a clone of pallets/click 8.5.1 and it generates realistic "
    "feature-development tasks for evaluating AI coding systems.",
    f"Each task asks for new behaviour that does not exist upstream - new parameter types, rule changes in "
    f"existing types, cross-option constraints, subcommand dispatch, help layout ({NF} families) - on the real, "
    "unmodified release commit.",
    "Every task ships as a Harbor 0.25 package: instruction, reference patch, hidden feature tests, the full "
    "regression suite, a Dockerfile pinned to the base commit and a grader.",
    "Nothing ships unless it is proven: feature tests fail without the feature, pass with it, regressions stay "
    "green and mutants of the reference are caught.",
], size=13, space=8)
for i, (big, small) in enumerate([(str(N), "validated task packages"), (str(NB), f"blueprints, {NF} families"),
                                  (SCORE, "mutants killed")]):
    box(s, 6.45, 1.45 + i * 1.25, 3.1, 1.1, [(big, True), small], size=13, fill=LIGHT, anchor=MSO_ANCHOR.MIDDLE)
    s.shapes[-1].text_frame.paragraphs[0].runs[0].font.size = Pt(30)
    s.shapes[-1].text_frame.paragraphs[0].runs[0].font.color.rgb = BLUE

# ---- 3 opportunity ----------------------------------------------------------------------------------------
s = S[2]
sh = body_shape(s, 0.34, 0.85, 9.3, 4.5)
set_lines(sh, [
    ("How is it different?", True),
    "Most generators break working code (bug injection) or replay history, so tasks are bug fixes and the "
    "starting repo is modified. RepoMint synthesises new features on an untouched release commit.",
    ("How does it solve the problem?", True),
    "A blueprint binds a parametric feature spec to a click extension point; each seeded variant changes the "
    "rules (units, sources, help rendering, prefix length...) and renders requirements, reference code and "
    "oracle-derived tests from the same parameters.",
    ("USP", True),
    f"Proof per task, not trust: nop fails, oracle passes twice, {P2P:,} regressions pass, mutation score >= 60 % "
    f"(achieved {SCORE}). Graded reward: {DIV['mutants_with_partial_credit']} of {DIV['mutants_evaluated']} "
    "mutants earn partial credit. Byte-identical regeneration, explicit rejection reasons, and a separate "
    "no-network verifier container so solvers cannot game the tests.",
], size=13, space=5)

# ---- 4 features -------------------------------------------------------------------------------------------
s = S[3]
sh = body_shape(s, 0.34, 0.85, 4.3, 4.5)
set_lines(sh, [
    ("Features", True),
    "One command: repomint factory --repo <click> -> Harbor tasks + factory_report.json",
    "Baseline x3 flake filter -> pass_to_pass list",
    "Anchored, applicability-checked reference edits -> solution.patch",
    "Validation gates with named rejection reasons",
    "AST mutation testing on the added lines",
    f"Measured diversity + difficulty tiers ({DIV['tier_counts'].get('easy', 0)} easy / "
    f"{DIV['tier_counts'].get('medium', 0)} medium / {DIV['tier_counts'].get('hard', 0)} hard)",
    "CI: Harbor nop/oracle in Docker; determinism check; Dockerised pipeline",
], size=12, space=5)
rows = [("Blueprint", "Variants differ in"),
        ("Duration type", "units, compound, bare number, max"),
        ("ByteSize type", "SI / IEC, fractions, max"),
        ("KeyValue type", "separator, value type, key rules"),
        ("Range step", "types, clamp snapping, help"),
        ("Choice aliases", "case rule, errors, completion"),
        ("Option relations", "constraint, value sources"),
        ("Command aliases", "help display, invoked name"),
        ("Abbreviations", "min prefix, hidden, case"),
        ("Command sections", "order, default section")]
tbl = s.shapes.add_table(len(rows), 2, Inches(4.8), Inches(0.95), Inches(4.85), Inches(4.0)).table
tbl.columns[0].width, tbl.columns[1].width = Inches(1.75), Inches(3.1)
for r, row in enumerate(rows):
    for c, val in enumerate(row):
        cell = tbl.cell(r, c)
        cell.text = val
        p = cell.text_frame.paragraphs[0]
        p.runs[0].font.size, p.runs[0].font.name = Pt(10), BODY
        p.runs[0].font.bold = r == 0
        p.runs[0].font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF) if r == 0 else INK
        cell.margin_top = cell.margin_bottom = Inches(0.03)
        cell.fill.solid(); cell.fill.fore_color.rgb = BLUE if r == 0 else (LIGHT if r % 2 else RGBColor(0xFF, 0xFF, 0xFF))

# ---- 5 process flow ---------------------------------------------------------------------------------------
s = S[4]
sh = body_shape(s, 0.34, 0.85, 9.3, 0.5)
set_lines(sh, [("Process flow: one variant through the gates", True)], size=16, font=HEAD)
steps = [("Baseline x3", "keep stable tests\n-> pass_to_pass"), ("Blueprint", "anchors unique?\nseeded variant"),
         ("nop", "feature tests\nmust FAIL"), ("Oracle x2", "apply edits -> patch\nall PASS, identical"),
         ("Regressions", f"{rep['baseline']['stable_passing']:,} tests\nmust PASS"),
         ("Mutation", "kill >= 60 %\nof AST mutants"), ("Harbor package", "write task;\nrestore checkout")]
w, gap, y = 1.2, 0.13, 1.75
for i, (a, b) in enumerate(steps):
    x = 0.4 + i * (w + gap)
    box(s, x, y, w, 1.25, [(a, True), b], size=10, fill=LIGHT if i not in (2, 3) else RGBColor(0xFD, 0xEB, 0xD8),
        line=BLUE, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE, shape=MSO_SHAPE.ROUNDED_RECTANGLE)
    if i < len(steps) - 1:
        arrow(s, x + w, y + 0.62, x + w + gap, y + 0.62)
box(s, 0.4, 3.45, 9.2, 1.3, [
    ("Any failed gate rejects the variant with a reason, logged in factory_report.json:", True),
    "oracle_fails_feature_tests | nondeterministic_feature_tests | reference_breaks_regressions | "
    "feature_tests_pass_without_feature | weak_tests_mutation_score_below_0.6 | blueprint_not_applicable",
    "Real examples: range-step and command-sections variants were rejected (a test passed without the feature); "
    f"tests were tightened. The final run accepts {N}/{N}.",
], size=11, line=MUTED)

# ---- 6 wireframe / package --------------------------------------------------------------------------------
s = S[5]
sh = body_shape(s, 0.34, 0.72, 9.3, 0.5)
set_lines(sh, [("What a generated task looks like (Harbor 0.25.x)", True)], size=16, font=HEAD)
box(s, 0.4, 1.5, 4.6, 3.6, [
    f"{EX['task_id']}/",
    "  instruction.md      requirements only",
    "  task.toml           base_commit cf19179e..",
    "                      licence, axes, seed",
    "  environment/",
    "    Dockerfile        clone @ base commit",
    "  solution/",
    "    solve.sh  solution.patch",
    "  tests/",
    "    test.sh           -> reward.txt",
    "    test_feature.py   hidden F2P tests",
    f"    fail_to_pass.json ({EX['fail_to_pass']})",
    f"    pass_to_pass.json ({P2P:,})",
    "    grade.py  results_plugin.py",
], size=10, font=MONO, fill=RGBColor(0x10, 0x18, 0x24), color=RGBColor(0xE6, 0xED, 0xF3))
box(s, 5.2, 1.5, 4.4, 3.6, [
    ("instruction.md (excerpt)", True),
    "1. click.Group accepts allow_abbreviations (default False).",
    "2. A token of at least 1 character that is a prefix of exactly one command selects it; option-like "
    "tokens never do.",
    "3. Hidden commands are not candidates; prefix matching is case-sensitive.",
    "5. Ambiguous prefix -> usage error, exit 2: Ambiguous command 'sta': could be start, status.",
    ("Reward", True),
    f"0.0 if any of the {P2P:,} regression tests fails; otherwise the share of the feature tests that pass.",
], size=11, line=MUTED)

# ---- 7 architecture ---------------------------------------------------------------------------------------
s = S[6]
heading(s, "Architecture")
box(s, 0.4, 1.4, 2.0, 1.2, [("pallets/click", True), "8.5.1 @ cf19179e\nunmodified clone\n+ venv, pytest 9.2"],
    size=10, fill=LIGHT, line=BLUE, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
box(s, 2.8, 1.1, 3.0, 3.2, [("repomint factory", True), f"blueprints/ ({NB})", "  anchors, variants, edits,",
                            "  instruction, tests", "pipeline.py  gates", "mutate.py  AST mutants",
                            "harbor.py  package writer", "runner + results plugin"],
    size=10, fill=RGBColor(0xFD, 0xEB, 0xD8), line=ORANGE, anchor=MSO_ANCHOR.MIDDLE)
box(s, 6.2, 1.1, 3.4, 1.4, [("samples/click-8.5.1/", True), f"{N} Harbor task packages",
                            "factory_report.json, logs"], size=10, fill=LIGHT, line=BLUE, anchor=MSO_ANCHOR.MIDDLE)
box(s, 6.2, 2.9, 3.4, 1.4, [("Harbor 0.25 in Docker", True), "harbor run -a nop    -> 0.0",
                            "harbor run -a oracle -> 1.0", "or any agent -> reward"],
    size=10, fill=LIGHT, line=BLUE, anchor=MSO_ANCHOR.MIDDLE)
arrow(s, 2.4, 2.0, 2.8, 2.0)
arrow(s, 5.8, 1.8, 6.2, 1.8)
arrow(s, 7.9, 2.5, 7.9, 2.9)
box(s, 0.4, 4.55, 9.2, 0.75, [
    "GitHub Actions: unit tests | factory determinism smoke test (fresh clone, diff vs committed samples) | "
    "Docker image of the pipeline | Harbor nop/oracle over all tasks with reward assertions and uploaded logs"],
    size=10, line=MUTED, anchor=MSO_ANCHOR.MIDDLE)

# ---- 8 technologies ---------------------------------------------------------------------------------------
s = S[7]
sh = body_shape(s, 0.34, 0.8, 9.3, 4.5)
set_lines(sh, [
    ("Technologies used", True),
    "Python 3.12 pipeline (standard library ast, subprocess, json; PyYAML)",
    "Target: pallets/click 8.5.1 (BSD-3-Clause), its own pytest suite, pytest 9.2.0",
    "Harbor 0.25.x task format and CLI (harbor lint --select ALL: 0 findings; harbor run nop/oracle)",
    "Docker: digest-pinned python:3.12-slim per task; separate, no-network verifier; non-root agent",
    "git (clone, checkout, diff -> patch), GitHub Actions for CI and Docker validation",
    ("Models declared", True),
    "No LLM is called by the pipeline: generation is deterministic and needs no API key.",
    "The code was written with help from an AI coding assistant (Grok Bot).",
], size=13, space=5)

# ---- 9 cost -----------------------------------------------------------------------------------------------
s = S[8]
sh = body_shape(s, 0.34, 0.8, 9.3, 1.3)
set_lines(sh, [("Implementation cost", True),
               "Measured on one CPU core; no paid services or model credits needed to generate tasks."],
          size=13, space=5)
secs = rep["timings"]["total"]
for i, (big, small) in enumerate([(f"{secs / 60:.0f} min", f"full run, {N} tasks"),
                                  (f"{secs / N:.0f} s", "per validated task"),
                                  ("$0", "model / API spend")]):
    box(s, 0.5 + i * 3.1, 2.3, 2.8, 1.5, [(big, True), small], size=13, fill=LIGHT, align=PP_ALIGN.CENTER,
        anchor=MSO_ANCHOR.MIDDLE)
    s.shapes[-1].text_frame.paragraphs[0].runs[0].font.size = Pt(32)
    s.shapes[-1].text_frame.paragraphs[0].runs[0].font.color.rgb = BLUE
box(s, 0.5, 4.1, 9.0, 0.9, ["Docker validation uses free GitHub Actions minutes. Optional next step: LLM-proposed "
                            "blueprints, checked by the same gates, within event model-credit limits."],
    size=11, color=MUTED)

# ---- 10 requirements / evidence ---------------------------------------------------------------------------
s = S[9]
sh = body_shape(s, 0.34, 0.72, 9.3, 0.5)
set_lines(sh, [("Hackathon requirements: where to find each one", True)], size=16, font=HEAD)
rows = [("Requirement", "Evidence"),
        ("Supplied repo, verified commit", f"click 8.5.1, cf19179e8e2f... (full hash in task.toml); {P2P:,} tests pass x3"),
        ("Feature tasks, not bug fixes", f"{NB} blueprints, {N} tasks; features absent from 8.5.1 and main"),
        (">= 5 distinct tasks", f"{NF} families; every variant pair differs in >= 2 rule axes; docs/DIVERSITY.md"),
        ("Harbor 0.25 structure", "all 5 parts per task; harbor lint --select ALL: 0 findings"),
        ("nop 0.0 / oracle 1.0", f"{CI}; local test.sh run {N}/{N}"),
        ("Mutation testing", f"{killed}/{total} mutants killed ({SCORE}); survivors listed per task"),
        ("Runnable code + docs", "github.com/Shine-5705/repomint - README, samples/, logs/")]
tbl = s.shapes.add_table(len(rows), 2, Inches(0.4), Inches(1.5), Inches(9.2), Inches(3.75)).table
tbl.columns[0].width, tbl.columns[1].width = Inches(2.7), Inches(6.5)
for r, row in enumerate(rows):
    for c, val in enumerate(row):
        cell = tbl.cell(r, c)
        cell.text = val
        p = cell.text_frame.paragraphs[0]
        p.runs[0].font.size, p.runs[0].font.name = Pt(10.5), BODY
        p.runs[0].font.bold = r == 0 or c == 0
        p.runs[0].font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF) if r == 0 else INK
        cell.fill.solid(); cell.fill.fore_color.rgb = BLUE if r == 0 else (LIGHT if r % 2 else RGBColor(0xFF, 0xFF, 0xFF))

prs.save(sys.argv[2])
print("saved", sys.argv[2])
