"""Generate the README diagrams as plain SVG files in docs/images/.

Run:  python scripts/make_diagrams.py
No dependencies. Every figure uses the Workbench palette (beige and green).
"""
from __future__ import annotations

from pathlib import Path
from xml.sax.saxutils import escape

OUT = Path(__file__).resolve().parent.parent / "docs" / "images"

BG = "#F4EFE4"
SURFACE = "#FBF8F1"
LINE = "#D9D0BD"
INK = "#1F2A22"
MUTED = "#6B6A5E"
GREEN = "#3E6B4C"
GREEN_SOFT = "#E2EAD9"
RED = "#A4482F"
RED_SOFT = "#F2DED6"
AMBER = "#8C6420"
AMBER_SOFT = "#F1E6CF"

SANS = "Inter, 'Helvetica Neue', Helvetica, Arial, sans-serif"
SERIF = "Georgia, 'Times New Roman', serif"
MONO = "Menlo, Consolas, 'Courier New', monospace"


class Svg:
    def __init__(self, w: int, h: int, title: str, subtitle: str = ""):
        self.w, self.h = w, h
        self.parts: list[str] = [
            f'<rect x="0" y="0" width="{w}" height="{h}" rx="18" fill="{BG}"/>',
        ]
        self.text(40, 52, title, size=24, family=SERIF, color=INK)
        if subtitle:
            self.text(40, 80, subtitle, size=14, color=MUTED)

    def text(self, x, y, s, size=14, color=INK, weight=400, family=SANS,
             anchor="start", spacing=0.0):
        ls = f' letter-spacing="{spacing}"' if spacing else ""
        self.parts.append(
            f'<text x="{x}" y="{y}" font-family="{family}" font-size="{size}" '
            f'font-weight="{weight}" fill="{color}" text-anchor="{anchor}"{ls}>'
            f"{escape(s)}</text>")

    def lines(self, x, y, rows, size=13, color=MUTED, gap=19, **kw):
        for i, r in enumerate(rows):
            self.text(x, y + i * gap, r, size=size, color=color, **kw)

    def box(self, x, y, w, h, fill=SURFACE, stroke=LINE, r=10, dash=False, sw=1.2):
        d = ' stroke-dasharray="5 4"' if dash else ""
        self.parts.append(
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" '
            f'fill="{fill}" stroke="{stroke}" stroke-width="{sw}"{d}/>')

    def label(self, x, y, s, color=GREEN):
        self.text(x, y, s.upper(), size=11, color=color, weight=600, spacing=1.2)

    def pill(self, x, y, s, fg=GREEN, bg=GREEN_SOFT, w=None):
        w = w or int(len(s) * 7.2 + 20)
        self.parts.append(f'<rect x="{x}" y="{y}" width="{w}" height="22" rx="11" fill="{bg}"/>')
        self.text(x + w / 2, y + 15, s, size=11.5, color=fg, weight=600, anchor="middle")
        return w

    def arrow(self, x1, y1, x2, y2, color=GREEN, dash=False, sw=1.6):
        d = ' stroke-dasharray="5 4"' if dash else ""
        self.parts.append(
            f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{color}" '
            f'stroke-width="{sw}"{d} marker-end="url(#ah{color[1:]})"/>')

    def path(self, d, color=GREEN, dash=False, sw=1.6, arrow=True):
        da = ' stroke-dasharray="5 4"' if dash else ""
        me = f' marker-end="url(#ah{color[1:]})"' if arrow else ""
        self.parts.append(f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{sw}"{da}{me}/>')

    def save(self, name: str):
        markers = "".join(
            f'<marker id="ah{c[1:]}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" '
            f'markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="{c}"/></marker>'
            for c in (GREEN, MUTED, RED, AMBER, LINE))
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}" height="{self.h}" '
               f'viewBox="0 0 {self.w} {self.h}"><defs>{markers}</defs>'
               + "".join(self.parts) + "</svg>\n")
        OUT.mkdir(parents=True, exist_ok=True)
        (OUT / name).write_text(svg)


# ---------------------------------------------------------------- 1. architecture
def architecture():
    W, H = 1280, 700
    s = Svg(W, H, "Architecture",
            "From a pinned repository to a Harbor task whose hidden tests have been attacked first.")

    # input
    s.box(40, 120, 1200, 54, fill=SURFACE)
    s.label(60, 143, "Input")
    s.text(60, 163, "Target repository at a pinned commit", size=15, weight=600)
    s.text(420, 163, "pallets/click 8.5.1  ·  cf19179e", size=13.5, color=MUTED, family=MONO)
    s.text(1220, 163, "read-only, never modified", size=13, color=MUTED, anchor="end")

    cols = [
        ("1", "Repository intelligence", [
            ("Intake", "compatibility check"),
            ("Profile and census", "3 Docker runs, flaky detection"),
            ("Feature discovery", "candidates cited to source"),
            ("Human approval", "team picks the features"),
        ], "intake · profile · intel · discover"),
        ("2", "Independent construction", [
            ("Contract", "numbered requirements R1..Rn"),
            ("Reference builder", "writes the solution patch"),
            ("Test builder", "writes hidden tests, R-tagged"),
            ("Isolation", "builders never see each other"),
        ], "contract · specfactory · roles"),
        ("3", "Adversarial validation", [
            ("Wrong twins", "one requirement broken each"),
            ("Mutation testing", "automated code mutants"),
            ("Regression guards", "existing suite must still pass"),
            ("Attribution", "which test caught which twin"),
        ], "twingen · mutate · attribution"),
        ("4", "Harbor and certification", [
            ("Task package", "instruction, tests, Dockerfile"),
            ("Oracle and nop", "must score 1.0 and 0.0"),
            ("Evaluated agents", "real coding-agent runs"),
            ("Quality certificate", "8 gates, open risks listed"),
        ], "package · harborx · certify"),
    ]
    cw, gap, top = 282, 24, 210
    for i, (num, title, steps, mods) in enumerate(cols):
        x = 40 + i * (cw + gap)
        s.box(x, top, cw, 400, fill=SURFACE)
        s.parts.append(f'<circle cx="{x + 30}" cy="{top + 32}" r="14" fill="{GREEN}"/>')
        s.text(x + 30, top + 37, num, size=13, color="#FFFFFF", weight=700, anchor="middle")
        s.text(x + 54, top + 38, title, size=15.5, weight=600)
        for j, (a, b) in enumerate(steps):
            y = top + 64 + j * 74
            hl = (i == 0 and j == 3)
            s.box(x + 16, y, cw - 32, 58, fill=AMBER_SOFT if hl else BG,
                  stroke=AMBER if hl else LINE)
            s.text(x + 32, y + 25, a, size=14, weight=600, color=AMBER if hl else INK)
            s.text(x + 32, y + 44, b, size=12.5, color=MUTED)
            if j < 3:
                s.arrow(x + cw / 2, y + 58, x + cw / 2, y + 72, color=MUTED, sw=1.3)
        s.text(x + 16, top + 382, mods, size=11.5, color=MUTED, family=MONO)
        if i < 3:
            s.arrow(x + cw, top + 200, x + cw + gap - 2, top + 200)
        s.arrow(x + cw / 2, 174, x + cw / 2, top - 2, color=LINE if i else GREEN, sw=1.4)

    # bottom rails
    s.box(40, 628, 590, 48, fill=GREEN_SOFT, stroke=GREEN_SOFT)
    s.text(60, 657, "Hashed evidence", size=14, weight=600, color=GREEN)
    s.text(196, 657, "every run, log and grade kept with a SHA-256 manifest", size=13, color=INK)
    s.box(650, 628, 590, 48, fill=SURFACE)
    s.text(670, 657, "Model runtime", size=14, weight=600)
    s.text(790, 657, "offline replay or local Ollama, budget ledger, $0 spent", size=13, color=MUTED)
    for x in (181, 487, 793, 1099):
        s.parts.append(f'<line x1="{x}" y1="610" x2="{x}" y2="626" stroke="{LINE}" stroke-width="1.3" stroke-dasharray="3 3"/>')
    s.save("architecture.svg")


# ------------------------------------------------------ 2. adversarial validation
def validation():
    W, H = 1280, 640
    s = Svg(W, H, "How the hidden tests are attacked",
            "Each candidate runs against the same hidden tests. The tests are trusted only if every row lands as expected.")
    # header
    xs = [40, 400, 640, 880]
    heads = ["Candidate implementation", "Runs against", "Expected", "Observed on 5 Click tasks"]
    for x, h in zip(xs, heads):
        s.label(x + 4, 128, h, color=MUTED)
    rows = [
        ("Reference solution", "the contract implemented correctly", "every test passes", "pass", "1.0 reward on all 5 tasks"),
        ("Unchanged repository", "the code before the feature (nop)", "feature tests fail", "fail", "0.0 reward on all 5 tasks"),
        ("Wrong twins", "near misses, one requirement broken", "caught, by the right test", "fail", "55 of 55 caught, 45 by the targeted requirement"),
        ("Code mutants", "automated edits to the reference", "killed", "fail", "110 of 111 killed"),
        ("Reference, regression run", "with the repository's own suite", "old tests still pass", "pass", "2,434 stable tests, 0 flaky"),
    ]
    y0, rh = 146, 84
    # hidden tests column (shared)
    s.box(400, y0, 200, rh * 5 - 14, fill=GREEN_SOFT, stroke=GREEN_SOFT)
    s.text(500, y0 + 150, "Hidden tests", size=17, weight=600, color=GREEN, anchor="middle", family=SERIF)
    s.lines(500, y0 + 176, ["feature tests tagged by", "requirement: test_r1_* ...", "", "plus the existing suite", "as regression guards"], size=12.5,
            color=GREEN, anchor="middle")
    for i, (a, b, exp, kind, obs) in enumerate(rows):
        y = y0 + i * rh
        s.box(40, y, 330, rh - 14, fill=SURFACE)
        s.text(60, y + 30, a, size=15, weight=600)
        s.text(60, y + 51, b, size=12.5, color=MUTED)
        s.arrow(370, y + (rh - 14) / 2, 398, y + (rh - 14) / 2)
        s.arrow(600, y + (rh - 14) / 2, 638, y + (rh - 14) / 2)
        fg, bg = (GREEN, GREEN_SOFT) if kind == "pass" else (RED, RED_SOFT)
        s.box(640, y, 210, rh - 14, fill=bg, stroke=bg)
        s.text(745, y + 32, "PASS" if kind == "pass" else "FAIL", size=12, weight=700, color=fg,
               anchor="middle", spacing=1.5)
        s.text(745, y + 51, exp, size=12.5, color=fg, anchor="middle")
        s.arrow(850, y + (rh - 14) / 2, 878, y + (rh - 14) / 2, color=MUTED, sw=1.3)
        s.box(880, y, 360, rh - 14, fill=SURFACE)
        s.text(900, y + 41, obs, size=13.5, color=INK)
    s.text(40, 606, "A twin that passes means a requirement has no real test. The task goes back for repair instead of shipping.",
           size=13, color=MUTED)
    s.save("validation-workflow.svg")


# ------------------------------------------------------------- 3. certification
def certification():
    W, H = 1280, 560
    s = Svg(W, H, "Certification",
            "Eight gates feed one decision. The weakest gate decides, and every reason is written into the certificate.")
    gates = [
        ("reference_passes", "reference scores 1.0"),
        ("base_fails", "unchanged repo scores 0.0"),
        ("holdout_integrity", "sealed tests unchanged"),
        ("holdout_adequacy", "twins caught and attributed"),
        ("package_leak_scan", "no answers in the package"),
        ("regression_trust", "guard results can't be forged"),
        ("policy_review", "policy approved by the team"),
        ("review_independence", "a different human reviews"),
    ]
    gw, gh = 300, 66
    for i, (n, d) in enumerate(gates):
        x = 40 + (i % 2) * (gw + 16)
        y = 118 + (i // 2) * (gh + 14)
        s.box(x, y, gw, gh, fill=SURFACE)
        s.text(x + 18, y + 28, n, size=13.5, weight=600, family=MONO)
        s.text(x + 18, y + 49, d, size=12.5, color=MUTED)
    # bracket and arrow
    s.path(f"M 656 151 C 700 151 700 270 740 270", color=LINE, arrow=False)
    s.path(f"M 656 389 C 700 389 700 270 740 270", color=LINE, arrow=False)
    s.arrow(740, 270, 778, 270)
    s.box(780, 196, 210, 148, fill=GREEN_SOFT, stroke=GREEN_SOFT)
    s.text(885, 238, "Decision rule", size=16, weight=600, color=GREEN, anchor="middle", family=SERIF)
    s.lines(885, 266, ["weakest result wins", "FAIL > NOT RUN > WEAK", "> CERTIFIED"], size=12.5,
            color=GREEN, anchor="middle")
    outs = [("CERTIFIED", "every gate passes", GREEN, GREEN_SOFT),
            ("PROVISIONAL", "a gate is weak, reasons listed", AMBER, AMBER_SOFT),
            ("NOT CERTIFIED", "a gate fails", RED, RED_SOFT)]
    for i, (t, d, fg, bg) in enumerate(outs):
        y = 160 + i * 74
        s.arrow(990, 270, 1028, y + 29, color=MUTED, sw=1.3)
        s.box(1030, y, 210, 58, fill=bg, stroke=bg)
        s.text(1048, y + 25, t, size=12.5, weight=700, color=fg, spacing=1.2)
        s.text(1048, y + 44, d, size=12.5, color=fg)
    s.box(40, 448, 1200, 74, fill=AMBER_SOFT, stroke=AMBER_SOFT)
    s.text(60, 478, "Where the Click tasks stand", size=14, weight=600, color=AMBER)
    s.text(60, 501, "Provisional. Regression results are observed inside the candidate's own container (risk R-A), "
           "so regression_trust stays weak until an independent verifier runs them.", size=13, color=INK)
    s.save("certification.svg")


# ------------------------------------------------------------ 4. live prototype
def live_prototype():
    W, H = 1280, 560
    s = Svg(W, H, "Live prototype",
            "A static site on Hugging Face. Python and pytest run inside the visitor's browser, so there is no server to call.")
    # build column
    s.label(44, 128, "Build", color=MUTED)
    s.box(40, 140, 300, 220, fill=SURFACE)
    s.text(60, 172, "scripts/build_static.py", size=14, weight=600, family=MONO)
    s.lines(60, 202, ["Workbench templates", "evidence and certificates",
                      "task contracts and twins", "Click source at cf19179e",
                      "hidden tests per task"], size=13, gap=24)
    s.arrow(340, 250, 398, 250)
    # artifacts
    s.label(404, 128, "Static site", color=MUTED)
    s.box(400, 140, 260, 220, fill=SURFACE)
    for i, (f, d) in enumerate([("*.html", "five pages, pre-rendered"),
                                ("bundle.json", "sources, tests, twins"),
                                ("lab_browser.py", "test runner"),
                                ("lab-engine.js", "loads Pyodide")]):
        y = 172 + i * 46
        s.text(420, y, f, size=13.5, weight=600, family=MONO)
        s.text(420, y + 19, d, size=12.5, color=MUTED)
    s.arrow(660, 250, 718, 250)
    # hosting
    s.label(724, 128, "Hosting", color=MUTED)
    s.box(720, 140, 180, 220, fill=GREEN_SOFT, stroke=GREEN_SOFT)
    s.text(810, 236, "Hugging Face", size=15, weight=600, color=GREEN, anchor="middle")
    s.text(810, 258, "static Space", size=15, weight=600, color=GREEN, anchor="middle")
    s.text(810, 284, "free tier", size=12.5, color=GREEN, anchor="middle")
    s.arrow(900, 250, 958, 250)
    # browser
    s.label(964, 128, "Visitor's browser", color=MUTED)
    s.box(960, 140, 280, 380, fill=SURFACE)
    steps = [("Load runtime", "Pyodide, Python 3.12, pytest 8.3.3"),
             ("Assemble repository", "Click source plus the task's tests"),
             ("Apply implementation", "reference, unchanged or a twin"),
             ("Run hidden tests", "pytest in process, about 0.3 s"),
             ("Show verdict", "per-requirement results")]
    for i, (a, b) in enumerate(steps):
        y = 156 + i * 72
        s.box(976, y, 248, 56, fill=BG)
        s.text(992, y + 24, a, size=13.5, weight=600)
        s.text(992, y + 42, b, size=12, color=MUTED)
        if i < 4:
            s.arrow(1100, y + 56, 1100, y + 70, color=MUTED, sw=1.3)
    # docker alternative
    s.label(44, 404, "Alternative", color=MUTED)
    s.box(40, 416, 860, 104, fill=SURFACE, dash=True)
    s.text(60, 450, "Docker image", size=14, weight=600)
    s.text(60, 474, "FastAPI Workbench on port 7860. The same pages, with the Live Lab running", size=13, color=MUTED)
    s.text(60, 494, "pytest as a sandboxed subprocess on the server: temporary copy, 90 s timeout, 2 runs at a time.",
           size=13, color=MUTED)
    s.save("live-prototype.svg")


# --------------------------------------------------------------- 5. task package
def task_package():
    W, H = 1280, 470
    s = Svg(W, H, "Harbor task package and execution",
            "Each task is a self-contained Harbor directory. Harbor runs any agent inside it and grades the result.")
    s.box(40, 112, 500, 320, fill=SURFACE)
    s.text(60, 144, "click-choice-prefix/", size=14, weight=600, family=MONO)
    tree = [("instruction.md", "what the agent is asked to build"),
            ("task.toml", "metadata, timeouts"),
            ("environment/Dockerfile", "Click at the pinned commit"),
            ("solution/solve.sh", "applies the reference patch"),
            ("tests/test.sh", "entry point for grading"),
            ("tests/feature/", "hidden tests, R-tagged"),
            ("tests/pass_to_pass.json", "regression guards")]
    for i, (f, d) in enumerate(tree):
        y = 178 + i * 35
        s.text(76, y, f, size=13, family=MONO)
        s.text(306, y, d, size=12, color=MUTED)
    s.arrow(540, 272, 578, 272)
    s.box(580, 200, 170, 144, fill=GREEN_SOFT, stroke=GREEN_SOFT)
    s.text(665, 258, "harbor run", size=17, weight=600, color=GREEN, anchor="middle", family=MONO)
    s.text(665, 284, "Harbor 0.25", size=13, color=GREEN, anchor="middle")
    agents = [("oracle agent", "runs solve.sh", "reward 1.0", GREEN, GREEN_SOFT),
              ("nop agent", "changes nothing", "reward 0.0", RED, RED_SOFT),
              ("evaluated agent", "a real coding model", "graded per test", AMBER, AMBER_SOFT)]
    for i, (a, b, r, fg, bg) in enumerate(agents):
        y = 128 + i * 104
        s.arrow(750, 272, 798, y + 42, color=MUTED, sw=1.3)
        s.box(800, y, 440, 84, fill=SURFACE)
        s.text(820, y + 34, a, size=14.5, weight=600)
        s.text(820, y + 56, b, size=12.5, color=MUTED)
        s.pill(1100, y + 30, r, fg=fg, bg=bg, w=120)
    s.save("task-package.svg")


if __name__ == "__main__":
    architecture()
    validation()
    certification()
    live_prototype()
    task_package()
    print("wrote", sorted(p.name for p in OUT.glob("*.svg")))
