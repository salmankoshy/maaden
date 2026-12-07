"""Generated deliverables: every cited key resolves, required sections exist, the video script is speakable, and the
deck has one picture per slide and rebuilds to identical bytes."""
import json
import re
import sys
from datetime import datetime
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import build_draft_report as dr  # noqa: E402
import build_final_docs as fd  # noqa: E402
from src.inputs import Assumptions  # noqa: E402


@pytest.fixture(scope="module")
def c():
    return json.loads((ROOT / "results" / "credit.json").read_text())


def _resolve_all(c, text):
    paths = re.findall(r"`([^`]+)`", text)
    a = Assumptions()
    n = 0
    for p in paths:
        if p.startswith("assumptions.csv: "):
            m = re.match(r"assumptions\.csv: ([\w, ]+?)(?: \(([^)]+)\))?$", p)
            for key in m.group(1).split(", "):
                a.str(key, m.group(2) or "")
            n += 1
        elif p.split(".")[0].split("[")[0] in c:
            dr.resolve(c, p)
            n += 1
    return n


def test_final_report_sections_and_keys(c):
    t = fd.final_report(c)
    assert t.splitlines()[0].endswith("(DRAFT)")
    heads = [h[3:] for h in t.splitlines() if h.startswith("## ")]
    for h in ("Major design decisions", "Challenges", "What I learned", "Next steps", "How the software works",
              "Alternative approaches and trade-offs", "Experiment results", "Are the results physically reasonable?",
              "What running the experiments taught me", "Fit to the class and to IEOR", "Proposal promises", "Limitations", "How to run"):
        assert h in heads, h
    assert t.count("_REWRITE") >= 3
    assert _resolve_all(c, t) >= 60
    for b in dr.BETAS:
        assert f'by_beta["{b}"]' in t


def test_credit_memo_footnotes_resolve_and_fits_two_pages(c):
    t = fd.credit_memo(c)
    notes = re.findall(r"^\[\^(\d+)\]: `([^`]+)`$", t, re.M)
    assert len(notes) >= 30 and [int(i) for i, _ in notes] == list(range(1, len(notes) + 1))
    for _, p in notes:
        dr.resolve(c, p)
    body = t.split("[^1]:")[0]
    assert len(re.sub(r"\[\^\d+\]|`[^`]*`", "", body).split()) < 1000
    for b in ("0.50", "0.75", "1.00"):
        assert f"| {b} " in t or f" {b} |" in t


def test_video_script_is_speakable_and_ten_minutes(c):
    t, secs = fd.video_script(c)
    assert secs == 600
    lines = fd.spoken_lines(t)
    words = sum(len(ln.split()) for ln in lines)
    assert 1000 <= words <= 1500, words
    bad = [ln for ln in lines if re.search(r"[;:()—–]", ln)]
    assert not bad, bad
    for p in re.findall(r"^\| `([^`]+)` \|", t, re.M):
        dr.resolve(c, p)


def test_no_placeholder_or_held_flat_forecast_in_docs():
    for name in ("draft_report.md", "final_report.md", "final_report_generated.md", "credit_memo.md", "video_script.md", "slides_outline.md", "interview_qa.md"):
        t = (ROOT / "docs" / name).read_text(encoding="utf-8")
        assert "PLACEHOLDER" not in t, name
        assert "held flat (assumption)" not in t, name
        assert "—" not in t, name


def test_slides_one_picture_each_and_deterministic(c, tmp_path):
    import build_slides as bs
    from pptx.enum.shapes import MSO_SHAPE_TYPE
    stamp = datetime.fromisoformat(Assumptions().str("price_anchor_date"))
    prs = bs.build(c, ROOT / "results" / "figures", stamp)
    assert 8 <= len(prs.slides) <= 10
    for s in prs.slides:
        assert sum(sh.shape_type == MSO_SHAPE_TYPE.PICTURE for sh in s.shapes) == 1
    a, b = tmp_path / "a.pptx", tmp_path / "b.pptx"
    bs.save_deterministic(prs, a, stamp)
    bs.save_deterministic(bs.build(c, ROOT / "results" / "figures", stamp), b, stamp)
    assert a.read_bytes() == b.read_bytes()
