"""Build slide 3 (Opportunity) of the Crucible deck.

Reads a deck that already carries the approved slide 2 (presentation/Crucible.pptx) and replaces
only ppt/slides/slide3.xml; every other part of the package is copied unchanged.
Usage: python build_slide3.py <Crucible.pptx> <out.pptx>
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
    WHITE, arrow, para, path_shape, run, shape, text,
)

b2._id[0] = 400  # keep ids clear of the template's own shape ids

GREY_FILL = "F3F4F6"
GREY_LINE = "DADDE3"
GREY_TEXT = "7A7F8A"
KEY_FILL = "2B1E13"
OK = "2E8B57"


def check(name, x, y, color, w=0.1, h=0.08, lw=1.3):
    return path_shape(name, x, y, w, h, 12, 10, [("M", 1, 5.2), ("L", 4.4, 8.6), ("L", 11, 1.4)], color, lw=lw)


def cross(name, x, y, color, s=0.08, lw=1.4):
    return path_shape(name, x, y, s, s, 10, 10, [("M", 1, 1), ("L", 9, 9), ("M", 9, 1), ("L", 1, 9)], color, lw=lw)


def chevron(name, x, y, color, w=0.05, h=0.1):
    return path_shape(name, x, y, w, h, 10, 20, [("M", 1, 1), ("L", 9, 10), ("L", 1, 19)], color, lw=1.0)


def build_shapes() -> list[str]:
    s: list[str] = []

    # Eyebrow (the template's slide title, "Opportunity").
    s.append(shape("Title accent", L, 0.865, 0.26, 0.04, fill=("grad", BLUE, ORANGE)))
    s.append(text("Title", L + 0.36, 0.79, 4.0, 0.2,
                  [para([run("Opportunity", 10, BLUE, SEMI, spc=150, caps=True)])], anchor="ctr"))

    # Headline.
    s.append(text("Headline", L, 1.06, 5.3, 0.92, [
        para([run("Don’t just generate coding tasks.", 24, INK, BOLD, bold=True, spc=-30)], ln=98),
        para([run("Prove they can catch bad code.", 24, ORANGE, BOLD, bold=True, spc=-30)], ln=98),
    ]))

    # Supporting statement.
    cx, cw = 5.78, R - 5.78
    s.append(shape("Column rule", cx - 0.22, 0.86, 0.0125, 1.0, fill=RULE))
    s.append(text("Supporting statement", cx, 0.825, cw, 1.05, [
        para([run("What sets it apart", 7.5, MUTED, SEMI, spc=120, caps=True)], after=2),
        para([run("Crucible transforms real repositories into feature-development tasks, then "
                  "challenges each task’s tests with targeted incorrect implementations "
                  "before Harbor evaluation.", 9.5, BODY, REG)], ln=112),
    ]))

    # ----- Left: the two workflows -----
    top = 2.02
    lx, lw_ = L, 5.62

    # Conventional (muted).
    s.append(text("Typical label", lx, top, 3.0, 0.16,
                  [para([run("Typical pipeline", 7.5, GREY_TEXT, SEMI, spc=120, caps=True)])]))
    conv = ["Task specification", "Tests", "Coding-agent evaluation"]
    gap = 0.3
    pw = (lw_ - gap * 2) / 3
    py, ph = top + 0.22, 0.3
    for k, label in enumerate(conv):
        x = lx + k * (pw + gap)
        s.append(shape(f"Typical step {k}", x, py, pw, ph, fill=GREY_FILL, line=GREY_LINE, radius=0.06))
        s.append(text(f"Typical text {k}", x, py, pw, ph,
                      [para([run(label, 8.5, GREY_TEXT, REG)], align="ctr")], anchor="ctr"))
        if k < 2:
            s.append(arrow(f"Typical arrow {k}", x + pw + 0.06, py + ph / 2, x + pw + gap - 0.06, "B4B8C1", lw=1.0))

    # Crucible (prominent dark panel).
    ptop = py + ph + 0.16
    pbot = 4.62
    s.append(shape("Crucible panel", lx, ptop, lw_, pbot - ptop, fill=PANEL, radius=0.1))
    mx, my = lx + 0.2, ptop + 0.15
    s.append(path_shape("Crucible mark", mx, my, 0.2, 0.2, 24, 24,
                        [("M", 4, 5), ("L", 20, 5), ("L", 17.7, 17.5), ("L", 15, 20), ("L", 9, 20),
                         ("L", 6.3, 17.5), ("Z",)], WHITE, lw=1.1))
    s.append(path_shape("Crucible ember", mx, my, 0.2, 0.2, 24, 24, [("M", 8.4, 12.5), ("L", 15.6, 12.5)],
                        ORANGE, lw=1.6))
    s.append(text("Crucible name", mx + 0.3, my - 0.005, 1.5, 0.21,
                  [para([run("Crucible", 10, WHITE, SEMI, spc=250, caps=True)])], anchor="ctr"))
    s.append(text("Crucible role", lx + lw_ - 3.0, my - 0.005, 2.8, 0.21,
                  [para([run("challenges every task before release", 8, CELL_TEXT, REG)], align="r")],
                  anchor="ctr"))

    steps = ["Repository", "Feature generation", "Independent tests", "Adversarial validation",
             "Harbor evaluation"]
    pad, sg = 0.15, 0.11
    sy, sh = ptop + 0.47, 0.6
    sw = (lw_ - 2 * pad - 4 * sg) / 5
    for k, label in enumerate(steps):
        x = lx + pad + k * (sw + sg)
        key = k == 3
        s.append(shape(f"Step {k + 1} cell", x, sy, sw, sh, fill=KEY_FILL if key else CELL,
                       line=ORANGE if key else None, lw=1.0, radius=0.06))
        s.append(text(f"Step {k + 1} number", x + 0.1, sy + 0.09, sw - 0.2, 0.14,
                      [para([run(f"0{k + 1}", 7.5, "F2A866" if key else "86B9E8", SEMI, spc=80)])]))
        s.append(text(f"Step {k + 1} title", x + 0.1, sy + 0.25, sw - 0.14, 0.36,
                      [para([run(label, 8.5, WHITE, SEMI)], ln=100)]))
        if k < 4:
            s.append(chevron(f"Step chevron {k}", x + sw + sg / 2 - 0.022, sy + sh / 2 - 0.045, "5B6170",
                             w=0.045, h=0.09))

    # Differentiators, inside the panel under the flow.
    ry = sy + sh + 0.12
    s.append(shape("Panel rule", lx + pad, ry, lw_ - 2 * pad, 0.0125, fill="2A2D38"))
    labels = [
        "Behaviourally distinct feature tasks",
        "Requirement-specific wrong twins",
        "Regression checks on the repo’s own tests",
        "Reference solution and verifier tests isolated from the evaluated agent",
    ]
    colws = (2.3, lw_ - 2 * pad - 2.3)
    for k, label in enumerate(labels):
        colw = colws[k % 2]
        x = lx + pad + (k % 2) * colws[0]
        y = ry + 0.1 + (k // 2) * 0.21
        s.append(check(f"Differentiator check {k}", x, y + 0.035, ORANGE))
        s.append(text(f"Differentiator {k}", x + 0.18, y + 0.005, colw - 0.22, 0.32,
                      [para([run(label, 8.5, "E4E6EB", REG)], ln=105)]))

    # ----- Right: one requirement, broken on purpose (real example, click task M3) -----
    cx0 = lx + lw_ + 0.3
    cw0, ctop = R - cx0, top
    s.append(shape("Example card", cx0, ctop, cw0, pbot - ctop, fill=WHITE, line="D3D6DC", radius=0.08))
    ix, iw = cx0 + 0.17, cw0 - 0.34
    s.append(text("Example title", ix, ctop + 0.14, iw, 0.22,
                  [para([run("One requirement, broken on purpose", 10.5, INK, BOLD, bold=True)])]))
    s.append(text("Example source", ix, ctop + 0.37, iw, 0.16,
                  [para([run("Harbor task verifier · Click task M3 · Exact-match precedence", 7.5, MUTED, REG)])]))

    # The wrong twin.
    ty, th = ctop + 0.6, 0.4
    s.append(shape("Twin box", ix, ty, iw, th, fill="FBEEE2", line=ORANGE, lw=0.75, radius=0.05))
    s.append(text("Twin text", ix + 0.12, ty, iw - 0.2, th, [
        para([run("Wrong twin", 7, ORANGE_TEXT, SEMI, spc=100, caps=True)], after=1),
        para([run("Skips the exact match in prefix mode", 8.5, INK, SEMI)]),
    ], anchor="ctr"))

    # Per-requirement outcome.
    reqs = [
        ("R1", "Unique prefix resolves", False),
        ("R2", "Exact match beats prefix", True),
        ("R3", "Ambiguous prefix is rejected", False),
        ("R4", "Off by default", False),
    ]
    rh = 0.24
    r0 = ty + th + 0.13
    for k, (rid, label, hit) in enumerate(reqs):
        y = r0 + k * rh
        if hit:
            s.append(shape("Caught highlight", ix - 0.06, y - 0.02, iw + 0.12, rh, fill="FBEEE2", radius=0.04))
        s.append(text(f"Req {rid} id", ix, y, 0.3, rh - 0.04,
                      [para([run(rid, 8, ORANGE_TEXT if hit else BLUE, SEMI)])], anchor="ctr"))
        s.append(text(f"Req {rid} label", ix + 0.3, y, iw - 1.15, rh - 0.04,
                      [para([run(label, 8.5, INK if hit else BODY, SEMI if hit else REG)])], anchor="ctr"))
        if hit:
            s.append(cross(f"Req {rid} mark", ix + iw - 0.6, y + 0.062, ORANGE_TEXT, s=0.075))
            s.append(text(f"Req {rid} result", ix + iw - 0.46, y, 0.46, rh - 0.04,
                          [para([run("Caught", 8.5, ORANGE_TEXT, SEMI)], align="r")], anchor="ctr"))
        else:
            s.append(check(f"Req {rid} mark", ix + iw - 0.6, y + 0.062, MUTED, w=0.09, h=0.075, lw=1.1))
            s.append(text(f"Req {rid} result", ix + iw - 0.46, y, 0.46, rh - 0.04,
                          [para([run("Pass", 8.5, MUTED, REG)], align="r")], anchor="ctr"))

    s.append(arrow("Arrow to example", lx + lw_ + 0.05, r0 + rh + (rh - 0.04) / 2, cx0 - 0.05, ORANGE))
    fy = r0 + 4 * rh + 0.08
    s.append(shape("Example rule", ix, fy, iw, 0.0125, fill=RULE))
    s.append(text("Example footer", ix, fy + 0.08, iw, 0.18, [
        para([run("Only R2\u2019s tests fail. No other requirement or existing click test breaks.",
                  7.5, MUTED, REG)], ln=110),
    ]))

    # ----- USP -----
    s.append(text("USP", L, 4.76, R - L, 0.34, [para([
        run("Every task is ", 15, INK, SEMI, spc=-10),
        run("challenged", 15, ORANGE, SEMI, spc=-10),
        run(" before it is trusted.", 15, INK, SEMI, spc=-10),
    ])], anchor="ctr"))
    return s


def main(src: str, out: str) -> None:
    tmp = Path(tempfile.mkdtemp())
    with zipfile.ZipFile(src) as z:
        z.extractall(tmp)
    slide = tmp / "ppt/slides/slide3.xml"
    xml = slide.read_text(encoding="utf-8")
    # Keep the template's background picture and its brand gradient bar (the shape with a gradFill).
    pic = re.search(r"<p:pic>.*?</p:pic>", xml, re.S).group(0)
    bar = next(m for m in re.findall(r"<p:sp>.*?</p:sp>", xml, re.S) if "gradFill" in m)
    head = xml[: xml.index("<p:pic>")]
    tail = xml[xml.index("</p:spTree>"):]
    slide.write_text(head + pic + bar + "".join(build_shapes()) + tail, encoding="utf-8")
    out_p = Path(out).resolve()
    out_p.parent.mkdir(parents=True, exist_ok=True)
    if out_p.exists():
        out_p.unlink()
    subprocess.run(["zip", "-XrDyq", str(out_p), "."], cwd=tmp, check=True)
    shutil.rmtree(tmp)
    print("wrote", out_p)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
