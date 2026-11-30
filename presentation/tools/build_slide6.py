"""Build slide 6 (Wireframes: Crucible Workbench) of the Crucible deck.

Reads the deck carrying the approved slides 2-5 and replaces only ppt/slides/slide6.xml.
Every interface element is an editable shape or text box. Data shown comes from real
Crucible evidence (click Phase F; depquota fixture certificate, Phase C).
Usage: python build_slide6.py <in.pptx> <out.pptx>
"""

import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import build_slide2 as b2  # noqa: E402
from build_slide2 import (  # noqa: E402
    BLUE, BODY, BOLD, CELL_TEXT, INK, L, MUTED, ORANGE, ORANGE_TEXT, PANEL, R, REG, RULE, SEMI,
    WHITE, para, path_shape, run, shape, text,
)
from build_slide5 import conn, label  # noqa: E402

b2._id[0] = 700

CARD = "F7F8FA"
LINE = "DADDE3"
SEL = "EEF4FB"
LIGHT_BLUE = "86B9E8"
MONO = "Menlo"

TAGS = {  # status tag: (text colour, fill)
    "PASS": (BLUE, "E6F0FA"),
    "WEAK": (ORANGE_TEXT, "FCEFE2"),
    "NOT RUN": (MUTED, "EEEFF2"),
    "NOT_RUN": (MUTED, "EEEFF2"),
    "FIXTURE": (ORANGE_TEXT, "FCEFE2"),
}


def shadowed(xml):
    sh = ('<a:effectLst><a:outerShdw blurRad="76200" dist="19050" dir="5400000" algn="t" rotWithShape="0">'
          '<a:srgbClr val="0F1016"><a:alpha val="9000"/></a:srgbClr></a:outerShdw></a:effectLst>')
    return xml.replace("</a:ln></p:spPr>", "</a:ln>" + sh + "</p:spPr>", 1)


def t1(name, x, y, w, h, runs, align="l", anchor="ctr"):
    return text(name, x, y, w, h, [para(runs, align=align)], anchor=anchor)


def tag(s, name, x, y, t, size=6, w=None, h=0.15, align="l"):
    col, fill = TAGS.get(t, (MUTED, "EEEFF2"))
    w = w or 0.1 + len(t) * size * 0.0085
    if align == "r":
        x -= w
    s.append(shape(f"{name} tag", x, y, w, h, fill=fill, radius=0.03))
    s.append(label(f"{name} tag text", x, y, w, h, t, size, col, SEMI, align="ctr"))
    return w


def check(name, x, y, d, color=WHITE):
    return path_shape(name, x, y, d, d, 24, 24, [("M", 6.5, 12.5), ("L", 10.5, 16.5), ("L", 17.5, 8)], color, lw=1.1)


def window(s, n, x, y, w, h, num, title, meta):
    s.append(shadowed(shape(f"{n} window", x, y, w, h, fill=WHITE, line=LINE, lw=0.75, radius=0.06)))
    s.append(shape(f"{n} title rule", x, y + 0.28, w, 0.0001, line=RULE, lw=0.75))
    s.append(shape(f"{n} badge", x + 0.1, y + 0.055, 0.17, 0.17, fill=BLUE, geom="ellipse"))
    s.append(label(f"{n} badge num", x + 0.1, y + 0.055, 0.17, 0.17, num, 7.5, WHITE, SEMI, align="ctr"))
    s.append(label(f"{n} title", x + 0.34, y, w * 0.55, 0.28, title, 8.5, INK, SEMI))
    s.append(label(f"{n} meta", x + w * 0.45, y, w * 0.55 - 0.12, 0.28, meta, 7, MUTED, align="r"))


def build_shapes() -> list[str]:
    s: list[str] = []

    # ----- header -----
    s.append(shape("Title accent", L, 0.865, 0.26, 0.04, fill=("grad", BLUE, ORANGE)))
    s.append(t1("Title", L + 0.36, 0.79, 5.0, 0.2,
                [run("Wireframes of the proposed solution", 10, BLUE, SEMI, spc=150, caps=True)]))
    s.append(shape("Proposal tag", R - 2.9, 0.78, 2.9, 0.22, line=ORANGE, lw=0.75, radius=0.05))
    s.append(label("Proposal tag text", R - 2.9, 0.78, 2.9, 0.22,
                   "PROPOSED INTERFACE · POPULATED WITH REAL CRUCIBLE DATA", 7, ORANGE_TEXT, SEMI, align="ctr"))
    s.append(t1("Headline", L, 1.02, R - L, 0.4, [
        run("One workspace. ", 21, INK, BOLD, bold=True, spc=-30),
        run("Complete control", 21, ORANGE, BOLD, bold=True, spc=-30),
        run(" over the coding-task lifecycle.", 21, INK, BOLD, bold=True, spc=-30),
    ]))
    s.append(label("Supporting line", L, 1.44, R - L, 0.22,
                   "Trigger generation, inspect task packages, challenge test quality and explore Harbor "
                   "evaluation results.", 10, BODY))

    # ===== 1 Workbench =====
    x0, y0, w0, h0 = L, 1.8, 5.12, 2.9
    window(s, "WB", x0, y0, w0, h0, "1", "Crucible Workbench", "pallets/click  ›  Overview")
    sb_w = 1.1
    s.append(shape("WB sidebar", x0 + 0.01, y0 + 0.285, sb_w, h0 - 0.3, fill=CARD))
    s.append(shape("WB sidebar rule", x0 + sb_w, y0 + 0.285, 0.0001, h0 - 0.29, line=RULE, lw=0.75))
    sx = x0 + 0.12
    s.append(label("WB repo label", sx, y0 + 0.38, 0.9, 0.14, "REPOSITORY", 6, MUTED, SEMI))
    s.append(shape("WB repo select", sx, y0 + 0.54, sb_w - 0.22, 0.26, fill=WHITE, line=LINE, radius=0.04))
    s.append(label("WB repo name", sx + 0.08, y0 + 0.54, 0.7, 0.26, "pallets/click", 8, INK, SEMI))
    s.append(path_shape("WB repo caret", sx + sb_w - 0.38, y0 + 0.63, 0.1, 0.08, 10, 8,
                        [("M", 1, 2), ("L", 5, 6), ("L", 9, 2)], MUTED, lw=1.0))
    s.append(label("WB repo commit", sx, y0 + 0.84, 0.95, 0.15, "8.5.1 · cf19179e", 6.5, MUTED, MONO))
    nav = [("Overview", None), ("Discovery", None), ("Tasks", "5"), ("Harbor runs", None), ("Certificates", None)]
    ny = y0 + 1.1
    for k, (t, cnt) in enumerate(nav):
        yy = ny + k * 0.24
        if k == 0:
            s.append(shape("WB nav active", x0 + 0.06, yy, sb_w - 0.12, 0.21, fill=SEL, radius=0.03))
            s.append(shape("WB nav bar", x0 + 0.06, yy + 0.03, 0.025, 0.15, fill=BLUE))
        s.append(label(f"WB nav {t}", sx + 0.04, yy, 0.8, 0.21, t, 7.5, BLUE if k == 0 else BODY,
                       SEMI if k == 0 else REG))
        if cnt:
            s.append(label(f"WB nav {t} count", x0 + sb_w - 0.36, yy, 0.22, 0.21, cnt, 7, MUTED, align="r"))

    s.append(shape("WB run button", sx, y0 + h0 - 0.42, sb_w - 0.22, 0.26, fill=BLUE, radius=0.04))
    s.append(path_shape("WB run icon", sx + 0.1, y0 + h0 - 0.355, 0.12, 0.13, 12, 13,
                        [("M", 1, 0.5), ("L", 11, 6.5), ("L", 1, 12.5), ("Z",)], None, fill=WHITE))
    s.append(label("WB run text", sx + 0.27, y0 + h0 - 0.42, 0.6, 0.26, "Run pipeline", 7.5, WHITE, SEMI))
    m0, m1 = x0 + sb_w + 0.14, x0 + w0 - 0.14
    mw = m1 - m0
    # profile strip
    py, ph = y0 + 0.38, 0.32
    s.append(shape("WB profile", m0, py, mw, ph, fill=WHITE, line=LINE, radius=0.04))
    cells = [("LANGUAGE", "Python", None), ("STABLE TESTS", "2,434", None), ("FLAKY", "0", None),
             ("INTAKE", "16 checks pass", "WARN 1")]
    cws = [0.72, 0.82, 0.5, mw - 2.04]
    cx = m0
    for k, ((lab, val, extra), cw) in enumerate(zip(cells, cws)):
        if k:
            s.append(shape(f"WB profile div {k}", cx, py + 0.06, 0.0001, ph - 0.12, line=RULE, lw=0.75))
        s.append(label(f"WB profile {lab}", cx + 0.1, py + 0.03, cw - 0.12, 0.12, lab, 5.5, MUTED, SEMI))
        s.append(label(f"WB profile {lab} value", cx + 0.1, py + 0.15, cw - 0.12, 0.15, val, 8, INK, SEMI))
        if extra:
            s.append(label(f"WB profile {lab} extra", cx + 0.98, py + 0.15, 0.6, 0.15, "1 warning", 7,
                           ORANGE_TEXT, SEMI))
        cx += cw

    # pipeline stepper
    sy = y0 + 0.78
    s.append(label("WB pipeline label", m0, sy, 0.7, 0.14, "PIPELINE", 6, MUTED, SEMI))
    s.append(label("WB pipeline task", m0, sy + 0.14, 0.75, 0.16, "M3 · choice prefix", 6.5, INK, SEMI))
    steps = ["Profile", "Contract", "Package", "Verify", "Twins", "Mutants", "Harbor", "Certify"]
    st0, st1 = m0 + 0.86, m1 - 0.12
    gapx = (st1 - st0) / (len(steps) - 1)
    d = 0.15
    s.append(shape("WB pipeline track", st0, sy + 0.075 + d / 2 - 0.004, gapx * 6, 0.008, fill=BLUE))
    s.append(shape("WB pipeline track rest", st0 + gapx * 6, sy + 0.075 + d / 2 - 0.004, gapx, 0.008, fill=RULE))
    for k, t in enumerate(steps):
        cxk = st0 + k * gapx
        done = k < 7
        s.append(shape(f"WB step {t}", cxk - d / 2, sy + 0.075, d, d, fill=BLUE if done else WHITE,
                       line=None if done else "B8BCC6", lw=1.0, geom="ellipse"))
        if done:
            s.append(check(f"WB step {t} check", cxk - d / 2, sy + 0.075, d))
        s.append(label(f"WB step {t} label", cxk - 0.3, sy + 0.24, 0.6, 0.12, t, 6.5,
                       BODY if done else MUTED, align="ctr"))
    s.append(label("WB step certify note", st1 - 0.3, sy + 0.35, 0.6, 0.11, "not run", 6, ORANGE_TEXT, SEMI,
                   align="ctr"))

    # tasks table
    ty = y0 + 1.27
    cols = [("TASK", 1.3), ("F2P TESTS", 0.42), ("TWINS ATTR.", 0.56), ("MUTATION", 0.5), ("ORACLE / NOP", 0.52),
            ("CERTIFICATE", mw - 3.3)]
    s.append(shape("WB table head rule", m0, ty + 0.17, mw, 0.0001, line=RULE, lw=0.75))
    xs, cx = [], m0
    for t, cw in cols:
        xs.append(cx)
        s.append(label(f"WB th {t}", cx + 0.04, ty, cw, 0.17, t, 5.5, MUTED, SEMI))
        cx += cw
    rows = [("M1", "click-response-files", "23", "10 / 11", "0.97"),
            ("M2", "click-duration-type", "23", "10 / 11", "1.00"),
            ("M3", "click-choice-prefix", "18", "8 / 11", "1.00"),
            ("M4", "click-option-conflicts", "19", "7 / 11", "1.00"),
            ("M6", "click-sensitive-options", "15", "10 / 11", "1.00")]
    rh = 0.17
    for k, (fid, tid, f2p, tw, ms) in enumerate(rows):
        yy = ty + 0.18 + k * rh
        sel = fid == "M3"
        if sel:
            s.append(shape("WB row M3 selected", m0, yy, mw, rh, fill=SEL))
            s.append(shape("WB row M3 bar", m0, yy, 0.025, rh, fill=BLUE))
        else:
            s.append(shape(f"WB row {fid} rule", m0, yy + rh, mw, 0.0001, line="EEEFF2", lw=0.5))
        s.append(t1(f"WB row {fid} task", xs[0] + 0.07, yy, cols[0][1], rh,
                    [run(fid + "  ", 7, INK, SEMI), run(tid, 7, BLUE if sel else BODY, MONO if False else REG)]))
        for j, v in ((1, f2p), (2, tw), (3, ms), (4, "1.0 / 0.0")):
            s.append(label(f"WB row {fid} c{j}", xs[j] + 0.04, yy, cols[j][1], rh, v, 7, BODY))
        tag(s, f"WB row {fid} cert", xs[5] + 0.04, yy + 0.01, "NOT RUN", size=5.5, h=0.15)

    # bottom panels
    by, bh = y0 + 2.3, 0.5
    bw = (mw - 0.12) / 2
    for k, (ttl, lines) in enumerate([
        ("FEATURE OPPORTUNITIES", [("Detectors D1–D5", "0 candidates"), ("Manual fallback", "5 approved · owner")]),
        ("RECENT EXECUTIONS", [("harbor run · M3 oracle", "1.0 · 13.0 s"), ("gemma4:e2b · M3 agent", "0.0")]),
    ]):
        bx = m0 + k * (bw + 0.12)
        s.append(shape(f"WB panel {k}", bx, by, bw, bh, fill=CARD, line=LINE, radius=0.04))
        s.append(label(f"WB panel {k} title", bx + 0.1, by + 0.04, bw - 0.2, 0.13, ttl, 5.5, MUTED, SEMI))
        for j, (a, b) in enumerate(lines):
            yy = by + 0.18 + j * 0.15
            s.append(label(f"WB panel {k} line {j}", bx + 0.1, yy, bw - 0.2, 0.15, a, 7, BODY))
            s.append(label(f"WB panel {k} value {j}", bx + 0.1, yy, bw - 0.2, 0.15, b, 7, INK, SEMI, align="r"))

    # ===== 2 Task inspector =====
    x1, y1, w1, h1 = 5.77, 1.8, R - 5.77, 1.72
    window(s, "TI", x1, y1, w1, h1, "2", "Task inspector", "click-choice-prefix · M3")
    ix, iw = x1 + 0.12, w1 - 0.24
    s.append(label("TI feature", ix, y1 + 0.34, iw, 0.16, "Unique-prefix matching for click.Choice (allow_prefix)",
                   8, INK, SEMI))
    s.append(t1("TI meta", ix, y1 + 0.5, iw, 0.14, [
        run("reference ", 6.5, MUTED), run("src/click/types.py", 6.5, BODY, MONO),
        run("   hidden tests ", 6.5, MUTED), run("18 F2P + 2,434 P2P", 6.5, BODY, SEMI),
        run("   base ", 6.5, MUTED), run("0.0", 6.5, BODY, SEMI),
        run("  ref ", 6.5, MUTED), run("1.0", 6.5, BODY, SEMI),
    ]))
    ty = y1 + 0.7
    tcols = [("REQ", 0.3), ("ACCEPTANCE CRITERION", 1.72), ("TESTS", 0.36), ("DISCOVERY", 0.6), ("HOLDOUT", iw - 2.98)]
    s.append(shape("TI head rule", ix, ty + 0.16, iw, 0.0001, line=RULE, lw=0.75))
    txs, cx = [], ix
    for t, cw in tcols:
        txs.append(cx)
        s.append(label(f"TI th {t}", cx, ty, cw, 0.16, t, 5.5, MUTED, SEMI))
        cx += cw
    reqs = [("R1", "Unique prefix returns the original choice", "7", [("1", "attr")], [("1", "coll")]),
            ("R2", "Exact match beats prefix matches", "2", [("1", "attr")], [("1", "attr")]),
            ("R3", "Ambiguous prefix fails with exact error", "5", [("3", "attr")], [("1", "attr")]),
            ("R4", "Off by default; help output unchanged", "4", [("1", "coll")], [("1", "attr"), ("1", "coll")])]
    for k, (rid, crit, nt, disc, hold) in enumerate(reqs):
        yy = ty + 0.17 + k * 0.165
        if k < 3:
            s.append(shape(f"TI row {rid} rule", ix, yy + 0.165, iw, 0.0001, line="EEEFF2", lw=0.5))
        s.append(label(f"TI {rid}", txs[0], yy, 0.3, 0.165, rid, 7, BLUE, SEMI))
        s.append(label(f"TI {rid} crit", txs[1], yy, tcols[1][1] - 0.05, 0.165, crit, 7, BODY))
        s.append(label(f"TI {rid} tests", txs[2], yy, 0.36, 0.165, nt, 7, INK, SEMI))
        for j, items in ((3, disc), (4, hold)):
            rr = []
            for q, (cnt, kind) in enumerate(items):
                if q:
                    rr.append(run(" · ", 7, MUTED))
                rr.append(run(f"{cnt} {kind}.", 7, BLUE if kind == "attr" else MUTED, SEMI if kind == "attr" else REG))
            s.append(t1(f"TI {rid} c{j}", txs[j], yy, tcols[j][1], 0.165, rr))
    s.append(t1("TI footer", ix, y1 + h1 - 0.17, iw, 0.13, [
        run("Mutants 10/10 killed · 0 twins survived   ", 6, BODY, SEMI),
        run("attr. = only target tests fail · coll. = others fail too", 6, MUTED),
    ]))

    # ===== 3 Harbor evaluation & certificate =====
    x2, y2, w2, h2 = 5.77, 3.66, R - 5.77, 1.68
    window(s, "HB", x2, y2, w2, h2, "3", "Harbor evaluation & certificate", "trusted verifier")
    lx, lw_ = x2 + 0.12, 1.52
    rx = lx + lw_ + 0.2
    rw = x2 + w2 - 0.12 - rx
    s.append(shape("HB divider", rx - 0.1, y2 + 0.38, 0.0001, h2 - 0.48, line=RULE, lw=0.75))
    s.append(label("HB trials title", lx, y2 + 0.34, lw_, 0.14, "HARBOR TRIALS · M3", 5.5, MUTED, SEMI))
    trials = [("Oracle", "1.0", "PASS"), ("Nop", "0.0", "PASS"), ("Agent", "0.0", None)]
    for k, (a, rwd, st) in enumerate(trials):
        yy = y2 + 0.5 + k * 0.18
        s.append(label(f"HB trial {a}", lx, yy, 0.5, 0.16, a, 7, BODY))
        s.append(label(f"HB trial {a} reward", lx + 0.62, yy, 0.3, 0.16, rwd, 7, INK, SEMI, MONO))
        if st:
            tag(s, f"HB trial {a}", lx + lw_, yy + 0.01, st, size=5.5, h=0.14, align="r")
        else:
            s.append(label("HB agent model", lx + 0.86, yy, lw_ - 0.86, 0.16, "gemma4:e2b", 6.5, MUTED, MONO,
                           align="r"))
    s.append(label("HB agent detail", lx, y2 + 1.04, lw_, 0.14, "F2P 0/18 · P2P broken 0 · exit 0", 6.5,
                   BODY))
    s.append(label("HB artifacts title", lx, y2 + 1.22, lw_, 0.13, "COLLECTED ARTIFACTS", 5.5, MUTED, SEMI))
    s.append(text("HB artifacts", lx, y2 + 1.35, lw_, 0.24,
                  [para([run("trajectory.json · grading.json", 6, BODY, MONO)], ln=110),
                   para([run("trial_result.json", 6, BODY, MONO)], ln=110)]))

    s.append(label("HB cert title", rx, y2 + 0.34, rw - 0.7, 0.14, "CERTIFICATE · DEPQUOTA", 5.5, MUTED, SEMI))
    tag(s, "HB fixture", rx + rw, y2 + 0.335, "FIXTURE", size=5.5, h=0.14, align="r")
    s.append(label("HB status label", rx, y2 + 0.52, 0.42, 0.2, "Status", 7.5, INK, SEMI))
    tag(s, "HB status", rx + 0.42, y2 + 0.545, "NOT_RUN", size=6.5, h=0.17)
    s.append(label("HB gates count", rx, y2 + 0.74, rw, 0.14, "18 gates: 14 PASS · 3 WEAK · 1 NOT_RUN", 6.5,
                   BODY))
    s.append(label("HB why", rx, y2 + 0.92, rw, 0.13, "WHY NOT CERTIFIED", 5.5, ORANGE_TEXT, SEMI))
    blockers = [("regression_trust", "WEAK", "R-A open"), ("holdout_adequacy", "NOT_RUN", "3 < 5 valid"),
                ("review_independence", "WEAK", "no human reviewer")]
    for k, (g, st, why) in enumerate(blockers):
        yy = y2 + 1.06 + k * 0.15
        s.append(label(f"HB gate {g}", rx, yy, 1.0, 0.14, g, 6, INK, MONO))
        s.append(label(f"HB gate {g} why", rx + 1.0, yy, rw - 1.0, 0.14, why, 6, ORANGE_TEXT if st == "WEAK" else MUTED,
                       SEMI, align="r"))
    s.append(label("HB passed", rx, y2 + 1.52, rw, 0.12, "PASS: separate verifier · reward validity · regrade",
                   6, BLUE, SEMI))

    # ===== CLI strip =====
    cy, chh = 4.8, 0.54
    s.append(shape("CLI strip", L, cy, w0, chh, fill=PANEL, radius=0.05))
    s.append(label("CLI label", L + 0.14, cy + 0.06, 0.4, 0.14, "CLI", 7.5, LIGHT_BLUE, SEMI))
    s.append(label("CLI sub", L + 0.14, cy + 0.21, 0.5, 0.28, "same pipeline, scriptable", 6, CELL_TEXT, ln=95,
                   anchor="t"))
    cmds = [[("intake", "<repo>"), ("profile", "<repo> --baseline"), ("package", "--repo … --contract …")],
            [("harbor-check", "--task <task> …"), ("certify", "--task … --mutate …"),
             ("report", "--cert … --out …")]]
    for c, col in enumerate(cmds):
        for k, (sub, args) in enumerate(col):
            yy = cy + 0.07 + k * 0.135
            s.append(t1(f"CLI {sub}", L + 0.92 + c * 2.1, yy, 2.1, 0.13, [
                run("$ ", 6.5, "6B707C", MONO), run("crucible ", 6.5, WHITE, MONO),
                run(sub + " ", 6.5, LIGHT_BLUE, MONO), run(args, 6.5, CELL_TEXT, MONO)]))

    # ===== journey connectors =====
    row_y = y0 + 1.27 + 0.18 + 2 * 0.17 + 0.085
    jx = x0 + w0 + 0.1
    s.append(conn("Journey 1-2 a", m1, row_y, jx, row_y, BLUE, lw=1.25, head=False))
    s.append(conn("Journey 1-2 b", jx, row_y, jx, y1 + 1.2, BLUE, lw=1.25, head=False))
    s.append(conn("Journey 1-2 c", jx, y1 + 1.2, x1 - 0.02, y1 + 1.2, BLUE, lw=1.25))
    s.append(conn("Journey 2-3", x1 + w1 / 2, y1 + h1 + 0.01, x1 + w1 / 2, y2 - 0.01, BLUE, lw=1.25))
    return s


def main(src: str, out: str) -> None:
    tmp = Path(tempfile.mkdtemp())
    with zipfile.ZipFile(src) as z:
        z.extractall(tmp)
    slide = tmp / "ppt/slides/slide6.xml"
    xml = slide.read_text(encoding="utf-8")
    pic = re.search(r"<p:pic>.*?</p:pic>", xml, re.S).group(0)
    bar = next(m for m in re.findall(r"<p:sp>.*?</p:sp>", xml, re.S) if "gradFill" in m)
    head = xml[: xml.index("<p:pic>")]
    tail = xml[xml.index("</p:spTree>"):]
    slide.write_text(head + pic + bar + "".join(build_shapes()) + tail, encoding="utf-8")
    out_p = Path(out).resolve()
    if out_p.exists():
        out_p.unlink()
    subprocess.run(["zip", "-XrDyq", str(out_p), "."], cwd=tmp, check=True)
    shutil.rmtree(tmp)
    print("wrote", out_p)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
