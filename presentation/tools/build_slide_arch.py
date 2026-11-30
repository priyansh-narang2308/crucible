"""Build the architecture-diagram slide (template slide 7) of the Crucible deck.

Reads Crucible.pptx (approved slides 2-6) and replaces only ppt/slides/slide7.xml.
Component names map to real modules in crucible/src/crucible (shown in mono under each label).
Usage: python build_slide_arch.py <in.pptx> <out.pptx>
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
    BLUE, BODY, BOLD, CELL, CELL_TEXT, INK, L, MUTED, ORANGE, ORANGE_TEXT, PANEL, R, REG, RULE, SEMI,
    WHITE, para, path_shape, run, shape, text,
)
from build_slide5 import conn, label, lock, zone  # noqa: E402
from build_slide6 import TAGS, tag  # noqa: E402

b2._id[0] = 800

CARD = "F7F8FA"
LINE = "DADDE3"
HARBOR_FILL = "EAF2FA"
KEY_FILL = "2B1E13"
LIGHT_BLUE = "86B9E8"
LIGHT_ORANGE = "F2A866"
DARK_LINE = "3A3E4A"
MONO = "Menlo"
TAGS.update({"REPLAY ONLY": (MUTED, "EEEFF2"), "PYTHON ONLY": (BLUE, "E6F0FA"),
             "FIXTURE": (ORANGE_TEXT, "FCEFE2")})


def box(s, n, x, y, w, h, title, sub=None, fill=WHITE, line=LINE, lw=1.0, dash=None, tcolor=INK, scolor=MUTED,
        size=10.5, align="ctr"):
    s.append(zone(f"{n} box", x, y, w, h, fill=fill, line=line, lw=lw, dash=dash, radius=0.06))
    paras = [para([run(title, size, tcolor, SEMI)], align=align, ln=90)]
    if sub:
        paras.append(para([run(sub, 8.5, scolor, REG)], align=align, before=2))
    s.append(text(f"{n} text", x + 0.08, y, w - 0.16, h, paras, anchor="ctr"))


def head(s, n, x, y, num, title, dark=False, color=BLUE):
    s.append(text(f"{n} head", x, y, 2.6, 0.3, [para([
        run(num + "  ", 11, LIGHT_ORANGE if dark else color, SEMI),
        run(title, 12, WHITE if dark else INK, SEMI)])], anchor="ctr"))


def build_shapes() -> list[str]:
    s: list[str] = []

    # ----- header -----
    s.append(shape("Title accent", L, 0.865, 0.26, 0.04, fill=("grad", BLUE, ORANGE)))
    s.append(text("Title", L + 0.36, 0.79, 6.0, 0.2,
                  [para([run("Architecture diagram of the proposed solution", 10, BLUE, SEMI, spc=150, caps=True)])],
                  anchor="ctr"))
    s.append(text("Headline", L, 1.02, R - L, 0.4, [para([
        run("A modular task-generation engine with an ", 21, INK, BOLD, bold=True, spc=-30),
        run("adversarial verification core.", 21, ORANGE, BOLD, bold=True, spc=-30),
    ])], anchor="ctr"))
    s.append(label("Supporting line", L, 1.44, R - L, 0.22,
                   "Four stages, from an approved feature to an evidence-backed Harbor task.", 10.5, BODY))

    top, bot = 1.9, 4.92
    widths = [1.6, 2.2, 2.6, 1.8]
    xs, x = [], L
    for w in widths:
        xs.append(x)
        x += w + 0.3
    c0 = top + 0.5
    rA = (c0, 0.7)                 # top row
    rB = (bot - 0.15 - 0.7, 0.7)   # bottom row
    midA = rA[0] + rA[1] / 2
    midB = rB[0] + rB[1] / 2

    # ===== 01 Input =====
    x0, w0 = xs[0], widths[0]
    s.append(zone("Z1 card", x0, top, w0, bot - top, fill=CARD, line=None, radius=0.08))
    head(s, "Z1", x0 + 0.15, top + 0.12, "01", "Input")
    items = ["Repository", "Dependencies", "Existing tests", "Approved feature"]
    ih = 0.44
    gap = (bot - 0.15 - c0 - 4 * ih) / 3
    for k, t in enumerate(items):
        yy = c0 + k * (ih + gap)
        box(s, f"Z1 {k}", x0 + 0.15, yy, w0 - 0.3, ih, t, size=10, align="l",
            line=INK if k == 3 else LINE, lw=1.25 if k == 3 else 1.0)

    # ===== 02 Generation =====
    x1, w1 = xs[1], widths[1]
    s.append(zone("Z2 card", x1, top, w1, bot - top, fill=CARD, line=None, radius=0.08))
    head(s, "Z2", x1 + 0.15, top + 0.12, "02", "Generation")
    bx, bw = x1 + 0.38, w1 - 0.76
    ay, bh = c0, 0.6
    by_ = ay + bh + 0.32
    box(s, "Z2 ref", bx, ay, bw, bh, "Reference builder", dash="dash", line=BLUE, lw=1.25)
    box(s, "Z2 test", bx, by_, bw, bh, "Test builder", dash="dash", line=BLUE, lw=1.25)
    s.append(label("Z2 isolation", bx, ay + bh, bw, by_ - ay - bh, "isolated from each other", 8.5,
                   MUTED, align="ctr"))
    am, bm = ay + bh / 2, by_ + bh / 2
    lx_, rx_ = x1 + 0.19, x1 + w1 - 0.19
    s.append(conn("Z2 split bus", lx_, am, lx_, bm, BLUE, lw=1.4, head=False))
    s.append(conn("Z2 to ref", lx_, am, bx - 0.02, am, BLUE, lw=1.4))
    s.append(conn("Z2 to test", lx_, bm, bx - 0.02, bm, BLUE, lw=1.4))
    s.append(conn("Z2 from ref", bx + bw, am, rx_, am, BLUE, lw=1.4, head=False))
    s.append(conn("Z2 from test", bx + bw, bm, rx_, bm, BLUE, lw=1.4, head=False))
    s.append(conn("Z2 merge bus", rx_, am, rx_, rB[0] - 0.12, BLUE, lw=1.4, head=False))
    px, pw = x1 + 0.15, w1 - 0.3
    s.append(conn("Z2 merge in", rx_, rB[0] - 0.12, rx_ - 0.0001, rB[0] - 0.02, BLUE, lw=1.4))
    box(s, "Z2 package", px, rB[0], pw, rB[1], "Harbor task package", fill=INK, line=None, tcolor=WHITE)

    # ===== 03 Adversarial certification =====
    x2, w2 = xs[2], widths[2]
    s.append(zone("Z3 panel", x2, top, w2, bot - top, fill=PANEL, line=ORANGE, lw=2.25, radius=0.1))
    head(s, "Z3", x2 + 0.2, top + 0.12, "03", "Adversarial certification", dark=True)
    cw = (w2 - 0.4 - 0.3) / 2
    c1, c2 = x2 + 0.2, x2 + 0.2 + cw + 0.3
    dark = dict(fill=CELL, line=DARK_LINE, tcolor=WHITE, scolor=CELL_TEXT)
    box(s, "Z3 twins", c1, rB[0], cw, rB[1], "Wrong twins", **{**dark, "fill": KEY_FILL, "line": ORANGE, "lw": 1.5})
    box(s, "Z3 repair", c2, rB[0], cw, rB[1], "Bounded test repair", **dark)
    box(s, "Z3 frozen", c2, rA[0], cw, rA[1], "Frozen tests", **dark)
    s.append(zone("Z3 holdout", c1, rA[0], cw, rA[1], fill=KEY_FILL, line=LIGHT_ORANGE, lw=1.25, dash="dash",
                  radius=0.06))
    s.extend(lock("Z3 lock", c1 + 0.12, midA - 0.13, 0.26, LIGHT_ORANGE))
    s.append(label("Z3 holdout text", c1 + 0.44, rA[0], cw - 0.5, rA[1], "Sealed holdout", 10.5, WHITE, SEMI, ln=90))
    # loop + freeze + holdout scoring
    s.append(conn("Z3 twins-repair", c1 + cw + 0.03, midB - 0.12, c2 - 0.03, midB - 0.12, LIGHT_ORANGE, lw=1.5))
    s.append(conn("Z3 repair-twins", c2 - 0.03, midB + 0.12, c1 + cw + 0.03, midB + 0.12, LIGHT_ORANGE, lw=1.25,
                  dash="sysDot"))
    s.append(conn("Z3 freeze", c2 + cw / 2, rB[0] - 0.03, c2 + cw / 2, rA[0] + rA[1] + 0.03, CELL_TEXT, lw=1.5))
    s.append(label("Z3 freeze label", c2 + cw / 2 + 0.08, rA[0] + rA[1] + 0.1, cw / 2, 0.2, "freeze", 8.5,
                   CELL_TEXT))
    s.append(conn("Z3 holdout-frozen", c1 + cw + 0.03, midA, c2 - 0.03, midA, LIGHT_ORANGE, lw=1.5))
    s.append(text("Z3 holdout note", c1, rA[0] + rA[1] + 0.08, cw + 0.1, 0.4, [
        para([run("sealed before repair", 8.5, LIGHT_ORANGE)]),
        para([run("scored once", 8.5, LIGHT_ORANGE)])]))
    s.append(label("Z3 loop label", c1 + cw, midB + 0.16, 0.3, 0.2, "", 8))

    # ===== 04 Harbor =====
    x3, w3 = xs[3], widths[3]
    s.append(zone("Z4 zone", x3, top, w3, bot - top, fill=HARBOR_FILL, line=BLUE, lw=1.5, radius=0.1))
    head(s, "Z4", x3 + 0.15, top + 0.12, "04", "Harbor")
    hx, hw = x3 + 0.15, w3 - 0.3
    box(s, "Z4 sandbox", hx, rA[0], hw, 0.6, "Agent sandbox", "evaluated agent", line=BLUE, dash="dash", lw=1.25)
    vy, vh = rA[0] + 0.6 + 0.3, 0.46
    s.append(conn("Z4 patch", hx + hw / 2, rA[0] + 0.6 + 0.03, hx + hw / 2, vy - 0.03, BLUE, lw=1.75))
    s.append(label("Z4 patch label", hx + hw / 2 + 0.1, rA[0] + 0.63, hw / 2, vy - rA[0] - 0.66,
                   "patch only", 9, BLUE, SEMI))
    s.append(shape("Z4 verifier", hx, vy, hw, vh, fill=INK, radius=0.06))
    s.extend(lock("Z4 lock", hx + 0.14, vy + vh / 2 - 0.12, 0.24, WHITE))
    s.append(text("Z4 verifier text", hx + 0.46, vy, hw - 0.5, vh, [
        para([run("Trusted verifier", 10.5, WHITE, SEMI)], ln=90),
        para([run("separate container", 8.5, CELL_TEXT)], before=2)], anchor="ctr"))
    ry, rh = vy + vh + 0.15, 0.34
    s.append(conn("Z4 verifier-results", hx + hw / 2, vy + vh + 0.03, hx + hw / 2, ry - 0.03, BLUE, lw=1.25))
    box(s, "Z4 results", hx, ry, hw, rh, "Rewards & results", size=10)
    qy = ry + rh + 0.15
    qh = bot - 0.15 - qy
    s.append(conn("Z4 results-cert", hx + hw / 2, ry + rh + 0.03, hx + hw / 2, qy - 0.03, BLUE, lw=1.25))
    box(s, "Z4 cert", hx, qy, hw, qh, "Quality certificate", line=INK, lw=1.5, size=10.5)

    # ----- zone-to-zone flow -----
    s.append(conn("Flow 1-2", x0 + w0 + 0.03, (am + bm) / 2, lx_, (am + bm) / 2, INK, lw=1.75))
    s.append(conn("Flow 2-3", px + pw + 0.03, midB, x2 - 0.01, midB, INK, lw=1.75, head=False))
    s.append(conn("Z3 in", x2 + 0.01, midB, c1 - 0.03, midB, CELL_TEXT, lw=1.75))
    s.append(conn("Z3 out", c2 + cw + 0.03, rA[0] + 0.3, x2 + w2 - 0.01, rA[0] + 0.3, CELL_TEXT, lw=1.5, head=False))
    s.append(conn("Flow 3-4", x2 + w2 + 0.02, rA[0] + 0.3, hx - 0.03, rA[0] + 0.3, INK, lw=1.75))

    # ----- limitations footer -----
    s.append(text("Limits footer", L, 5.06, R - L, 0.22, [para([
        run("Current limits:  ", 8, INK, SEMI),
        run("Python only · offline replay, no live model calls · repair, holdout and separate verifier "
            "shown on fixtures · regression check not yet tamper-proof: no task certified", 8, MUTED),
    ])], anchor="ctr"))
    return s


def main(src: str, out: str) -> None:
    tmp = Path(tempfile.mkdtemp())
    with zipfile.ZipFile(src) as z:
        z.extractall(tmp)
    slide = tmp / "ppt/slides/slide7.xml"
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
