"""Build the technology-stack slide (template slide 8) of the Crucible deck. Revision 2: decluttered.

Reads a deck and replaces only ppt/slides/slide8.xml.
Versions come from crucible/pyproject.toml, uv.lock and the task Dockerfiles.
Usage: python build_slide_tech.py <in.pptx> <out.pptx>
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import build_slide2 as b2  # noqa: E402
from build_slide2 import (  # noqa: E402
    BLUE, BODY, BOLD, CELL_TEXT, INK, L, MUTED, ORANGE, ORANGE_TEXT, R, REG, SEMI, WHITE, para, run, shape, text,
)
from build_slide5 import LIGHT_ORANGE, conn, label  # noqa: E402
from slide_common import header, replace_slide  # noqa: E402

b2._id[0] = 900
LINE = "DADDE3"


def card(s, n, x, y, w, h, num, group, icon, name, line, extra, style="light"):
    fill, border, tc, sc, gc, ic_fill, ic_c = {
        "light": (WHITE, LINE, INK, BODY, MUTED, INK, WHITE),
        "ink": (INK, None, WHITE, CELL_TEXT, LIGHT_ORANGE, WHITE, INK),
        "blue": (BLUE, None, WHITE, "DCEAF7", "DCEAF7", WHITE, BLUE),
        "warm": (WHITE, ORANGE, INK, BODY, ORANGE_TEXT, ORANGE, WHITE),
    }[style]
    s.append(shape(f"{n} card", x, y, w, h, fill=fill, line=border, lw=1.25 if style == "warm" else 0.75, radius=0.07))
    pad = 0.22
    d = 0.46
    s.append(shape(f"{n} icon", x + pad, y + 0.24, d, d, fill=ic_fill, geom="ellipse"))
    s.append(label(f"{n} icon text", x + pad, y + 0.24, d, d, icon, 10.5, ic_c, SEMI, align="ctr"))
    s.append(text(f"{n} group", x + pad + d + 0.14, y + 0.24, w - 2 * pad - d - 0.14, d, [
        para([run(group, 8, gc, SEMI, spc=40, caps=True)], ln=110)], anchor="ctr"))
    s.append(text(f"{n} name", x + pad, y + 0.88, w - 2 * pad, 0.36,
                  [para([run(name, 17, tc, BOLD, bold=True, spc=-15)])], anchor="ctr"))
    s.append(text(f"{n} line", x + pad, y + 1.28, w - 2 * pad, 0.46, [para([run(line, 10, sc, REG)], ln=105)]))
    s.append(text(f"{n} extra", x + pad, y + h - 0.42, w - 2 * pad, 0.24,
                  [para([run(extra, 8.5, gc, SEMI)])], anchor="ctr"))


def build_shapes() -> list[str]:
    s: list[str] = []
    header(s, "Technologies used in the solution",
           [("A purpose-built stack for ", INK), ("trustworthy", ORANGE), (" coding-task evaluation.", INK)],
           "Python-based repository intelligence, adversarial test engineering and Harbor-powered execution.")

    top, h, gap = 1.9, 2.12, 0.3
    w = (R - L - 3 * gap) / 4
    xs = [L + k * (w + gap) for k in range(4)]
    card(s, "C1", xs[0], top, w, h, "01", "Core engineering", "Py", "Python 3.12",
         "The whole engine, standard library first.", "uv 0.8.19 · PyYAML 6.0.3", style="ink")
    card(s, "C2", xs[1], top, w, h, "02", "Repository intelligence", "git", "Git + AST",
         "Exact-commit snapshots, line-level facts.", "Python ast · git")
    card(s, "C3", xs[2], top, w, h, "03", "Test engineering", "≠", "pytest 8.3.3",
         "Tests proven against deliberately wrong code.", "Mutation · wrong twins", style="warm")
    card(s, "C4", xs[3], top, w, h, "04", "Execution", "H", "Harbor 0.26.0",
         "Isolated trials with a separate verifier.", "Docker · Harbor 0.25.0 for click", style="blue")
    for k in range(3):
        ax = xs[k] + w
        s.append(conn(f"Flow {k}", ax + 0.05, top + h / 2, ax + gap - 0.05, top + h / 2, INK, lw=1.5))

    # ----- AI orchestration strip -----
    sy, sh = top + h + 0.2, 0.78
    s.append(shape("C5 strip", L, sy, R - L, sh, fill="F7F8FA", radius=0.08))
    s.append(text("C5 label", L + 0.24, sy, 1.9, sh, [
        para([run("05  AI orchestration", 8, MUTED, SEMI, spc=60, caps=True)]),
        para([run("Model-agnostic, budget-gated", 10, INK, SEMI)], before=3)], anchor="ctr"))
    items = [(True, "Provider interface", "budget guard + cost ledger"),
             (True, "Offline replay", "reproducible, $0 re-runs"),
             (True, "Local test agent", "Ollama, run on click tasks"),
             (False, "Live models", "plug-in ready, not yet used")]
    ix = L + 2.3
    iw = (R - 0.15 - ix) / 4
    for k, (used, t, sub) in enumerate(items):
        xx = ix + k * iw
        s.append(text(f"C5 item {k}", xx, sy, iw - 0.1, sh, [
            para([run("● " if used else "○ ", 10, BLUE if used else MUTED, SEMI),
                  run(t, 11, INK if used else MUTED, SEMI)]),
            para([run(sub, 9, MUTED, REG)], before=2)], anchor="ctr"))

    s.append(text("Legend", L, sy + sh + 0.1, R - L, 0.2, [para([
        run("●", 8, BLUE, SEMI), run("  in use        ", 8, BODY, REG),
        run("○", 8, MUTED, SEMI), run("  ready, not yet used", 8, BODY, REG)])], anchor="ctr"))
    return s


if __name__ == "__main__":
    replace_slide(sys.argv[1], sys.argv[2], 8, build_shapes)
