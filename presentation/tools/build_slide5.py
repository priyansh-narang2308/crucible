"""Build slide 5 (Architecture and end-to-end flow) of the Crucible deck.

Reads the deck carrying the approved slides 2-4 and replaces only ppt/slides/slide5.xml.
Usage: python build_slide5.py <in.pptx> <out.pptx>
"""

import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

sys.path.insert(0, str(Path(__file__).parent))
import build_slide2 as b2  # noqa: E402
from build_slide2 import (  # noqa: E402
    BLUE, BODY, BOLD, CELL, CELL_TEXT, E, INK, L, MUTED, ORANGE, ORANGE_TEXT, PANEL, R, REG, RULE, SEMI,
    WHITE, para, path_shape, run, shape, text,
)

b2._id[0] = 600

CARD = "F7F8FA"
CARD_LINE = "DADDE3"
HARBOR_FILL = "EAF2FA"
KEY_FILL = "2B1E13"
LIGHT_BLUE = "86B9E8"
LIGHT_ORANGE = "F2A866"


def conn(name, x1, y1, x2, y2, color, lw=1.0, dash=None, head=True):
    """Straight connector from (x1,y1) to (x2,y2), any direction."""
    i = b2.nid()
    flip = (' flipH="1"' if x2 < x1 else "") + (' flipV="1"' if y2 < y1 else "")
    d = f'<a:prstDash val="{dash}"/>' if dash else ""
    tail = '<a:tailEnd type="triangle" w="med" len="med"/>' if head else ""
    return (
        f'<p:cxnSp><p:nvCxnSpPr><p:cNvPr id="{i}" name="{escape(name)}"/><p:cNvCxnSpPr/><p:nvPr/></p:nvCxnSpPr>'
        f'<p:spPr><a:xfrm{flip}><a:off x="{E(min(x1, x2))}" y="{E(min(y1, y2))}"/>'
        f'<a:ext cx="{E(abs(x2 - x1))}" cy="{E(abs(y2 - y1))}"/></a:xfrm>'
        f'<a:prstGeom prst="straightConnector1"><a:avLst/></a:prstGeom>'
        f'<a:ln w="{int(lw * 12700)}"><a:solidFill><a:srgbClr val="{color}"/></a:solidFill>{d}<a:round/>{tail}</a:ln>'
        "</p:spPr></p:cxnSp>"
    )


def zone(name, x, y, w, h, fill=None, line=CARD_LINE, lw=0.75, dash=None, radius=0.07):
    """A rounded box whose outline may be dashed (trust boundary)."""
    xml = shape(name, x, y, w, h, fill=fill, line=line, lw=lw, radius=radius)
    if dash:
        xml = xml.replace("<a:round/></a:ln>", f'<a:prstDash val="{dash}"/><a:round/></a:ln>', 1)
    return xml


def label(name, x, y, w, h, t, size=8, color=BODY, font=REG, align="l", anchor="ctr", ln=100):
    return text(name, x, y, w, h, [para([run(t, size, color, font)], align=align, ln=ln)], anchor=anchor)


# ---------- evidence markers: one per component, never per stage ----------
CLICK, FIXTURE, REPLAY = "click", "fixture", "replay"


def marker(name, kind, x, y, color=BLUE, d=0.085):
    """Filled dot = ran on Pallets/Click 8.5.1; ring = fixture repos only; diamond = offline replay only."""
    if kind == CLICK:
        return shape(name, x, y, d, d, fill=color, geom="ellipse")
    if kind == FIXTURE:
        return shape(name, x, y, d, d, line=color, lw=1.25, geom="ellipse")
    return shape(name, x - 0.01, y - 0.01, d + 0.02, d + 0.02, line=color, lw=1.25, geom="diamond")


def lock(name, x, y, s, color):
    return [
        path_shape(f"{name} shackle", x, y, s, s, 24, 24, [("M", 7.5, 11), ("L", 7.5, 7.5), ("L", 9.5, 4.5),
                                                            ("L", 14.5, 4.5), ("L", 16.5, 7.5), ("L", 16.5, 11)],
                   color, lw=1.1),
        shape(f"{name} body", x + 5 / 24 * s, y + 11 / 24 * s, 14 / 24 * s, 10 / 24 * s, fill=color, radius=0.01),
    ]


def zone_header(s, n, x, y, w, num, title, dark=False):
    s.append(label(f"{n} number", x, y, 0.3, 0.2, num, 9, LIGHT_ORANGE if dark else BLUE, SEMI, anchor="t"))
    s.append(text(f"{n} title", x + 0.3, y - 0.02, w - 0.3, 0.42,
                  [para([run(title, 11, WHITE if dark else INK, SEMI)], ln=92)]))


def box(s, n, x, y, w, h, t, kind, fill=WHITE, line=CARD_LINE, color=INK, mcolor=BLUE, lw=0.75, dash=None,
        size=8.5, align="l"):
    """A component box: label left (or centred), evidence marker tucked into the top-right corner."""
    s.append(zone(f"{n} box", x, y, w, h, fill=fill, line=line, lw=lw, dash=dash, radius=0.06))
    tx_, tw_ = (x + 0.1, w - 0.3) if align == "l" else (x + 0.04, w - 0.08)
    s.append(text(f"{n} text", tx_, y, tw_, h,
                  [para([run(t, size, color, SEMI)], align=align, ln=92)], anchor="ctr"))
    if kind:
        s.append(marker(f"{n} marker", kind, x + w - 0.13, y + 0.05, mcolor, d=0.07))


def build_shapes() -> list[str]:
    s: list[str] = []

    # ----- header -----
    s.append(shape("Title accent", L, 0.865, 0.26, 0.04, fill=("grad", BLUE, ORANGE)))
    s.append(text("Title", L + 0.36, 0.79, 6.0, 0.2,
                  [para([run("Architecture and end-to-end flow", 10, BLUE, SEMI, spc=150, caps=True)])],
                  anchor="ctr"))
    s.append(text("Headline", L, 1.02, R - L, 0.4, [para([
        run("From repository to ", 22, INK, BOLD, bold=True, spc=-30),
        run("evidence-backed", 22, ORANGE, BOLD, bold=True, spc=-30),
        run(" coding benchmark.", 22, INK, BOLD, bold=True, spc=-30),
    ])], anchor="ctr"))
    s.append(label("Supporting line", L, 1.44, R - L, 0.22,
                   "An integrated pipeline that generates, challenges and evaluates feature-development tasks "
                   "through Harbor.", 10, BODY))

    top, bot = 1.82, 4.86
    h = bot - top
    g = 0.2
    widths = [1.55, 1.95, 2.5, 2.5]
    xs, x = [], L
    for w in widths:
        xs.append(x)
        x += w + g
    oh = 0.36
    oy = bot - 0.14 - oh          # bottom row: every zone's output sits here
    fy = oy + oh / 2               # main flow line
    c0 = top + 0.66                # content starts below the (possibly two-line) zone title

    # ===== 01 Repository Intelligence =====
    x0, w0 = xs[0], widths[0]
    s.append(zone("Z1 card", x0, top, w0, h, fill=CARD))
    zone_header(s, "Z1", x0 + 0.12, top + 0.13, w0 - 0.2, "01", "Repository Intelligence")
    px, pw = x0 + 0.12, w0 - 0.24
    rows = ["Intake", "Profiling", "Feature discovery"]
    ph = 0.36
    gap = (oy - c0 - 3 * ph) / 3
    y = c0
    for k, t in enumerate(rows):
        box(s, f"Z1 p{k}", px, y, pw, ph, t, CLICK)
        nxt = y + ph + gap
        s.append(conn(f"Z1 down {k}", px + pw / 2, y + ph + 0.03, px + pw / 2, nxt - 0.03, BLUE))
        y = nxt
    box(s, "Z1 contract", px, oy, pw, oh, "Approved contract", CLICK, line=ORANGE, lw=1.1)
    s.append(label("Z1 human", px + pw / 2 + 0.07, oy - gap + 0.02, pw / 2, gap - 0.04, "human review", 7.5,
                   ORANGE_TEXT, SEMI))

    # ===== 02 Independent Task Construction =====
    x1, w1 = xs[1], widths[1]
    s.append(zone("Z2 card", x1, top, w1, h, fill=CARD))
    zone_header(s, "Z2", x1 + 0.12, top + 0.13, w1 - 0.2, "02", "Independent Task Construction")
    bx, bw = x1 + 0.3, w1 - 0.5
    ay, ah = c0, 0.72
    by_, bh = ay + ah + 0.14, 0.9
    branches = (("A", ay, ah, "Reference Builder", ["public contract only", "no hidden tests"]),
                ("B", by_, bh, "Test Builder", ["feature + negative tests", "regression guard",
                                                 "no reference code"]))
    for tag, yy, hh, ttl, lines in branches:
        s.append(zone(f"Z2 {tag}", bx, yy, bw, hh, fill=WHITE, line=BLUE, lw=1.0, dash="dash"))
        s.append(label(f"Z2 {tag} title", bx + 0.1, yy + 0.06, bw - 0.3, 0.22, f"{tag} · {ttl}", 8.5, INK, SEMI))
        s.append(marker(f"Z2 {tag} marker", REPLAY, bx + bw - 0.17, yy + 0.09, d=0.08))
        for k, ln_ in enumerate(lines):
            s.append(label(f"Z2 {tag} line {k}", bx + 0.1, yy + 0.3 + k * 0.18, bw - 0.16, 0.18, ln_, 8,
                           MUTED if ln_.startswith(("no ", "public")) else BODY))
    a_mid, b_mid = ay + ah / 2, by_ + bh / 2
    sx = x1 + 0.15
    s.append(conn("Z2 split", sx, fy, sx, a_mid, BLUE, head=False))
    s.append(conn("Z2 to A", sx, a_mid, bx - 0.02, a_mid, BLUE))
    s.append(conn("Z2 to B", sx, b_mid, bx - 0.02, b_mid, BLUE))
    ax_, aw = bx + 0.2, bw - 0.2
    box(s, "Z2 assembly", ax_, oy, aw, oh, "Task assembly", CLICK, fill=INK, line=None, color=WHITE,
        mcolor=LIGHT_BLUE, align="ctr")
    mx = bx + bw + 0.09
    jy = oy - 0.1
    s.append(conn("Z2 merge A", bx + bw, a_mid, mx, a_mid, BLUE, head=False))
    s.append(conn("Z2 merge B", bx + bw, b_mid, mx, b_mid, BLUE, head=False))
    s.append(conn("Z2 merge bus", mx, a_mid, mx, jy, BLUE, head=False))
    s.append(conn("Z2 merge across", mx, jy, ax_ + aw / 2, jy, BLUE, head=False))
    s.append(conn("Z2 merge in", ax_ + aw / 2, jy, ax_ + aw / 2, oy - 0.02, BLUE))

    # ===== 03 Adversarial Certification =====
    x2, w2 = xs[2], widths[2]
    s.append(zone("Z3 panel", x2, top, w2, h, fill=PANEL, line=ORANGE, lw=2.0, radius=0.09))
    zone_header(s, "Z3", x2 + 0.16, top + 0.13, w2 - 0.3, "03", "Adversarial Certification", dark=True)
    nw, nh = 0.92, 0.46
    lx0, lx1 = x2 + 0.16, x2 + w2 - 0.16 - nw
    ly0 = c0 - 0.06
    ly1 = ly0 + nh + 0.26
    dark = dict(fill=CELL, line="3A3E4A", color=WHITE, mcolor=LIGHT_BLUE, lw=1.0)
    box(s, "Z3 twin", lx0, ly0, nw, nh, "Wrong twins + mutants", CLICK,
        **{**dark, "fill": KEY_FILL, "line": ORANGE})
    box(s, "Z3 run", lx1, ly0, nw, nh, "Test execution", CLICK, **dark)
    box(s, "Z3 attr", lx1, ly1, nw, nh, "Attribution", CLICK, **dark)
    box(s, "Z3 repair", lx0, ly1, nw, nh, "Bounded repair", FIXTURE, **dark)
    s.append(conn("Z3 twin-run", lx0 + nw + 0.03, ly0 + nh / 2, lx1 - 0.03, ly0 + nh / 2, LIGHT_ORANGE, lw=1.25))
    s.append(conn("Z3 run-attr", lx1 + nw / 2, ly0 + nh + 0.03, lx1 + nw / 2, ly1 - 0.03, LIGHT_ORANGE, lw=1.25))
    s.append(conn("Z3 attr-repair", lx1 - 0.03, ly1 + nh / 2, lx0 + nw + 0.03, ly1 + nh / 2, LIGHT_ORANGE,
                  lw=1.25))
    s.append(conn("Z3 revalidate", lx0 + nw / 2, ly1 - 0.03, lx0 + nw / 2, ly0 + nh + 0.03, LIGHT_ORANGE,
                  lw=1.25, dash="sysDot"))
    s.append(label("Z3 revalidate label", lx0 + nw / 2 + 0.07, ly0 + nh + 0.05, 0.9, 0.22, "revalidate", 8,
                   LIGHT_ORANGE))
    zy, zh = ly1 + nh + 0.2, 0.36
    box(s, "Z3 freeze", lx0, zy, nw, zh, "Freeze tests", FIXTURE, **dark)
    s.append(conn("Z3 repair-freeze", lx0 + 0.2, ly1 + nh + 0.03, lx0 + 0.2, zy - 0.03, CELL_TEXT, lw=1.1))
    s.append(zone("Z3 holdout", lx1, zy, nw, zh, fill=KEY_FILL, line=LIGHT_ORANGE, lw=1.1, dash="dash", radius=0.06))
    s.extend(lock("Z3 lock", lx1 + 0.08, zy + 0.09, 0.22, LIGHT_ORANGE))
    s.append(label("Z3 holdout text", lx1 + 0.33, zy, nw - 0.45, zh, "Sealed holdout", 8.5, WHITE, SEMI, ln=92))
    s.append(marker("Z3 holdout marker", FIXTURE, lx1 + nw - 0.15, zy + 0.07, LIGHT_BLUE, d=0.08))
    s.append(conn("Z3 freeze-holdout", lx0 + nw + 0.03, zy + zh / 2, lx1 - 0.03, zy + zh / 2, CELL_TEXT, lw=1.1))
    box(s, "Z3 decision", lx0, oy, w2 - 0.32, oh, "Evidence → certification decision", None, fill=CELL,
        line="3A3E4A", color=LIGHT_ORANGE, align="ctr")

    # ===== 04 Harbor Execution & Evidence =====
    x3, w3 = xs[3], widths[3]
    s.append(zone("Z4 zone", x3, top, w3, h, fill=HARBOR_FILL, line=BLUE, lw=1.5, radius=0.09))
    zone_header(s, "Z4", x3 + 0.14, top + 0.13, w3 - 0.9, "04", "Harbor Execution & Evidence")
    s.append(label("Z4 harbor tag", x3 + w3 - 0.84, top + 0.13, 0.7, 0.2, "HARBOR", 8.5, BLUE, SEMI, align="r",
                   anchor="t"))
    ix, iw = x3 + 0.14, w3 - 0.28
    sy, sh_ = c0, 0.74
    s.append(zone("Z4 sandbox", ix, sy, iw, sh_, fill=WHITE, line=BLUE, lw=1.0, dash="dash"))
    s.append(label("Z4 sandbox title", ix + 0.12, sy + 0.05, iw - 0.2, 0.22, "Evaluated agent", 8.5, INK, SEMI))
    s.append(label("Z4 sandbox note", ix + iw - 1.4, sy + 0.05, 1.28, 0.22, "instruction + repo only", 7.5, MUTED,
                   align="r"))
    cw_ = (iw - 0.24 - 0.12) / 3
    for k, a in enumerate(["Oracle", "Nop", "Agent"]):
        cx_ = ix + 0.12 + k * (cw_ + 0.06)
        box(s, f"Z4 chip {k}", cx_, sy + 0.31, cw_, 0.32, a, CLICK, fill=HARBOR_FILL, line=None, color=BLUE,
            align="ctr")
    vy, vh = sy + sh_ + 0.3, 0.62
    s.append(conn("Z4 patch", ix + 0.4, sy + sh_ + 0.03, ix + 0.4, vy - 0.03, BLUE, lw=1.75))
    s.append(label("Z4 patch label", ix + 0.5, sy + sh_ + 0.01, 1.4, 0.28, "patch only", 8.5, BLUE, SEMI))
    s.append(zone("Z4 verifier", ix, vy, iw, vh, fill=INK, line=None, radius=0.06))
    s.extend(lock("Z4 lock", ix + 0.12, vy + 0.08, 0.2, WHITE))
    s.append(label("Z4 verifier title", ix + 0.38, vy + 0.06, iw - 0.5, 0.24, "Trusted verifier", 8.5, WHITE, SEMI))
    for k, (t, kind) in enumerate([("hidden tests → reward", CLICK), ("separate container", FIXTURE)]):
        xx = ix + 0.14 + k * (iw / 2)
        s.append(marker(f"Z4 verifier marker {k}", kind, xx, vy + 0.41, LIGHT_BLUE, d=0.08))
        s.append(label(f"Z4 verifier line {k}", xx + 0.13, vy + 0.34, iw / 2 - 0.2, 0.22, t, 7.5, CELL_TEXT))
    s.append(conn("Z4 verifier-out", ix + iw / 2, vy + vh + 0.03, ix + iw / 2, oy - 0.03, BLUE, lw=1.25))
    ew = (iw - 0.12) / 3
    for k, (t, kind) in enumerate([("Rewards", CLICK), ("Regrading", FIXTURE), ("Certificate", FIXTURE)]):
        box(s, f"Z4 out {k}", ix + k * (ew + 0.06), oy, ew, oh, t, kind, align="ctr", size=8)

    # ----- zone-to-zone flow on one line -----
    s.append(conn("Flow 1-2", px + pw + 0.02, fy, sx, fy, INK, lw=1.5, head=False))
    s.append(conn("Flow 2-3", ax_ + aw + 0.02, fy, lx0 - 0.02, fy, INK, lw=1.5))
    tx = x3 + 0.07
    s.append(conn("Flow 3-4", lx0 + w2 - 0.32 + 0.02, fy, tx, fy, INK, lw=1.5, head=False))
    s.append(conn("Flow 3-4 up", tx, fy, tx, sy + sh_ / 2, INK, lw=1.5, head=False))
    s.append(conn("Flow 3-4 in", tx, sy + sh_ / 2, ix - 0.02, sy + sh_ / 2, INK, lw=1.5))

    # ----- legend -----
    ly = 5.04
    lx = L
    s.append(conn("Legend solid", lx, ly + 0.09, lx + 0.3, ly + 0.09, INK, lw=1.5))
    s.append(label("Legend solid text", lx + 0.36, ly, 0.75, 0.18, "Data flow", 8, MUTED))
    lx += 1.05
    s.append(conn("Legend dotted", lx, ly + 0.09, lx + 0.3, ly + 0.09, ORANGE, lw=1.25, dash="sysDot"))
    s.append(label("Legend dotted text", lx + 0.36, ly, 0.9, 0.18, "Feedback", 8, MUTED))
    lx += 1.02
    s.append(zone("Legend zone", lx, ly + 0.01, 0.3, 0.16, line=BLUE, lw=1.0, dash="dash", radius=0.03))
    s.append(label("Legend zone text", lx + 0.36, ly, 1.1, 0.18, "Trust boundary", 8, MUTED))
    lx += 1.4
    s.append(shape("Legend divider", lx - 0.14, ly + 0.01, 0.0125, 0.16, fill=RULE))
    for kind, t, wdt in ((CLICK, "Ran on Pallets/Click 8.5.1", 1.62), (FIXTURE, "Fixture repositories only", 1.58),
                         (REPLAY, "Offline replay only, no model called", 2.3)):
        s.append(marker(f"Legend {kind}", kind, lx, ly + 0.05, d=0.08))
        s.append(label(f"Legend {kind} text", lx + 0.15, ly, wdt - 0.15, 0.18, t, 8, MUTED))
        lx += wdt
    return s


def main(src: str, out: str) -> None:
    tmp = Path(tempfile.mkdtemp())
    with zipfile.ZipFile(src) as z:
        z.extractall(tmp)
    slide = tmp / "ppt/slides/slide5.xml"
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
