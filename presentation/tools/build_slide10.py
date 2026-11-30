"""Build the deliverables slide (template slide 10) of the Crucible deck with live links.

Replaces ppt/slides/slide10.xml and updates ppt/slides/_rels/slide10.xml.rels
with clickable DrawingML hyperlinks and clear typography.
Usage: python build_slide10.py <in.pptx> <out.pptx>
"""

import os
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
    BLUE,
    BODY,
    BOLD,
    INK,
    L,
    MUTED,
    ORANGE,
    ORANGE_TEXT,
    R,
    REG,
    SEMI,
    WHITE,
    para,
    run,
    shape,
    text,
)
from build_slide5 import label  # noqa: E402
from slide_common import header  # noqa: E402

b2._id[0] = 1100
RULE = "E2E4E9"

ROWS = [
    (
        "01",
        "Runnable source code",
        "The crucible CLI, engine, and multi-provider LLM runtime.",
        "github.com/priyansh-narang2308/crucible ↗",
        "https://github.com/priyansh-narang2308/crucible",
        "rIdLink1",
        "9",
        "CLI commands",
    ),
    (
        "02",
        "Sample task packages",
        "Five click features as complete Harbor tasks with hidden tests.",
        "github.com/.../evidence/phase-a/build ↗",
        "https://github.com/priyansh-narang2308/crucible/tree/main/evidence/phase-a/build",
        "rIdLink2",
        "5",
        "Harbor tasks",
    ),
    (
        "03",
        "Validation evidence",
        "Cryptographic certificates: ref 1.0, empty patch 0.0, 99.1% mutants killed.",
        "github.com/.../evidence ↗",
        "https://github.com/priyansh-narang2308/crucible/tree/main/evidence",
        "rIdLink3",
        "1,497",
        "hashed evidence files",
    ),
    (
        "04",
        "Technical documentation",
        "Architecture breakdown, Harbor integration specs, and 16 phase reports.",
        "github.com/.../docs ↗",
        "https://github.com/priyansh-narang2308/crucible/tree/main/docs",
        "rIdLink4",
        "16",
        "reports",
    ),
    (
        "05",
        "Walkthrough demo & UI",
        "FastAPI + HTMX Workbench UI, live runner, and CLI pipeline walkthrough.",
        "localhost:8000 · crucible serve ↗",
        "https://github.com/priyansh-narang2308/crucible#crucible-workbench-ui",
        "rIdLink5",
        "8",
        "interactive UI views",
    ),
]


def link_run(text_val: str, rel_id: str, size: float, color: str, font: str = SEMI, bold: bool = False, spc: int = 0) -> str:
    b = ' b="1"' if bold else ' b="0"'
    return (
        f'<a:r><a:rPr lang="en-GB" sz="{int(size * 100)}"{b} i="0" spc="{spc}" dirty="0">'
        f'<a:solidFill><a:srgbClr val="{color}"/></a:solidFill>'
        f'<a:latin typeface="{font}"/><a:ea typeface="{font}"/><a:cs typeface="{font}"/><a:sym typeface="{font}"/>'
        f'<a:hlinkClick xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" r:id="{rel_id}"/>'
        f'</a:rPr><a:t>{escape(text_val)}</a:t></a:r>'
    )


def build_shapes() -> list[str]:
    s: list[str] = []
    header(
        s,
        "Deliverables",
        [("Everything needed to ", INK), ("run, inspect and verify", ORANGE), (" Crucible.", INK)],
        "Each deliverable maps directly to an official Track 1 requirement, complete with verifiable artifacts and links.",
    )

    top, rh = 1.86, 0.64
    d = 0.42
    for k, (num, title, desc, link_text, _url, rel_id, metric, unit) in enumerate(ROWS):
        y = top + k * rh
        accent = k == 2
        if k:
            s.append(shape(f"Row rule {k}", L, y, R - L, 0.0001, line=RULE, lw=0.75))
        cy = y + (rh - d) / 2
        s.append(shape(f"Row {k} dot", L, cy, d, d, fill=ORANGE if accent else INK, geom="ellipse"))
        s.append(label(f"Row {k} num", L, cy, d, d, num, 10, WHITE, SEMI, align="ctr"))
        s.append(
            text(
                f"Row {k} title",
                L + 0.58,
                y,
                2.45,
                rh,
                [para([run(title, 13.5, INK, BOLD, bold=True, spc=-10)])],
                anchor="ctr",
            )
        )
        s.append(
            text(
                f"Row {k} desc",
                L + 3.10,
                y,
                4.45,
                rh,
                [
                    para([run(desc, 9.5, BODY, REG)], ln=100),
                    para([link_run(link_text, rel_id, 9.0, BLUE, SEMI, bold=True)], before=2, ln=100),
                ],
                anchor="ctr",
            )
        )
        s.append(
            text(
                f"Row {k} metric",
                R - 1.85,
                y,
                1.85,
                rh,
                [
                    para([run(metric, 17, ORANGE_TEXT if accent else INK, BOLD, bold=True, spc=-15)], align="r"),
                    para([run(unit, 8, MUTED, REG)], align="r"),
                ],
                anchor="ctr",
            )
        )

    # Footer with repo link
    footer_y = top + 5 * rh + 0.10
    s.append(
        text(
            "Footer",
            L,
            footer_y,
            R - L,
            0.22,
            [
                para(
                    [
                        run("Target repository: ", 8, BODY, SEMI),
                        run("pallets/click 8.5.1, commit cf19179e · verified on Harbor 0.25.0 & 0.26.0 · ", 8, MUTED, REG),
                        run("GitHub: ", 8, BODY, SEMI),
                        link_run("https://github.com/priyansh-narang2308/crucible ↗", "rIdLinkFooter", 8, BLUE, SEMI, bold=True),
                    ]
                )
            ],
            anchor="ctr",
        )
    )
    return s


def replace_slide10(src: str, out: str) -> None:
    """Copy src to out, replacing slide10.xml shapes and updating slide10.xml.rels."""
    tmp = Path(tempfile.mkdtemp())
    with zipfile.ZipFile(src) as z:
        z.extractall(tmp)

    # 1. Update relationships in slide10.xml.rels
    rels_file = tmp / "ppt/slides/_rels/slide10.xml.rels"
    rels_xml = rels_file.read_text(encoding="utf-8")
    
    # Clean any previous link relationships
    rels_xml = re.sub(r'<Relationship Id="rIdLink[^"]*"[^>]*/>', "", rels_xml)
    
    link_rels = []
    for _num, _title, _desc, _link_text, url, rel_id, _m, _u in ROWS:
        link_rels.append(
            f'<Relationship Id="{rel_id}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink" Target="{escape(url)}" TargetMode="External"/>'
        )
    link_rels.append(
        '<Relationship Id="rIdLinkFooter" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink" Target="https://github.com/priyansh-narang2308/crucible" TargetMode="External"/>'
    )
    
    rels_xml = rels_xml.replace("</Relationships>", "".join(link_rels) + "</Relationships>")
    rels_file.write_text(rels_xml, encoding="utf-8")

    # 2. Update shapes in slide10.xml
    slide_file = tmp / "ppt/slides/slide10.xml"
    xml = slide_file.read_text(encoding="utf-8")
    pic = re.search(r"<p:pic>.*?</p:pic>", xml, re.S).group(0)
    bar = next(m for m in re.findall(r"<p:sp>.*?</p:sp>", xml, re.S) if "gradFill" in m)
    head = xml[: xml.index("<p:pic>")]
    tail = xml[xml.index("</p:spTree>") :]
    
    shapes_xml = "".join(build_shapes())
    slide_file.write_text(head + pic + bar + shapes_xml + tail, encoding="utf-8")

    # 3. Zip back up
    out_p = Path(out).resolve()
    if out_p.exists():
        out_p.unlink()
    subprocess.run(["zip", "-XrDyq", str(out_p), "."], cwd=tmp, check=True)
    shutil.rmtree(tmp)
    print("Successfully built and wrote slide 10 to", out_p)


if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("Usage: python build_slide10.py <in.pptx> <out.pptx>")
        sys.exit(1)
    replace_slide10(sys.argv[1], sys.argv[2])
