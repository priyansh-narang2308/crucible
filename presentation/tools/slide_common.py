"""Shared header and slide-replacement helpers for slides 8-10 of the Crucible deck."""

import re
import shutil
import subprocess
import tempfile
import zipfile
from pathlib import Path

from build_slide2 import BLUE, BODY, BOLD, ORANGE, L, R, REG, SEMI, para, run, shape, text


def header(s, eyebrow, headline, support):
    """Eyebrow with gradient accent, a 22 pt headline (list of (text, color)) and one supporting line."""
    s.append(shape("Title accent", L, 0.865, 0.26, 0.04, fill=("grad", BLUE, ORANGE)))
    s.append(text("Title", L + 0.36, 0.79, 6.5, 0.2,
                  [para([run(eyebrow, 10, BLUE, SEMI, spc=150, caps=True)])], anchor="ctr"))
    s.append(text("Headline", L, 1.02, R - L, 0.4,
                  [para([run(t, 22, c, BOLD, bold=True, spc=-30) for t, c in headline])], anchor="ctr"))
    s.append(text("Supporting line", L, 1.44, R - L, 0.24, [para([run(support, 11, BODY, REG)])], anchor="ctr"))


def replace_slide(src: str, out: str, n: int, build) -> None:
    """Copy src to out, replacing ppt/slides/slide{n}.xml's shapes; keeps the header picture and gradient bar."""
    tmp = Path(tempfile.mkdtemp())
    with zipfile.ZipFile(src) as z:
        z.extractall(tmp)
    slide = tmp / f"ppt/slides/slide{n}.xml"
    xml = slide.read_text(encoding="utf-8")
    pic = re.search(r"<p:pic>.*?</p:pic>", xml, re.S).group(0)
    bar = next(m for m in re.findall(r"<p:sp>.*?</p:sp>", xml, re.S) if "gradFill" in m)
    head = xml[: xml.index("<p:pic>")]
    tail = xml[xml.index("</p:spTree>"):]
    slide.write_text(head + pic + bar + "".join(build()) + tail, encoding="utf-8")
    out_p = Path(out).resolve()
    if out_p.exists():
        out_p.unlink()
    subprocess.run(["zip", "-XrDyq", str(out_p), "."], cwd=tmp, check=True)
    shutil.rmtree(tmp)
    print("wrote", out_p)
