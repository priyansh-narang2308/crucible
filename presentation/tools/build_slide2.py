"""Build slide 2 of the Crucible deck from a copy of Template.pptx.

Only ppt/slides/slide2.xml is replaced; every other part of the package is copied unchanged.
Usage: python build_slide2.py <Template.pptx> <out.pptx>
"""

import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

EMU = 914400


def E(inch: float) -> int:
    return int(round(inch * EMU))


# ---------- palette (template: ink 0F1016, brand blue 176EB8, brand orange DC8335) ----------
INK = "0F1016"
BODY = "3A3E48"
MUTED = "6B707C"
RULE = "E2E4E9"
BLUE = "176EB8"
ORANGE = "DC8335"
ORANGE_TEXT = "C2691C"  # orange darkened for small text on white
PANEL = "0F1016"
CELL = "1B1D26"
CELL_TEXT = "A3A9B5"
WHITE = "FFFFFF"

BOLD = "League Spartan"  # with b="1" -> League Spartan Bold
SEMI = "League Spartan SemiBold"
MED = "League Spartan Medium"
REG = "League Spartan"

_id = [300]


def nid() -> int:
    _id[0] += 1
    return _id[0]


def fill_xml(fill):
    if fill is None:
        return "<a:noFill/>"
    if isinstance(fill, tuple) and fill[0] == "grad":
        _, c1, c2 = fill
        return (
            '<a:gradFill rotWithShape="1"><a:gsLst>'
            f'<a:gs pos="0"><a:srgbClr val="{c1}"/></a:gs><a:gs pos="100000"><a:srgbClr val="{c2}"/></a:gs>'
            '</a:gsLst><a:lin ang="0" scaled="0"/></a:gradFill>'
        )
    return f'<a:solidFill><a:srgbClr val="{fill}"/></a:solidFill>'


def line_xml(color, w_pt=0.75, head=False, cap=None):
    if color is None:
        return "<a:ln><a:noFill/></a:ln>"
    capattr = f' cap="{cap}"' if cap else ""
    tail = '<a:tailEnd type="triangle" w="med" len="med"/>' if head else ""
    return f'<a:ln w="{int(w_pt * 12700)}"{capattr}><a:solidFill><a:srgbClr val="{color}"/></a:solidFill><a:round/>{tail}</a:ln>'


def shape(name, x, y, w, h, fill=None, line=None, lw=0.75, radius=None, geom="rect"):
    if radius is not None:
        adj = min(50000, int(radius / min(w, h) * 100000))
        g = f'<a:prstGeom prst="roundRect"><a:avLst><a:gd name="adj" fmla="val {adj}"/></a:avLst></a:prstGeom>'
    else:
        g = f'<a:prstGeom prst="{geom}"><a:avLst/></a:prstGeom>'
    i = nid()
    return (
        f'<p:sp><p:nvSpPr><p:cNvPr id="{i}" name="{escape(name)}"/><p:cNvSpPr/><p:nvPr/></p:nvSpPr>'
        f'<p:spPr><a:xfrm><a:off x="{E(x)}" y="{E(y)}"/><a:ext cx="{E(w)}" cy="{E(h)}"/></a:xfrm>{g}'
        f"{fill_xml(fill)}{line_xml(line, lw)}</p:spPr>"
        '<p:txBody><a:bodyPr rtlCol="0" anchor="ctr"/><a:lstStyle/><a:p><a:endParaRPr lang="en-GB" dirty="0"/></a:p></p:txBody></p:sp>'
    )


def path_shape(name, x, y, w, h, vw, vh, cmds, stroke, lw=1.0, fill=None, cap="rnd"):
    """Custom vector geometry. cmds: list of ("M"|"L", px, py) or ("Z",) in a vw x vh box."""
    sx, sy = E(w) / vw, E(h) / vh
    parts = []
    for c in cmds:
        if c[0] == "Z":
            parts.append("<a:close/>")
        else:
            tag = "moveTo" if c[0] == "M" else "lnTo"
            parts.append(f'<a:{tag}><a:pt x="{int(c[1] * sx)}" y="{int(c[2] * sy)}"/></a:{tag}>')
    i = nid()
    return (
        f'<p:sp><p:nvSpPr><p:cNvPr id="{i}" name="{escape(name)}"/><p:cNvSpPr/><p:nvPr/></p:nvSpPr>'
        f'<p:spPr><a:xfrm><a:off x="{E(x)}" y="{E(y)}"/><a:ext cx="{E(w)}" cy="{E(h)}"/></a:xfrm>'
        '<a:custGeom><a:avLst/><a:gdLst/><a:ahLst/><a:cxnLst/><a:rect l="0" t="0" r="r" b="b"/>'
        f'<a:pathLst><a:path w="{E(w)}" h="{E(h)}">{"".join(parts)}</a:path></a:pathLst></a:custGeom>'
        f"{fill_xml(fill)}{line_xml(stroke, lw, cap=cap)}</p:spPr>"
        '<p:txBody><a:bodyPr rtlCol="0" anchor="ctr"/><a:lstStyle/><a:p><a:endParaRPr lang="en-GB" dirty="0"/></a:p></p:txBody></p:sp>'
    )


def arrow(name, x1, y, x2, color, lw=1.25):
    i = nid()
    return (
        f'<p:cxnSp><p:nvCxnSpPr><p:cNvPr id="{i}" name="{escape(name)}"/><p:cNvCxnSpPr/><p:nvPr/></p:nvCxnSpPr>'
        f'<p:spPr><a:xfrm><a:off x="{E(x1)}" y="{E(y)}"/><a:ext cx="{E(x2 - x1)}" cy="0"/></a:xfrm>'
        f'<a:prstGeom prst="straightConnector1"><a:avLst/></a:prstGeom>{line_xml(color, lw, head=True)}</p:spPr></p:cxnSp>'
    )


def run(text, size, color, font=REG, bold=False, spc=0, caps=False):
    b = ' b="1"' if bold else ' b="0"'
    c = ' cap="all"' if caps else ""
    return (
        f'<a:r><a:rPr lang="en-GB" sz="{int(size * 100)}"{b} i="0" spc="{spc}"{c} dirty="0">'
        f'<a:solidFill><a:srgbClr val="{color}"/></a:solidFill>'
        f'<a:latin typeface="{font}"/><a:ea typeface="{font}"/><a:cs typeface="{font}"/><a:sym typeface="{font}"/>'
        f"</a:rPr><a:t>{escape(text)}</a:t></a:r>"
    )


def para(runs, align="l", ln=100, before=0, after=0):
    return (
        f'<a:p><a:pPr marL="0" indent="0" algn="{align}"><a:lnSpc><a:spcPct val="{ln * 1000}"/></a:lnSpc>'
        f'<a:spcBef><a:spcPts val="{before * 100}"/></a:spcBef><a:spcAft><a:spcPts val="{after * 100}"/></a:spcAft>'
        f'<a:buNone/></a:pPr>{"".join(runs)}</a:p>'
    )


def text(name, x, y, w, h, paras, anchor="t"):
    i = nid()
    return (
        f'<p:sp><p:nvSpPr><p:cNvPr id="{i}" name="{escape(name)}"/><p:cNvSpPr txBox="1"/><p:nvPr/></p:nvSpPr>'
        f'<p:spPr><a:xfrm><a:off x="{E(x)}" y="{E(y)}"/><a:ext cx="{E(w)}" cy="{E(h)}"/></a:xfrm>'
        '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom><a:noFill/><a:ln><a:noFill/></a:ln></p:spPr>'
        f'<p:txBody><a:bodyPr wrap="square" lIns="0" tIns="0" rIns="0" bIns="0" rtlCol="0" anchor="{anchor}"><a:noAutofit/></a:bodyPr>'
        f'<a:lstStyle/>{"".join(paras)}</p:txBody></p:sp>'
    )


# ---------- composition ----------

L, R = 0.45, 9.55


def build_shapes() -> list[str]:
    s: list[str] = []

    # Section label (the template's slide title, restyled as an eyebrow; text unchanged).
    s.append(shape("Title accent", L, 0.865, 0.26, 0.04, fill=("grad", BLUE, ORANGE)))
    s.append(text("Title", L + 0.36, 0.79, 4.0, 0.2,
                  [para([run("Brief about the Idea", 10, BLUE, SEMI, spc=150, caps=True)])], anchor="ctr"))

    # Headline.
    s.append(text("Headline", L, 1.06, 5.6, 0.92, [para([
        run("Turning real codebases into ", 24, INK, BOLD, bold=True, spc=-30),
        run("trustworthy", 24, ORANGE, BOLD, bold=True, spc=-30),
        run(" coding challenges.", 24, INK, BOLD, bold=True, spc=-30),
    ], ln=98)]))

    # Right column: what it is / why it matters.
    cx, cw = 5.78, R - 5.78
    s.append(shape("Column rule", cx - 0.22, 0.86, 0.0125, 1.0, fill=RULE))
    s.append(text("What it is", cx, 0.825, cw, 0.6, [
        para([run("What it is", 7.5, MUTED, SEMI, spc=120, caps=True)], after=2),
        para([run("Crucible transforms existing software repositories into realistic, versioned "
                  "feature-development tasks for evaluating AI coding agents.", 9.5, BODY, REG)], ln=112),
    ]))
    s.append(text("Why it matters", cx, 1.445, cw, 0.6, [
        para([run("Why it matters", 7.5, MUTED, SEMI, spc=120, caps=True)], after=2),
        para([run("A benchmark is only as credible as its verification. Weak tests can allow "
                  "incorrect implementations to pass.", 9.5, BODY, REG)], ln=112),
    ]))

    # ----- Diagram band -----
    top, h = 2.25, 2.25
    mid = top + h / 2

    # A. Existing codebase
    ax, aw = L, 1.55
    s.append(shape("Codebase card", ax, top, aw, h, fill="F5F6F8", line=RULE, radius=0.09))
    wx, wy, ww, wh = ax + 0.17, top + 0.2, aw - 0.34, 1.05
    s.append(shape("Code window", wx, wy, ww, wh, fill=WHITE, line="DADDE3", radius=0.05))
    for k, c in enumerate(("E6E8EC", "E6E8EC", "E6E8EC")):
        s.append(shape(f"Window dot {k}", wx + 0.09 + k * 0.08, wy + 0.08, 0.045, 0.045, fill="D3D6DC", geom="ellipse"))
    bars = [(0.0, 0.62, "C9CDD5"), (0.12, 0.5, BLUE), (0.12, 0.66, "C9CDD5"), (0.24, 0.38, "C9CDD5"),
            (0.12, 0.54, ORANGE), (0.0, 0.3, "C9CDD5")]
    for k, (indent, frac, col) in enumerate(bars):
        bw = (ww - 0.2 - indent) * frac + 0.1
        s.append(shape(f"Code line {k}", wx + 0.1 + indent, wy + 0.24 + k * 0.125, bw, 0.045, fill=col, radius=0.02))
    s.append(text("Codebase label", ax + 0.17, top + 1.4, aw - 0.3, 0.6, [
        para([run("Existing codebase", 10.5, INK, BOLD, bold=True)], after=1),
        para([run("A real open-source repository and its test suite", 8, MUTED, REG)], ln=108),
    ]))

    # Arrow A -> Crucible (brand blue).
    px = ax + aw + 0.36
    s.append(arrow("Arrow in", ax + aw + 0.06, mid, px - 0.06, BLUE))

    # B. Crucible panel
    pw = 7.08 - px
    s.append(shape("Crucible panel", px, top, pw, h, fill=PANEL, radius=0.1))
    # crucible mark (vessel + ember line), matching the UI logo
    mx, my = px + 0.2, top + 0.17
    s.append(path_shape("Crucible mark", mx, my, 0.2, 0.2, 24, 24,
                        [("M", 4, 5), ("L", 20, 5), ("L", 17.7, 17.5), ("L", 15, 20), ("L", 9, 20),
                         ("L", 6.3, 17.5), ("Z",)], WHITE, lw=1.1))
    s.append(path_shape("Crucible ember", mx, my, 0.2, 0.2, 24, 24, [("M", 8.4, 12.5), ("L", 15.6, 12.5)],
                        ORANGE, lw=1.6))
    s.append(text("Crucible name", mx + 0.3, my - 0.005, 1.5, 0.21,
                  [para([run("Crucible", 10, WHITE, SEMI, spc=250, caps=True)])], anchor="ctr"))
    s.append(text("Crucible role", px + pw - 2.6, my - 0.005, 2.4, 0.21,
                  [para([run("builds the task, then attacks it", 8, CELL_TEXT, REG)], align="r")], anchor="ctr"))

    stages = [
        ("01", "Understand the repository",
         "Reads the code and its test suite; candidate features are scored for a person to approve."),
        ("02", "Build the feature task",
         "Requirements, agent instruction, reference implementation and hidden tests."),
        ("03", "Challenge its tests",
         "Targeted wrong implementations and code mutations test whether each requirement is actually enforced."),
    ]
    pad, gap = 0.15, 0.13
    cy, ch = top + 0.53, h - 0.53 - pad
    cw3 = (pw - 2 * pad - 2 * gap) / 3
    for k, (num, title, desc) in enumerate(stages):
        x = px + pad + k * (cw3 + gap)
        key = k == 2
        s.append(shape(f"Stage {num} cell", x, cy, cw3, ch, fill="2B1E13" if key else CELL,
                       line=ORANGE if key else None, lw=1.0, radius=0.06))
        s.append(text(f"Stage {num} number", x + 0.13, cy + 0.13, cw3 - 0.26, 0.16,
                      [para([run(num, 8.5, "F2A866" if key else "86B9E8", SEMI, spc=80)])]))
        s.append(text(f"Stage {num} title", x + 0.13, cy + 0.34, cw3 - 0.22, 0.42,
                      [para([run(title, 10.5, WHITE, SEMI)], ln=100)]))
        s.append(text(f"Stage {num} text", x + 0.13, cy + 0.78, cw3 - 0.22, ch - 0.86,
                      [para([run(desc, 7.5, "E8CFB6" if key else CELL_TEXT, REG)], ln=115)]))
        if k < 2:  # small chevron in the gap
            gx = x + cw3 + gap / 2 - 0.025
            s.append(path_shape(f"Stage chevron {k}", gx, cy + ch / 2 - 0.05, 0.05, 0.1, 10, 20,
                                [("M", 1, 1), ("L", 9, 10), ("L", 1, 19)], "5B6170", lw=1.0))

    # Arrow Crucible -> package (brand orange).
    qx = px + pw + 0.36
    s.append(arrow("Arrow out", px + pw + 0.06, mid, qx - 0.06, ORANGE))

    # C. Harbor-ready task package (stacked sheets)
    qw = R - qx
    s.append(shape("Package sheet 2", qx + 0.12, top + 0.12, qw - 0.12, h - 0.12, fill="F0F1F4", line=RULE, radius=0.08))
    s.append(shape("Package sheet 1", qx + 0.06, top + 0.06, qw - 0.12, h - 0.12, fill="F7F8FA", line=RULE, radius=0.08))
    fx, fy, fw, fh = qx, top, qw - 0.12, h - 0.12
    s.append(shape("Package card", fx, fy, fw, fh, fill=WHITE, line="D3D6DC", radius=0.08))
    s.append(text("Package title", fx + 0.17, fy + 0.15, fw - 0.3, 0.25,
                  [para([run("Harbor-ready task", 10.5, INK, BOLD, bold=True)])]))
    items = ["Instruction", "Hidden tests", "Reference solution", "Validation evidence"]
    for k, item in enumerate(items):
        iy = fy + 0.5 + k * 0.255
        key = k == 3
        if key:
            s.append(shape("Evidence highlight", fx + 0.09, iy - 0.045, fw - 0.18, 0.25, fill="FBEEE2", radius=0.04))
        s.append(path_shape(f"Check {k}", fx + 0.17, iy + 0.035, 0.11, 0.09, 12, 10,
                            [("M", 1, 5.2), ("L", 4.4, 8.6), ("L", 11, 1.4)], ORANGE if key else BLUE, lw=1.3))
        s.append(text(f"Package item {k}", fx + 0.37, iy, fw - 0.5, 0.17,
                      [para([run(item, 9, ORANGE_TEXT if key else BODY, SEMI if key else REG)])], anchor="ctr"))
    s.append(shape("Package rule", fx + 0.17, fy + fh - 0.37, fw - 0.34, 0.0125, fill=RULE))
    s.append(text("Package footer", fx + 0.17, fy + fh - 0.3, fw - 0.3, 0.2,
                  [para([run("Run and scored by Harbor", 8, BLUE, SEMI)])], anchor="ctr"))

    # ----- Differentiator + proof line -----
    s.append(text("Differentiator", L, 4.76, R - L, 0.34, [para([
        run("Generate the task.  ", 15, INK, SEMI, spc=-10),
        run("Challenge its tests.  ", 15, ORANGE, SEMI, spc=-10),
        run("Evaluate it through Harbor.", 15, INK, SEMI, spc=-10),
    ])], anchor="ctr"))
    return s


def main(src: str, out: str) -> None:
    tmp = Path(tempfile.mkdtemp())
    with zipfile.ZipFile(src) as z:
        z.extractall(tmp)
    slide = tmp / "ppt/slides/slide2.xml"
    xml = slide.read_text(encoding="utf-8")
    # Keep the template's background picture (header + logos) and its brand gradient bar.
    pic = re.search(r"<p:pic>.*?</p:pic>", xml, re.S).group(0)
    bar = re.search(r'<p:sp><p:nvSpPr><p:cNvPr id="66".*?</p:sp>', xml, re.S).group(0)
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
