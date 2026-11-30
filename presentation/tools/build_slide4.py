"""Build slide 4 (Features offered) of the Crucible deck.

Reads a deck that already carries the approved slides 2 and 3 and replaces only
ppt/slides/slide4.xml; every other part of the package is copied unchanged.
Usage: python build_slide4.py <in.pptx> <out.pptx>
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
    BLUE, BODY, BOLD, CELL, CELL_TEXT, INK, L, MUTED, ORANGE, PANEL, R, REG, RULE, SEMI, WHITE,
    arrow, para, path_shape, run, shape, text,
)

b2._id[0] = 500

TILE = "F3F4F6"
TILE_LINE = "E2E4E9"
ICON = "4A505C"
HARBOR_FILL = "EAF2FA"
KEY_FILL = "2B1E13"


def P(name, x, y, w, h, cmds, color, lw=1.1, vw=24, vh=24, fill=None):
    return path_shape(name, x, y, w, h, vw, vh, cmds, color, lw=lw, fill=fill)


# ---------- icons, drawn in a 24x24 box placed at (x, y) with side s ----------

def icon_tree(n, x, y, s, c):
    out = [P(f"{n} links", x, y, s, s, [("M", 12, 7), ("L", 6, 16), ("M", 12, 7), ("L", 18, 16),
                                         ("M", 18, 16), ("L", 15, 21)], c)]
    for k, (cx, cy) in enumerate([(12, 5), (6, 17), (18, 17), (15, 21.5)]):
        r = 2.6 if k < 3 else 1.8
        out.append(shape(f"{n} node {k}", x + (cx - r) / 24 * s, y + (cy - r) / 24 * s, 2 * r / 24 * s,
                         2 * r / 24 * s, fill=TILE if k else c, line=c, lw=1.1, geom="ellipse"))
    return out


def icon_search(n, x, y, s, c):
    r = 6.5
    return [
        shape(f"{n} lens", x + (10 - r) / 24 * s, y + (10 - r) / 24 * s, 2 * r / 24 * s, 2 * r / 24 * s,
              line=c, lw=1.3, geom="ellipse"),
        P(f"{n} handle", x, y, s, s, [("M", 14.8, 14.8), ("L", 20.5, 20.5)], c, lw=1.6),
        P(f"{n} spark", x, y, s, s, [("M", 10, 7), ("L", 10, 13), ("M", 7, 10), ("L", 13, 10)], ORANGE, lw=1.2),
    ]


def icon_doc(n, x, y, s, c):
    return [
        P(f"{n} page", x, y, s, s, [("M", 5, 3), ("L", 15, 3), ("L", 19, 7), ("L", 19, 21), ("L", 5, 21), ("Z",)],
          c, lw=1.1),
        P(f"{n} lines", x, y, s, s, [("M", 8, 9), ("L", 15, 9), ("M", 8, 12.5), ("L", 16, 12.5),
                                      ("M", 8, 16), ("L", 12, 16)], c, lw=1.0),
        P(f"{n} tick", x, y, s, s, [("M", 13, 17), ("L", 15, 19), ("L", 19, 14.5)], ORANGE, lw=1.4),
    ]


def icon_container(n, x, y, s, c):
    return [
        P(f"{n} box", x, y, s, s, [("M", 3, 7), ("L", 21, 7), ("L", 21, 19), ("L", 3, 19), ("Z",)], c, lw=1.2),
        P(f"{n} slats", x, y, s, s, [("M", 7.5, 10), ("L", 7.5, 16), ("M", 12, 10), ("L", 12, 16),
                                      ("M", 16.5, 10), ("L", 16.5, 16)], c, lw=1.1),
        P(f"{n} lid", x, y, s, s, [("M", 6, 4), ("L", 18, 4)], c, lw=1.2),
    ]


def icon_cert(n, x, y, s, c):
    return [
        P(f"{n} sheet", x, y, s, s, [("M", 3, 4), ("L", 21, 4), ("L", 21, 16), ("L", 3, 16), ("Z",)], c, lw=1.1),
        P(f"{n} lines", x, y, s, s, [("M", 6, 8), ("L", 13, 8), ("M", 6, 11.5), ("L", 11, 11.5)], c, lw=1.0),
        shape(f"{n} seal", x + 14 / 24 * s, y + 9 / 24 * s, 6 / 24 * s, 6 / 24 * s, fill=ORANGE, geom="ellipse"),
        P(f"{n} ribbon", x, y, s, s, [("M", 15.5, 14.5), ("L", 15, 20.5), ("L", 17, 19), ("L", 19, 20.5),
                                       ("L", 18.5, 14.5)], ORANGE, lw=1.0),
    ]


def icon_shield(n, x, y, s, c):
    return [
        P(f"{n} shield", x, y, s, s, [("M", 12, 2.5), ("L", 20, 5.5), ("L", 20, 11.5), ("L", 12, 21.5),
                                       ("L", 4, 11.5), ("L", 4, 5.5), ("Z",)], c, lw=1.2),
        P(f"{n} tick", x, y, s, s, [("M", 8.2, 11.5), ("L", 11, 14.3), ("L", 16, 8.8)], BLUE, lw=1.5),
    ]


def icon_target(n, x, y, s, c):
    out = []
    for k, r in enumerate((8.5, 4.2)):
        out.append(shape(f"{n} ring {k}", x + (12 - r) / 24 * s, y + (12 - r) / 24 * s, 2 * r / 24 * s,
                         2 * r / 24 * s, line=c, lw=1.2, geom="ellipse"))
    out.append(P(f"{n} cross", x, y, s, s, [("M", 12, 1), ("L", 12, 6), ("M", 12, 18), ("L", 12, 23),
                                             ("M", 1, 12), ("L", 6, 12), ("M", 18, 12), ("L", 23, 12)], c, lw=1.2))
    out.append(shape(f"{n} hit", x + 10.6 / 24 * s, y + 10.6 / 24 * s, 2.8 / 24 * s, 2.8 / 24 * s, fill=c,
                     geom="ellipse"))
    return out


def status_dot(n, x, y, full, d=0.1):
    return shape(n, x, y, d, d, fill=BLUE if full else None, line=BLUE, lw=1.25, geom="ellipse")


WARM_FILL = "FFF7EF"
WARM_TILE = "FBE9D8"


def build_shapes() -> list[str]:
    s: list[str] = []

    # Eyebrow + headline + supporting line (same frame as slides 2 and 3).
    s.append(shape("Title accent", L, 0.865, 0.26, 0.04, fill=("grad", BLUE, ORANGE)))
    s.append(text("Title", L + 0.36, 0.79, 4.5, 0.2,
                  [para([run("Features offered", 10, BLUE, SEMI, spc=150, caps=True)])], anchor="ctr"))
    s.append(text("Headline", L, 1.06, 5.45, 0.92, [para([
        run("Everything needed to build, ", 24, INK, BOLD, bold=True, spc=-30),
        run("challenge", 24, ORANGE, BOLD, bold=True, spc=-30),
        run(" and evaluate coding tasks.", 24, INK, BOLD, bold=True, spc=-30),
    ], ln=98)]))
    cx, cw = 6.2, R - 6.2
    s.append(shape("Column rule", cx - 0.22, 0.9, 0.0125, 0.72, fill=RULE))
    s.append(text("Supporting statement", cx, 0.9, cw, 0.72, [
        para([run("An integrated task-generation and certification pipeline, powered by repository "
                  "intelligence and Harbor execution.", 10.5, BODY, REG)], ln=115),
    ]))

    # ----- 3 x 2 capability grid -----
    feats = [
        ("Repository Intelligence",
         "AST model of a Python repository’s interfaces and tests, each fact cited to its source line.",
         True, icon_tree, "plain"),
        ("Feature Discovery",
         "Proposes code-grounded features for human approval, with a vetted manual-candidate fallback.",
         True, icon_search, "plain"),
        ("Task Construction",
         "Packages requirements, agent instruction, reference solution and hidden tests as one contract.",
         True, icon_doc, "plain"),
        ("Independent Verification",
         "Hidden tests must fail on the base code, pass on the reference and keep the repo’s own tests green.",
         True, icon_shield, "plain"),
        ("Adversarial Validation",
         "Targeted wrong twins and code mutants must be caught, with test repair and a sealed holdout.",
         False, icon_target, "key"),
        ("Harbor Execution & Certification",
         "Oracle and nop runs gate every task; certificates record detection, regression and provenance.",
         False, icon_container, "harbor"),
    ]
    gx, gy = 0.2, 0.14
    cw3 = (R - L - 2 * gx) / 3
    top, ch = 1.98, 1.14
    for k, (title, desc, full, icon, kind) in enumerate(feats):
        x = L + (k % 3) * (cw3 + gx)
        y = top + (k // 3) * (ch + gy)
        key = kind == "key"
        s.append(shape(f"Feature {k + 1} card", x, y, cw3, ch, fill=WARM_FILL if key else WHITE,
                       line=ORANGE if key else RULE, lw=1.0 if key else 0.75, radius=0.08))
        t = 0.46
        tx, ty = x + 0.18, y + 0.18
        tile_fill = {"key": WARM_TILE, "harbor": BLUE}.get(kind, TILE)
        s.append(shape(f"Feature {k + 1} tile", tx, ty, t, t, fill=tile_fill, radius=0.08))
        icol = {"key": ORANGE, "harbor": WHITE}.get(kind, ICON)
        s.extend(icon(f"Feature {k + 1} icon", tx + 0.1, ty + 0.1, t - 0.2, icol))
        bx = tx + t + 0.17
        bw = x + cw3 - 0.3 - bx
        lines = 2 if len(title) > 26 else 1
        s.append(text(f"Feature {k + 1} title", bx, y + 0.16, bw, 0.2 * lines + 0.02,
                      [para([run(title, 12, INK, SEMI, spc=-10)], ln=95)]))
        s.append(status_dot(f"Feature {k + 1} status", x + cw3 - 0.22, y + 0.17, full, d=0.09))
        dy = y + 0.16 + 0.175 * lines + 0.13
        s.append(text(f"Feature {k + 1} text", bx, dy, bw + 0.12, y + ch - 0.1 - dy,
                      [para([run(desc, 9.5, BODY, REG)], ln=112)]))

    # ----- Harbor strip -----
    sy, sh = top + 2 * ch + gy + 0.12, 0.38
    s.append(shape("Harbor strip", L, sy, R - L, sh, fill=HARBOR_FILL, radius=0.08))
    s.append(shape("Harbor strip accent", L, sy, 0.06, sh, fill=BLUE))
    s.append(text("Harbor label", L + 0.22, sy, 1.0, sh,
                  [para([run("Harbor", 10, BLUE, SEMI, spc=150, caps=True)])], anchor="ctr"))
    s.append(text("Harbor text", L + 1.2, sy, R - L - 1.35, sh, [para([
        run("Execution infrastructure beneath every task: isolated containers, agent runs, a separate "
            "verifier and result collection.", 10, INK, REG)])], anchor="ctr"))

    # ----- Legend -----
    ly = 5.0
    s.append(status_dot("Legend full", L, ly + 0.045, True, d=0.09))
    s.append(text("Legend full text", L + 0.16, ly, 2.6, 0.18,
                  [para([run("Demonstrated on Pallets/Click 8.5.1", 8.5, MUTED, REG)])], anchor="ctr"))
    s.append(status_dot("Legend partial", L + 2.6, ly + 0.045, False, d=0.09))
    s.append(text("Legend partial text", L + 2.76, ly, R - L - 2.76, 0.18, [para([
        run("Partly demonstrated: some parts shown only on fixture repositories or offline replay",
            8.5, MUTED, REG)])], anchor="ctr"))
    return s


def main(src: str, out: str) -> None:
    tmp = Path(tempfile.mkdtemp())
    with zipfile.ZipFile(src) as z:
        z.extractall(tmp)
    slide = tmp / "ppt/slides/slide4.xml"
    xml = slide.read_text(encoding="utf-8")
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
