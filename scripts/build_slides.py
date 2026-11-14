"""Build slides/presentation.pptx from results/credit.json and results/figures: one claim and one figure per slide.
Claims, figures and support numbers come from build_draft_report.SLIDES and slide_support(), so the deck, the slides
outline and the draft report cannot disagree. Key paths for every number are in the speaker notes. Saved with fixed
timestamps so a rebuild gives identical bytes."""
import io
import json
import sys
import zipfile
from datetime import datetime
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.util import Emu, Inches, Pt

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import build_draft_report as dr  # noqa: E402
from src.inputs import Assumptions  # noqa: E402

INK, INK_2 = RGBColor(0x0B, 0x0B, 0x0B), RGBColor(0x52, 0x51, 0x4E)
W, H = Inches(13.333), Inches(7.5)


def _text(slide, left, top, width, height, text, size, color, bold=False):
    box = slide.shapes.add_textbox(left, top, width, height)
    tf = box.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.text = text
    p.font.size, p.font.bold, p.font.color.rgb = Pt(size), bold, color
    return box


def _picture(slide, path, top, max_w, max_h):
    pic = slide.shapes.add_picture(str(path), 0, top)
    scale = min(max_w / pic.width, max_h / pic.height)
    pic.width, pic.height = int(pic.width * scale), int(pic.height * scale)
    pic.left = int((W - pic.width) / 2)
    return pic


def build(c, fig_dir, stamp):
    prs = Presentation()
    prs.slide_width, prs.slide_height = W, H
    blank = prs.slide_layouts[6]
    support = dr.slide_support(c)
    n = len(dr.SLIDES)
    for i, ((title, claim, fig), (line, keys)) in enumerate(zip(dr.SLIDES, support), 1):
        s = prs.slides.add_slide(blank)
        _text(s, Inches(0.5), Inches(0.3), Inches(12.3), Inches(0.5), f"{i}/{n}  {title}", 14, INK_2)
        _text(s, Inches(0.5), Inches(0.7), Inches(12.3), Inches(0.9), claim, 26, INK, bold=True)
        _picture(s, fig_dir / fig, Inches(1.75), Inches(12.3), Inches(4.75))
        _text(s, Inches(0.5), Inches(6.6), Inches(12.3), Inches(0.6), line, 14, INK_2)
        if i == 1:
            _text(s, Inches(0.5), Inches(7.05), Inches(12.3), Inches(0.35),
                  "Ma'aden capex financing stress test. INDENG 174. Model output, not a forecast.", 11, INK_2)
        s.notes_slide.notes_text_frame.text = f"Figure: results/figures/{fig}\nKeys (results/credit.json): {keys}"
    cp = prs.core_properties
    cp.title, cp.author, cp.last_modified_by = "Ma'aden capex financing stress test", "", ""
    cp.created = cp.modified = stamp
    cp.revision = 1
    return prs


def save_deterministic(prs, path, stamp):
    buf = io.BytesIO()
    prs.save(buf)
    out = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(buf.getvalue())) as zin, zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zout:
        for item in sorted(zin.infolist(), key=lambda z: z.filename):
            info = zipfile.ZipInfo(item.filename, date_time=stamp.timetuple()[:6])
            info.compress_type = zipfile.ZIP_DEFLATED
            zout.writestr(info, zin.read(item.filename))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(out.getvalue())


def main():
    c = json.loads((ROOT / "results" / "credit.json").read_text())
    stamp = datetime.fromisoformat(Assumptions().str("price_anchor_date"))
    prs = build(c, ROOT / "results" / "figures", stamp)
    out = ROOT / "slides" / "presentation.pptx"
    save_deterministic(prs, out, stamp)
    print(f"wrote {out.relative_to(ROOT)} ({len(prs.slides)} slides)")


if __name__ == "__main__":
    main()
