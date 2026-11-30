"""Build the estimated-implementation-cost slide (template slide 9) of the Crucible deck. Revision 2: decluttered.

Reads a deck and replaces only ppt/slides/slide9.xml.
Figures come from Crucible's cost ledgers, factory summaries and agent results (see slide-09-content.md).
Usage: python build_slide9.py <in.pptx> <out.pptx>
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import build_slide2 as b2  # noqa: E402
from build_slide2 import (  # noqa: E402
    BLUE, BODY, BOLD, CELL_TEXT, INK, L, MUTED, ORANGE, ORANGE_TEXT, R, REG, SEMI, WHITE, para, run, shape, text,
)
from build_slide5 import LIGHT_ORANGE, label  # noqa: E402
from slide_common import header, replace_slide  # noqa: E402

b2._id[0] = 1000
LINE = "DADDE3"


def tag(s, n, x, y, t, fill="E6F0FA", color=BLUE):
    w = 0.16 + len(t) * 0.062
    s.append(shape(f"{n} tag", x, y, w, 0.22, fill=fill, radius=0.04))
    s.append(text(f"{n} tag text", x, y, w, 0.22, [para([run(t, 7, color, SEMI, spc=60, caps=True)], align="ctr")],
                  anchor="ctr"))


def card(s, n, x, y, w, h, num, icon, title, desc, value, note, warm=False):
    s.append(shape(f"{n} card", x, y, w, h, fill=WHITE, line=ORANGE if warm else LINE,
                   lw=1.25 if warm else 0.75, radius=0.07))
    pad, d = 0.22, 0.46
    s.append(shape(f"{n} icon", x + pad, y + 0.24, d, d, fill=ORANGE if warm else INK, geom="ellipse"))
    s.append(label(f"{n} icon text", x + pad, y + 0.24, d, d, icon, 10.5, WHITE, SEMI, align="ctr"))
    s.append(label(f"{n} num", x + w - pad - 0.4, y + 0.24, 0.4, d, num, 9, ORANGE_TEXT if warm else MUTED, SEMI,
                   align="r"))
    s.append(text(f"{n} title", x + pad, y + 0.86, w - 2 * pad, 0.3,
                  [para([run(title, 14, INK, BOLD, bold=True, spc=-10)])], anchor="ctr"))
    s.append(text(f"{n} desc", x + pad, y + 1.16, w - 2 * pad, 0.24, [para([run(desc, 9.5, BODY, REG)])], anchor="ctr"))
    s.append(text(f"{n} value", x + pad, y + 1.42, w - 2 * pad, 0.46,
                  [para([run(value, 26, INK, BOLD, bold=True, spc=-20)])], anchor="ctr"))
    tag(s, n, x + pad, y + 1.9, "Actual")
    s.append(text(f"{n} note", x + pad, y + 2.16, w - 2 * pad, 0.24, [para(note)], anchor="ctr"))


def build_shapes() -> list[str]:
    s: list[str] = []
    header(s, "Estimated implementation cost",
           [("Cost-efficient by design. ", INK), ("Measurable", ORANGE), (" by execution.", INK)],
           "Open-source tools, controlled model usage and reusable environments keep costs manageable.")

    top, h, gap = 1.9, 2.52, 0.22
    w = (R - L - 3 * gap) / 4
    xs = [L + k * (w + gap) for k in range(4)]
    card(s, "C1", xs[0], top, w, h, "01", "</>", "Core software", "Python, Git, pytest, Harbor",
         "$0", [run("in licence fees", 9, MUTED, REG)])
    card(s, "C2", xs[1], top, w, h, "02", "AI", "AI model usage", "Budget-gated API calls",
         "$0.00", [run("Future use: ", 9, MUTED, REG), run("not yet measured", 9, ORANGE_TEXT, SEMI)], warm=True)
    card(s, "C3", xs[2], top, w, h, "03", "▶", "Execution", "Docker + Harbor trials",
         "13.7 min", [run("15 trials, all run locally", 9, MUTED, REG)])
    card(s, "C4", xs[3], top, w, h, "04", ">_", "Dev & operations", "One workstation, local disk",
         "0.3 GB", [run("build output + evidence", 9, MUTED, REG)])

    # ----- cost controls: one clean row -----
    sy, sh = top + h + 0.16, 0.48
    s.append(shape("Controls panel", L, sy, R - L, sh, fill=INK, radius=0.08))
    s.append(label("Controls label", L + 0.24, sy, 1.4, sh, "COST CONTROLS", 8, LIGHT_ORANGE, SEMI))
    items = ["Budget cap", "Response caching", "Offline replay", "Reusable Docker image", "Capped Harbor trials"]
    ix = L + 1.6
    weights = [len(t) + 6 for t in items]
    unit = (R - 0.1 - ix) / sum(weights)
    for k, t in enumerate(items):
        iw = weights[k] * unit
        s.append(text(f"Control {k}", ix, sy, iw, sh, [para([
            run("● ", 7, LIGHT_ORANGE, SEMI), run(t, 10, WHITE, SEMI)])], anchor="ctr"))
        ix += iw

    s.append(text("Footer", L, sy + sh + 0.08, R - L, 0.2, [para([
        run("Not counted: ", 8, BODY, SEMI),
        run("organiser credits (none confirmed) · team time · hardware and electricity.", 8, MUTED, REG),
    ])], anchor="ctr"))
    return s


if __name__ == "__main__":
    replace_slide(sys.argv[1], sys.argv[2], 9, build_shapes)
