"""Build slides/html/deck.html, the video deck, from results/credit.json and docs/video_script.md.

Every number on a slide is read from credit.json by key path through N(...); none is typed. Each one is emitted as
<span class="num" data-key=... data-fmt=...>, so `--check` can re-resolve every key, re-format it and write
slides/html/number_check.md. Section titles, target times and the presenter script come from docs/video_script.md.
Fonts and KaTeX are vendored in slides/html/vendor/ and inlined, so deck.html is one self-contained file.

    python scripts/build_html_deck.py            # build deck.html
    python scripts/build_html_deck.py --check    # verify every number in deck.html, write number_check.md
"""
import base64
import html
import json
import math
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "slides" / "html"
VENDOR = OUT / "vendor"
CREDIT = json.loads((ROOT / "results" / "credit.json").read_text(encoding="utf-8"))
SCRIPT_MD = (OUT / "script_final.md").read_text(encoding="utf-8")  # docs/video_script.md is a copy of this file

# ---------------------------------------------------------------- style tokens (see slides/html/style.md)
NAVY, PAPER, OFFWHITE, GREY = "#0E2841", "#FFFFFF", "#E7E8EA", "#595959"
LBLUE, PBLUE, RED, RULE, GRID = "#9FC5E8", "#CFE2F3", "#C00000", "#D0D4DA", "#E3E6EA"
FONT = "'Open Sans', Arial, sans-serif"

# ---------------------------------------------------------------- key paths
_TOK = re.compile(r'\["([^"]+)"\]|\[(\d+)\]|\.?([A-Za-z_][A-Za-z0-9_]*)')


def get(path):
    """Resolve a key path like overnight["q12_optimize__beta0.75"].frontier[0]["gbm_0.05"] in credit.json."""
    x, pos = CREDIT, 0
    while pos < len(path):
        m = _TOK.match(path, pos)
        if not m or m.end() == pos:
            raise KeyError("bad key path %r at %d" % (path, pos))
        s, i, name = m.groups()
        x = x[int(i)] if i is not None else x[s if s is not None else name]
        pos = m.end()
    return x


def _num(v, nd):
    return ("{:,.%df}" % nd).format(v).replace("-", "\u2212")


def _spts2(v):
    s = "%.2f" % abs(v * 100)
    if float(s) == 0:
        return "0.00"
    return ("+" if v > 0 else "\u2212") + s


def _main_offset():
    """Offset of the q12 frontier/selection stream from the base seed, read from scripts/run_overnight.py."""
    src = (ROOT / "scripts" / "run_overnight.py").read_text(encoding="utf-8")
    m = re.search(r'main_seed, fresh_seed, double_seed = model\["seed"\] \+ (\d+)', src)
    return int(m.group(1))


def _pct(v, nd):
    s = _num(v * 100, nd)
    return "0" if float(s.replace(",", "")) == 0 and nd == 0 else s


# fmt name -> function(value) -> display text. Rounding follows the spoken rounding in docs/video_script.md.
FMT = {
    "bn1": lambda v: "none" if v is None else _num(v / 1000, 1),             # SAR m -> SAR bn, 1 dp
    "bn0": lambda v: _num(v / 1000, 0),
    "m0": lambda v: _num(v, 0),                                             # SAR m, integer
    "x2": lambda v: _num(v, 2),                                             # multiple, 2 dp
    "x1": lambda v: _num(v, 1),
    "dec2": lambda v: _num(v, 2),
    "beta": lambda v: _num(float(v), 2),                                    # pass-through label
    "pct0": lambda v: _pct(v, 0),
    "pct1": lambda v: _pct(v, 1),
    "pct2": lambda v: _pct(v, 2),
    "pts0": lambda v: _num(abs(v) * 100, 0),                                # probability diff -> points
    "hw_pts1": lambda o: _num((o["hi"] - o["lo"]) / 2 * 100, 1),            # CI half-width in points
    "lo_pct1": lambda o: _pct(o["lo"], 1),
    "hi_pct1": lambda o: _pct(o["hi"], 1),
    "lo_pct2": lambda o: _pct(o["lo"], 2),
    "hi_pct2": lambda o: _pct(o["hi"], 2),
    "lo_pct0": lambda o: _pct(o["lo"], 0),
    "hi_pct0": lambda o: _pct(o["hi"], 0),
    "lo_pts0": lambda o: _num(abs(o["lo"]) * 100, 0),
    "hi_pts0": lambda o: _num(abs(o["hi"]) * 100, 0),
    "int": lambda v: _num(v, 0),
    "nmil": lambda v: _num(v / 1e6, 0),                                     # 2,000,000 -> 2
    "inv0": lambda v: _num(1 / v, 0),                                       # rate -> one every N years
    "raw": lambda v: str(v),
    "x0": lambda v: _num(v, 0),
    "dec1": lambda v: _num(v, 1),
    "lo_dec2": lambda o: _num(o["lo"], 2),
    "hi_dec2": lambda o: _num(o["hi"], 2),
    "conf": lambda a: _num((1 - a) * 100, 0),                               # alpha -> confidence level
    "len": lambda v: str(len(v)),
    "spts2": lambda v: _spts2(v),                                           # signed points, 2 dp; 0.00 unsigned
    "lo_spts2": lambda o: _spts2(o["lo"]),
    "hi_spts2": lambda o: _spts2(o["hi"]),
    "seed_main": lambda v: str(int(v) + _main_offset()),                    # frontier/selection stream seed
    "hash7": lambda v: str(v)[:7],
}

REGISTRY = []  # (slide, key, fmt, text) in build order


class Slide:
    current = "?"


def N(key, fmt, svg=False):
    """Number from credit.json, formatted and tagged for --check."""
    text = FMT[fmt](get(key))
    REGISTRY.append((Slide.current, key, fmt, text))
    tag = "tspan" if svg else "span"
    return '<%s class="num" data-key="%s" data-fmt="%s">%s</%s>' % (tag, html.escape(key, quote=True), fmt, text, tag)


def V(key):
    """Raw value for chart geometry (position only; any label drawn from it goes through N)."""
    return get(key)


def tex(src, nums=(), display=False):
    """KaTeX source with %s slots filled from credit.json; data-nums lets --check verify them."""
    vals = []
    for key, fmt in nums:
        text = FMT[fmt](get(key))
        REGISTRY.append((Slide.current, key, fmt, text))
        vals.append((key, fmt, text))
    src = src % tuple(v[2] for v in vals) if vals else src
    return '<span class="tex%s" data-tex="%s" data-nums="%s"></span>' % (
        " display" if display else "", html.escape(src, quote=True), html.escape(json.dumps(vals), quote=True))


def BL(beta, svg=False):
    """Pass-through label read from the item that holds that case."""
    return N(q("q12_optimize", beta) + ".passthrough_beta", "dec2", svg)


# ---------------------------------------------------------------- script sections
def parse_script():
    """Sections of slides/html/script_final.md. Each '[SLIDE n. Title] [~N sec]' block is one section; the first
    (title slide) is returned separately. A paragraph that starts with [CLICK or [STOP is a cue, not spoken."""
    heads = list(re.finditer(r"^\[SLIDE (\d+)\. ([^\]]+)\] \[~(\d+) sec\]\s*$", SCRIPT_MD, re.M))
    out, t = [], 0
    for k, m in enumerate(heads):
        end = heads[k + 1].start() if k + 1 < len(heads) else len(SCRIPT_MD)
        items = [p.strip() for p in SCRIPT_MD[m.end():end].strip().split("\n\n") if p.strip()]
        dur = int(m.group(3))
        out.append({"name": m.group(2), "start": t, "end": t + dur, "dur": dur,
                    "items": [{"cue": i.startswith(("[CLICK", "[STOP")), "text": i} for i in items],
                    "paras": [i for i in items if not i.startswith(("[CLICK", "[STOP"))]})
        t += dur
    return out[0], out[1:]


TITLE_SEC, SECTIONS = parse_script()
TOTAL_TARGET = SECTIONS[-1]["end"]  # seconds, title included


# ---------------------------------------------------------------- beta helpers
BETAS = ["0.50", "0.75", "1.00"]


def q(item, beta, annual=False):
    """overnight key for an item at a pass-through; 1.00 sits at the plain key (README)."""
    if annual:
        return 'overnight["%s__annual_beta%s"]' % (item, beta)
    return "overnight.%s" % item if beta == "1.00" else 'overnight["%s__beta%s"]' % (item, beta)


def bkey(beta):
    return 'passthrough.by_beta["%s"]' % beta


# ---------------------------------------------------------------- SVG helpers
def svg_open(w, h, extra=""):
    return '<svg class="chart" viewBox="0 0 %d %d" width="%d" height="%d" %s>' % (w, h, w, h, extra)


def t(x, y, s, size=28, weight=400, fill=NAVY, anchor="start", extra=""):
    return '<text x="%.1f" y="%.1f" font-size="%d" font-weight="%d" fill="%s" text-anchor="%s" %s>%s</text>' % (
        x, y, size, weight, fill, anchor, extra, s)


def line(x1, y1, x2, y2, stroke=NAVY, w=2, dash="", extra=""):
    d = ' stroke-dasharray="%s"' % dash if dash else ""
    return '<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="%s" stroke-width="%s"%s %s/>' % (
        x1, y1, x2, y2, stroke, w, d, extra)


def rect(x, y, w, h, fill, extra=""):
    return '<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" fill="%s" %s/>' % (x, y, w, h, fill, extra)


def whisker(x, y1, y2, cap=14, w=3, stroke=NAVY):
    return line(x, y1, x, y2, stroke, w) + line(x - cap / 2, y1, x + cap / 2, y1, stroke, w) + line(
        x - cap / 2, y2, x + cap / 2, y2, stroke, w)


def nice_ticks(lo, hi, n=5):
    span = hi - lo
    step = 10 ** math.floor(math.log10(span / n))
    for m in (1, 2, 2.5, 5, 10):
        if span / (step * m) <= n:
            step *= m
            break
    k = math.ceil(lo / step)
    out = []
    while k * step <= hi + 1e-9:
        out.append(k * step)
        k += 1
    return out


# ---------------------------------------------------------------- slide shell
def head(title, kicker):
    title = "".join(p if p.startswith("<") else re.sub(r"(?<=[A-Za-z])-(?=[A-Za-z])", "&#8209;", p)
                    for p in re.split(r"(<[^>]+>)", title))  # non-breaking hyphens, text only
    return ('<header class="head"><h1 class="title">%s</h1>'
            '<div class="kicker"><div class="bar"></div><span>%s</span></div></header>') % (title, kicker)


def slide(sec, body, steps=0, cls="", source="", sid=""):
    return {"sec": sec, "body": body, "steps": steps, "cls": cls, "source": source, "sid": sid}


# ---------------------------------------------------------------- slides
BCOL = {"1.00": NAVY, "0.75": "#2F6AA3", "0.50": "#5B93CE"}  # pass-through series: dark = costs fixed (stress)
CONF = 'overnight["q12_optimize__beta0.75"].alpha'          # 0.05 -> "95" (confidence level used throughout)
GUIDE = "base.capex_guidance_2026"
Y0, Y1 = "passthrough.p3_ramp.years[0]", "passthrough.p3_ramp.years[4]"


def conf():
    return N(CONF, "conf")


def src_line(*parts):
    return " ".join(parts)


def caption(s, cls=""):
    return '<p class="caption %s">%s</p>' % (cls, s)


def box(s):
    return '<div class="takeaway"><span>%s</span></div>' % s


def axis_y(svg, x0, x1, ys, ticks, label_fn):
    for tk in ticks:
        svg.append(line(x0, ys(tk), x1, ys(tk), GRID, 1.5))
        svg.append(t(x0 - 16, ys(tk) + 9, label_fn(tk), 26, 400, GREY, "end"))


def axis_x(svg, y, xs, ticks, label_fn, y0=None):
    for tk in ticks:
        if y0 is not None:
            svg.append(line(xs(tk), y0, xs(tk), y, GRID, 1.5))
        svg.append(t(xs(tk), y + 36, label_fn(tk), 26, 400, GREY, "middle"))


def s_title():
    Slide.current = "title"
    body = ('<div class="title-wrap"><h1>How much capex can Ma\'aden carry?</h1>'
            '<p class="sub">A Monte Carlo stress test of the capex frontier</p>'
            '<p class="author">Salman Koshy</p><p class="affil">UC Berkeley, December 2026</p>'
            '<p class="meta">INDENG 174 &middot; Final project video</p></div>')
    return slide(0, body, cls="dark", sid="title")


def s_hook():
    Slide.current = "1 hook"
    stat = ('<div class="stat"><div class="big">%s</div><div class="unit">SAR bn</div>'
            '<div class="what">%s</div></div>')
    body = head("Ma'aden plans to spend almost as much as it earns", "2026 capex against 2025 earnings") + (
        '<div class="exhibit"><div class="stats">%s<div class="vs">vs</div>%s</div></div>' % (
            stat % (N(GUIDE, "bn1"), "capex guidance for " + N(Y0, "raw")),
            stat % (N("base.ebitda", "bn1"), "EBITDA, " + N("base.ebitda_period", "raw")))
    ) + box("The answer depends on one number the company does not publish")
    src = src_line("<code>base.capex_guidance_2026</code>, <code>base.ebitda</code> (Ma'aden FY25 results release).")
    return slide(1, body, source=src, sid="hook")


def s_question():
    Slide.current = "2 question"
    W, H = 1700, 400
    x0, x1, yb = 60, W - 60, 250
    xmax = 4.0
    xs = lambda v: x0 + (x1 - x0) * v / xmax
    lev, lo, hi = V("metrics.leverage"), V("base.target_low"), V("base.target_high")
    svg = [svg_open(W, H)]
    svg.append(rect(xs(lo), yb - 70, xs(hi) - xs(lo), 70, PBLUE))
    svg.append(t((xs(lo) + xs(hi)) / 2, yb - 26, "management target " + N("base.target_low", "x0", True) + "&ndash;" +
                 N("base.target_high", "x0", True) + "x", 30, 700, NAVY, "middle"))
    svg.append(line(x0, yb, x1, yb, NAVY, 3))
    for v in range(0, int(xmax) + 1):
        svg.append(line(xs(v), yb, xs(v), yb + 14, NAVY, 3))
        svg.append(t(xs(v), yb + 52, "%dx" % v, 28, 400, GREY, "middle"))
    svg.append('<circle cx="%.1f" cy="%.1f" r="22" fill="%s"/>' % (xs(lev), yb - 35, NAVY))
    svg.append(t(xs(lev), yb - 84, N("base.balance_sheet", "raw", True) + ": " +
                 N("metrics.leverage", "x2", True) + "x", 34, 800, NAVY, "middle"))
    svg.append(line(xs(hi), yb - 200, xs(hi), yb + 20, RED, 4, "10 6"))
    svg.append(t(xs(hi) + 16, yb - 172, "ceiling used: " + N("base.target_high", "x1", True) + "x", 32, 700, RED))
    svg.append(t(xs(hi) + 16, yb - 136, "(covenants not disclosed)", 28, 400, RED))
    svg.append(t(x0, H - 22, "Net debt / EBITDA", 26, 400, GREY))
    svg.append("</svg>")
    title = "With flat earnings Ma'aden could spend SAR %s bn a year; prices are not flat" % N(
        "breakeven[1].breakeven_capex", "bn1")
    body = head(title, "Leverage today and the ceiling") + '<div class="exhibit">%s%s</div>' % (
        "".join(svg),
        caption("Flat %s EBITDA: a constant SAR %s bn of capex a year first reaches %sx in %s." % (
            N("base.ebitda_period", "raw"), N("breakeven[1].breakeven_capex", "bn1"),
            N("breakeven[1].threshold", "x1"), N("breakeven[1].first_breach_year", "raw"))))
    src = "<code>metrics.leverage</code> at %s; <code>breakeven[1]</code> (deterministic, flat EBITDA)." % N(
        "base.balance_sheet", "raw")
    return slide(2, body, source=src, sid="question")


def s_model():
    Slide.current = "3 model"
    W, H = 1080, 580
    x0, x1, y0, y1 = 100, W - 30, 30, H - 90
    xmax, ymax = 22000.0, 0.9
    xs = lambda c: x0 + (x1 - x0) * c / xmax
    ys = lambda p: y1 - (y1 - y0) * p / ymax
    svg = [svg_open(W, H)]
    axis_y(svg, x0, x1, ys, [0, 0.2, 0.4, 0.6, 0.8], lambda v: "%d%%" % round(v * 100))
    svg.append(line(x0, y1, x1, y1, NAVY, 2))
    axis_x(svg, y1, xs, [0, 5000, 10000, 15000, 20000], lambda v: "%d" % (v / 1000))
    svg.append(t((x0 + x1) / 2, H - 4, "Constant capex a year, SAR bn", 26, 400, GREY, "middle"))
    g = V(GUIDE)
    svg.append(line(xs(g), y0, xs(g), y1, GREY, 2.5, "6 6"))
    svg.append(t(xs(g) - 10, y0 + 24, "guidance " + N(GUIDE, "bn1", True), 26, 700, GREY, "end"))
    leg = "".join('<span><i class="ln" style="background:%s"></i>pass-through %s</span>' % (BCOL[b], BL(b))
                  for b in ["1.00", "0.75", "0.50"])
    lim = V("passthrough.limits[0]")
    for beta in ["0.50", "0.75", "1.00"]:
        rows = V(bkey(beta) + ".capex_grid.high")
        band = " ".join("%.1f,%.1f" % (xs(r["capex"]), ys(r["hi"])) for r in rows) + " " + " ".join(
            "%.1f,%.1f" % (xs(r["capex"]), ys(r["lo"])) for r in reversed(rows))
        svg.append('<polygon points="%s" fill="%s" opacity="0.25"/>' % (band, BCOL[beta]))
        pts = " ".join("%.1f,%.1f" % (xs(r["capex"]), ys(r["p"])) for r in rows)
        svg.append('<polyline points="%s" fill="none" stroke="%s" stroke-width="4"/>' % (pts, BCOL[beta]))
    svg.append(line(x0, ys(lim), x1, ys(lim), RED, 3, "8 6"))
    svg.append(t(x1, ys(lim) - 12, N("passthrough.limits[0]", "pct0", True) + "% limit", 26, 700, RED, "end"))
    svg.append("</svg>")
    steps = [
        ("Prices", "%s correlated paths of aluminium, phosphate and gold; random walk, no drift" % N(
            "passthrough.n_paths", "int")),
        ("Debt waterfall", "interest, tax, capex and dividends roll net debt forward to %s" % N(Y1, "raw")),
        ("Leverage test", "count paths where net debt / EBITDA passes %sx in any year" % N("base.target_high", "x1")),
    ]
    side = "".join('<li><span class="circ">%d</span><div><b>%s</b><br>%s</div></li>' % (i + 1, a, b)
                   for i, (a, b) in enumerate(steps))
    frontier = tex(r"s^{*}=\max\{\,s:\ \bar p(s)\le %s\%%\,\}", [("passthrough.limits[0]", "pct0")], True) + (
        '<div class="defnote">%s: the %s%% upper bound on %s at capex %s</div>' % (
            tex(r"\bar p(s)"), conf(), tex(r"P(\max_t L_t>%s)", [("base.target_high", "x1")]), tex("s")))
    title = "%s price paths turn each capex level into a chance of breach" % N("passthrough.n_paths", "int")
    body = head(title, "Monte Carlo simulation") + (
        '<div class="exhibit row"><div class="col-chart"><div class="legend">%s</div><div class="ylab">Chance of passing %sx, %s&ndash;%s '
        '(band: %s%% CI)</div>%s</div><div class="col-side"><ol class="steps">%s</ol>'
        '<div class="def"><div class="deflab">Capex frontier</div>%s</div></div></div>' % (
            leg, N("base.target_high", "x1"), N(Y0, "raw"), N(Y1, "raw"), conf(), "".join(svg), side, frontier))
    src = ("<code>passthrough.by_beta[&beta;].capex_grid.high</code>: n = %s paths per capex level, seed %s, "
           "antithetic pairs, same draws at every capex. Frontier search: n = %s." % (
               N("passthrough.n_paths", "int"), N("passthrough.seed", "int"),
               N('overnight["q12_optimize__beta0.75"].n_paths', "int")))
    return slide(3, body, source=src, sid="model")


def s_costs():
    Slide.current = "4 costs"
    b = {x: bkey(x) + ".zero_capex.high" for x in BETAS}
    order = ["1.00", "0.75", "0.50"]  # left to right = the order the script names them
    W, H = 1500, 560
    x0, x1, y0, y1 = 150, W - 40, 40, H - 150
    ymax = 0.07
    ys = lambda p: y1 - (y1 - y0) * p / ymax
    lim = V("passthrough.limits[0]")
    svg = [svg_open(W, H)]
    axis_y(svg, x0, x1, ys, nice_ticks(0, ymax, 7), lambda v: "%d%%" % round(v * 100))
    svg.append(line(x0, y1, x1, y1, NAVY, 2))
    slot = (x1 - x0) / 3
    for i, beta in enumerate(order):
        o = V(b[beta])
        cx = x0 + slot * (i + 0.5)
        bw = 150
        g = ['<g class="rv" data-step="%d">' % (i + 1)]
        top = ys(o["p"])
        g.append(rect(cx - bw / 2, top, bw, y1 - top, NAVY))
        if o["hits"] > 0:
            g.append(whisker(cx, ys(o["hi"]), ys(o["lo"]), 22, 3, NAVY if top > ys(o["hi"]) else "#2F6AA3"))
            lab = N(b[beta] + ".p", "pct1", True) + '%<tspan font-weight="400" fill="' + GREY + '"> &#177;' + \
                N(b[beta], "hw_pts1", True) + " pts</tspan>"
            g.append(t(cx, ys(o["hi"]) - 18, lab, 34, 800, NAVY, "middle"))
        else:
            g.append(t(cx, y1 - 22, N(b[beta] + ".hits", "int", True) + " of " + N(b[beta] + ".n", "int", True) +
                       " paths", 30, 800, NAVY, "middle"))
        g.append(t(cx, y1 + 48, "pass-through " + BL(beta, True), 30, 700, NAVY, "middle"))
        fr = q("q12_optimize", beta) + '.frontier[0]["gbm_0.05"]'
        fv = V(fr)
        g.append(t(cx, y1 + 100, "frontier " + ("SAR " if fv is not None else "") + N(fr, "bn1", True) +
                   (" bn" if fv is not None else ""), 30, 400 if fv is not None else 700, NAVY, "middle"))
        g.append("</g>")
        svg.extend(g)
    svg.append(line(x0, ys(lim), x1, ys(lim), RED, 3, "8 6"))
    svg.append(t(x1, ys(lim) - 14, N("passthrough.limits[0]", "pct0", True) + "% limit", 28, 700, RED, "end"))
    svg.append("</svg>")
    jc = "joint_confidence.zero_capex_beta_1_pooled_1m.constant_rate"
    knife = caption(
        "Pass-through 1.00 is a knife edge: %s%% (%s&ndash;%s%%) on %s million paths. If a segment stopped losing "
        "money at zero EBITDA, its frontier would be SAR %s bn." % (
            N(jc + ".p", "pct2"), N(jc, "lo_pct2"), N(jc, "hi_pct2"), N(jc + ".n", "nmil"),
            N('passthrough.sensitivity.segment_ebitda_floor.by_beta["1.00"].frontier.high["0.05"].s_star_ucb',
              "bn1")), 'rv" data-step="3')
    title = "Pass-through alone moves zero-capex breach from %s%% to zero" % N(b["1.00"] + ".p", "pct1")
    body = head(title, "Cost pass-through") + (
        '<div class="exhibit"><div class="ylab" style="width:%dpx;padding-left:%dpx">Chance net debt / EBITDA passes '
        '%sx in any year %s&ndash;%s, at zero capex</div>%s%s</div>'
        % (W, x0 - 60, N("base.target_high", "x1"), N(Y0, "raw"), N(Y1, "raw"), "".join(svg), knife))
    src = ("Breach: <code>passthrough.by_beta[&beta;].zero_capex.high</code>, n = %s, seed %s, %s%% CI. "
           "Frontier: largest capex with %s%% upper bound &le; %s%%, <code>overnight.q12_optimize*</code>, n = %s." % (
               N("passthrough.n_paths", "int"), N("passthrough.seed", "int"), conf(), conf(),
               N("passthrough.limits[0]", "pct0"), N('overnight["q12_optimize__beta0.75"].n_paths', "int")))
    return slide(4, body, steps=3, source=src, sid="costs")


def s_data():
    Slide.current = "5 data"
    segs = [("aluminum", "Aluminium"), ("dap", "Phosphate"), ("gold", "Gold")]
    W, H = 1600, 450
    x0, x1, y0 = 330, W - 280, 60
    lo_x, hi_x = -3.0, 6.0
    xs = lambda v: x0 + (x1 - x0) * (v - lo_x) / (hi_x - lo_x)
    rowh = 108
    yb = y0 + rowh * 3
    svg = [svg_open(W, H)]
    grid = V("passthrough.grid")
    svg.append(rect(xs(grid[0]), y0 - 10, xs(grid[-1]) - xs(grid[0]), rowh * 3, PBLUE))
    svg.append(t((xs(grid[0]) + xs(grid[-1])) / 2, y0 - 24, "modelled range " + N("passthrough.grid[0]", "dec1", True) +
                 "&ndash;" + N("passthrough.grid[5]", "dec1", True), 26, 700, "#2F6AA3", "middle"))
    for v in range(int(lo_x), int(hi_x) + 1):
        svg.append(line(xs(v), y0 - 10, xs(v), yb, GRID, 1.5))
        svg.append(t(xs(v), yb + 36, str(v), 26, 400, GREY, "middle"))
    svg.append(line(xs(0), y0 - 10, xs(0), yb, GREY, 2))
    svg.append(line(x0, yb, x1, yb, NAVY, 2))
    for i, (k, name) in enumerate(segs):
        key = "passthrough_regression.segments.%s.price_x_volume" % k
        o = V(key)
        cy = y0 + rowh * i + rowh / 2 - 10
        svg.append(t(x0 - 30, cy + 2, name, 32, 700, NAVY, "end"))
        svg.append(t(x0 - 30, cy + 36, N(key + ".n", "int", True) + " quarters", 26, 400, GREY, "end"))
        svg.append(line(xs(o["lo"]), cy, xs(o["hi"]), cy, NAVY, 4))
        for e in ("lo", "hi"):
            svg.append(line(xs(o[e]), cy - 12, xs(o[e]), cy + 12, NAVY, 4))
        svg.append('<circle cx="%.1f" cy="%.1f" r="13" fill="%s"/>' % (xs(o["slope"]), cy, NAVY))
        svg.append(t(xs(o["slope"]), cy - 26, N(key + ".slope", "dec2", True), 28, 800, NAVY, "middle"))
        fk = "passthrough.sensitivity.filing_note_46_1_3.beta_by_segment.%s" % k
        fx = xs(V(fk))
        svg.append('<path d="M%.1f %.1fl14 14l-14 14l-14 -14z" fill="#FFFFFF" stroke="%s" stroke-width="4"/>' % (
            fx, cy + 10, RED))
        svg.append(t(fx + 24, cy + 34, N(fk, "dec2", True), 26, 700, RED))
        svg.append(t(x1 + 24, cy + 9, "CI " + N(key, "lo_dec2", True) + " to " + N(key, "hi_dec2", True), 26, 400,
                     GREY))
    svg.append("</svg>")
    legend = ('<div class="legend"><span><i class="dot"></i>regression slope, %s%% CI</span>'
              '<span><i class="dia"></i>implied by the annual report sensitivity table (Note 46.1.3)</span></div>' % N(
                  "passthrough_regression.ci_level", "pct0"))
    ns = sorted((V("passthrough_regression.segments.%s.price_x_volume.n" % k), k) for k, _ in segs)
    title = "%s to %s quarters of segment results cannot pin down pass-through" % (
        N("passthrough_regression.segments.%s.price_x_volume.n" % ns[0][1], "int"),
        N("passthrough_regression.segments.%s.price_x_volume.n" % ns[-1][1], "int"))
    body = head(title, "Estimating pass-through") + '<div class="exhibit">%s%s%s</div>' % (
        legend, "".join(svg),
        caption("Note 46.1.3 case: phosphate pass-through %s, %s%% frontier SAR %s bn." % (
            N("passthrough.sensitivity.filing_note_46_1_3.beta_by_segment.dap", "dec2"), N("passthrough.limits[0]", "pct0"),
            N('overnight.q12_optimize__filing.frontier[0]["gbm_0.05"]', "bn1")))) + box(
        "The ask: cost of sales by input (sulphur, ammonia, alumina, power) and the table's basis")
    src = ("<code>passthrough_regression.segments.*.price_x_volume</code> (EBITDA change on price &times; volume, "
           "%s to %s); <code>passthrough.sensitivity.filing_note_46_1_3</code>." % (
               N("passthrough_regression.quarters_tried[0]", "raw"), N("passthrough_regression.quarters_tried[5]",
                                                                         "raw")))
    return slide(5, body, source=src, sid="data")


def s_policies():
    Slide.current = "6 policies"
    q75 = 'overnight["q12_optimize__beta0.75"]'
    d1, d5 = "overnight.q9_deferral.rows[298]", 'overnight["q9_deferral__beta0.50"].rows[298]'
    sw = q75 + ".selection_guidance.rows[1]"
    rows = [
        ("Collar on %s%% of aluminium" % N(q75 + ".frontier[12].hedge", "pct0"),
         "%s%% frontier at pass-through %s: SAR %s bn &rarr; <b>%s bn</b>" % (N("passthrough.limits[0]", "pct0"), BL("0.75"),
             N(q75 + '.frontier[0]["gbm_0.05"]', "bn1"), N(q75 + '.frontier[12]["gbm_0.05"]', "bn1")),
         "zero-cost collar"),
        ("Defer %s%% of capex above %sx" % (N(d1 + ".defer", "pct0"), N(d1 + ".trigger", "x0")),
         "Breach at SAR %s bn: <b>&minus;%s pts</b> &plusmn;%s (costs fixed) to <b>&minus;%s pts</b> &plusmn;%s "
         "(pass-through %s)" % (N(d1 + ".capex", "bn0"), N(d1 + ".diff", "pts0"), N(d1, "hw_pts1"),
                                  N(d5 + ".diff", "pts0"), N(d5, "hw_pts1"), BL("0.50")),
         "SAR %s m of EBITDA a year; SAR %s bn unfinished in %s (costs fixed)" % (
             N(d1 + ".ebitda_forgone_per_year.mean", "m0"), N(d1 + ".mean_backlog_2030", "bn1"), N(Y1, "raw"))),
        ("Fix the rate on %s%% of floating debt" % N(q75 + ".frontier[1].swap", "pct0"),
         "Breach at guidance: %s pts (%s to %s)" % (N(sw + ".diff_vs_no_policy.diff", "spts2"),
                                                     N(sw + ".diff_vs_no_policy", "lo_spts2"),
                                                     N(sw + ".diff_vs_no_policy", "hi_spts2")),
         "%s%% of debt floats; no swaps held at %s" % (N("metrics.floating_share", "pct0"),
                                                       N("base.balance_sheet", "raw"))),
    ]
    tr = "".join("<tr><th>%s</th><td>%s</td><td>%s</td></tr>" % r for r in rows)
    table = '<table class="tbl"><thead><tr><th>Policy</th><th>Effect</th><th>Cost</th></tr></thead><tbody>%s</tbody></table>' % tr
    sg = q75 + ".selection_guidance"
    title = "Deferring capex cuts breach far more than a collar or a swap"
    body = head(title, "Hedging and deferral") + '<div class="exhibit">%s</div>' % table + box(
        "Ranked at guidance (indifference zone %s pt &asymp; SAR %s bn of capex): collar plus deferral wins; "
        "the swap adds nothing" % (N(sg + ".delta_pts", "x0"), N(sg + ".delta_justification.delta_in_capex_sar_m",
                                                                 "bn1")))
    src = ("Collar: <code>%s.frontier[0, 12]</code>, n = %s. Deferral: <code>overnight.q9_deferral*.rows[298]</code>, "
           "n = %s, %s%% CI. Swap and ranking: <code>%s.selection_guidance</code> (Kim&ndash;Nelson, &alpha; = %s)." % (
               "overnight.q12_optimize__beta0.75", N(q75 + ".n_paths", "int"), N(d1 + ".p_ci.n", "int"), conf(),
               "overnight.q12_optimize__beta0.75", N(sg + ".alpha", "dec2")))
    return slide(6, body, source=src, sid="policies")


def s_outages():
    Slide.current = "7 outages"
    W, H = 1500, 500
    x0, x1, y0 = 520, W - 60, 30
    xmax = 0.45
    xs = lambda v: x0 + (x1 - x0) * v / xmax
    rowh = 170
    yb = y0 + rowh * 2
    oh = "outage_rate_history"
    svg = [svg_open(W, H)]
    axis_x(svg, yb, xs, [0, 0.1, 0.2, 0.3, 0.4], lambda v: "+%d" % round(v * 100), y0)
    svg.append(line(x0, yb, x1, yb, NAVY, 2))
    svg.append(t((x0 + x1) / 2, yb + 76, "Added chance of breach at SAR %s bn capex, points" % N(
        "overnight.q10_disruption.rows[560].capex", "bn0", True), 26, 400, GREY, "middle"))
    groups = [
        ("history_rows[92]", "At the historical rate",
         N(oh + ".events", "int", True) + " events in " + N(oh + ".years", "int", True) + " years: one every " +
         N(oh + ".rate", "inv0", True)),
        ("rows[560]", "Stress case", "one every " + N("overnight.q10_disruption.rows[560].lambda", "inv0", True) +
         " years"),
    ]
    for gi, (rk, name, sub) in enumerate(groups):
        cy0 = y0 + rowh * gi
        svg.append(t(x0 - 30, cy0 + 62, name, 32, 700, NAVY, "end"))
        svg.append(t(x0 - 30, cy0 + 98, sub, 26, 400, GREY, "end"))
        for bi, beta in enumerate(["1.00", "0.75", "0.50"]):
            k = q("q10_disruption", beta) + "." + rk
            o = V(k)
            cy = cy0 + 40 + bi * 44
            svg.append(line(xs(o["lo"]), cy, xs(o["hi"]), cy, BCOL[beta], 4))
            svg.append('<circle cx="%.1f" cy="%.1f" r="11" fill="%s"/>' % (xs(o["diff"]), cy, BCOL[beta]))
            svg.append(t(xs(o["hi"]) + 16, cy + 9, "+" + N(k + ".diff", "pts0", True), 26, 800, NAVY))
    svg.append("</svg>")
    r = "overnight.q10_disruption.rows[560]"
    title = "At history's rate an outage adds %s to %s points; one every %s years would add %s to %s" % (
        N("overnight.q10_disruption.history_rows[92].diff", "pts0"),
        N('overnight["q10_disruption__beta0.50"].history_rows[92].diff', "pts0"),
        N(r + ".lambda", "inv0"), N(r + ".diff", "pts0"), N('overnight["q10_disruption__beta0.50"].rows[560].diff', "pts0"))
    leg = "".join('<span><i class="dot" style="background:%s"></i>pass-through %s</span>' % (BCOL[b], BL(b))
                  for b in ["1.00", "0.75", "0.50"])
    body = head(title, "Export disruptions") + '<div class="exhibit"><div class="legend">%s</div>%s%s</div>' % (leg, "".join(svg), caption(
        "Year-long outages on average (%s months) that cut exports by %s%%. The historical rate is uncertain: "
        "%s%% CI one every %s to %s years (Garwood)." % (
            N(r + ".mean_months", "int"), N(r + ".haircut", "pct0"), conf(), N(oh + ".hi", "inv0"),
            N(oh + ".lo", "inv0"))))
    src = ("<code>overnight.q10_disruption*.history_rows[92]</code> and <code>.rows[560]</code>, n = %s, seed %s, "
           "%s%% CI on the paired difference; <code>outage_rate_history</code>." % (
               N(r + ".p_ci.n", "int"), N("passthrough.seed", "int"), conf()))
    return slide(7, body, source=src, sid="outages")


def s_risk():
    Slide.current = "8 model risk"
    ou = "overnight.q5_ou.rows[0]"
    bt = "overnight.q6_backtest.rolling.dap.full.gbm"
    an = 'overnight["q12_optimize__annual_beta0.75"].frontier[0]["gbm_0.05"]'
    mo = 'overnight["q12_optimize__beta0.75"].frontier[0]["gbm_0.05"]'
    sp = 'passthrough.sensitivity.start_prices_2026.named_capex["0.75"].guidance.any_year_high'
    hd = 'passthrough.by_beta["0.75"].headline[2].any_year'
    rows = [
        ("Mean-reverting prices", "zero-capex breach, costs fixed",
         "%s%% &rarr; <b>%s%%</b> (%s&ndash;%s)" % (N(ou + ".p_gbm.p", "pct1"), N(ou + ".p_ou_c.p", "pct1"),
                                                   N(ou + ".p_ou_c", "lo_pct1"), N(ou + ".p_ou_c", "hi_pct1")),
         "less tail at low capex"),
        ("Backtest of fertilizer price bands", "share of outcomes inside the %s%% band" % N(
            "overnight.q6_backtest.target_coverage", "pct0"),
         "<b>%s%%</b> (%s&ndash;%s)" % (N(bt + ".coverage", "pct0"), N(bt, "lo_pct0"), N(bt, "hi_pct0")),
         "bands too narrow"),
        ("Annual-scale volatility and correlation", "%s%% frontier, pass-through %s" % (N("passthrough.limits[0]", "pct0"), BL("0.75")),
         "SAR %s bn &rarr; <b>%s bn</b>" % (N(mo, "bn1"), N(an, "bn1")), "more joint downside"),
        ("Start from %s prices, not %s averages" % (N(Y0, "raw"), N("base.ebitda_period", "raw")),
         "breach at guidance, pass-through %s" % BL("0.75"),
         "%s%% &rarr; <b>%s%%</b> (%s&ndash;%s)" % (N(hd + ".p", "pct1"), N(sp + ".p", "pct1"), N(sp, "lo_pct1"),
                                                   N(sp, "hi_pct1")),
         "less risk"),
    ]
    tr = "".join("<tr><th>%s</th><td>%s</td><td class=\"r\">%s</td><td>%s</td></tr>" % r for r in rows)
    table = ('<table class="tbl"><thead><tr><th>Check</th><th>Measure</th><th class="r">Base &rarr; check '
             '(%s%% CI)</th><th>Reading</th></tr></thead><tbody>%s</tbody></table>' % (conf(), tr))
    title = "The base calibration understates joint downside, so the frontier is a range"
    body = head(title, "Model risk") + '<div class="exhibit">%s</div>' % table
    src = ("<code>overnight.q5_ou.rows[0]</code> (bias-corrected fit), <code>overnight.q6_backtest</code> (%s origins, "
           "Newey&ndash;West CI), <code>overnight.q12_optimize__annual_beta0.75</code>, "
           "<code>passthrough.sensitivity.start_prices_2026</code>; n = %s, seed %s." % (
               N(bt + ".n_origins", "int"), N("passthrough.n_paths", "int"), N("passthrough.seed", "int")))
    return slide(8, body, source=src, sid="risk")


def s_lender():
    Slide.current = "9 lender"
    W, H = 1640, 440
    x0, x1, y0 = 330, W - 60, 100
    xmax = 17000.0
    xs = lambda c: x0 + (x1 - x0) * c / xmax
    rowh = 80
    yb = y0 + rowh * 3 + 10
    svg = [svg_open(W, H)]
    axis_x(svg, yb, xs, [0, 2500, 5000, 7500, 10000, 12500, 15000], lambda v: ("%.1f" % (v / 1000)).rstrip(
        "0").rstrip("."), y0 - 30)
    svg.append(line(x0, yb, x1, yb, NAVY, 2))
    svg.append(t((x0 + x1) / 2, yb + 76, "Constant capex a year, SAR bn", 26, 400, GREY, "middle"))
    for i, beta in enumerate(BETAS):
        cy = y0 + rowh * i + rowh / 2 - 10
        m = q("q12_optimize", beta) + ".frontier[0]"
        a = q("q12_optimize", beta, annual=True) + ".frontier[0]"
        m5, a5, m10 = V(m + '["gbm_0.05"]'), V(a + '["gbm_0.05"]'), V(m + '["gbm_0.1"]')
        svg.append(t(x0 - 30, cy + 10, "pass-through " + BL(beta, True), 30, 700, NAVY, "end"))
        if m5 is None:
            svg.append(t(x0 - 30, cy + 42, N("passthrough.limits[0]", "pct0", True) + "% frontier: " +
                         N(m + '["gbm_0.05"]', "bn1", True), 26, 400, GREY, "end"))
        if m5 is not None:
            svg.append(rect(xs(a5), cy - 14, xs(m5) - xs(a5), 28, PBLUE))
            svg.append('<circle cx="%.1f" cy="%.1f" r="13" fill="#FFFFFF" stroke="%s" stroke-width="4"/>' % (
                xs(a5), cy, NAVY))
            svg.append('<circle cx="%.1f" cy="%.1f" r="13" fill="%s"/>' % (xs(m5), cy, NAVY))
            svg.append(t(xs(a5) + 6, cy - 24, N(a + '["gbm_0.05"]', "bn1", True), 26, 700, NAVY, "end"))
            svg.append(t(xs(m5), cy - 26, N(m + '["gbm_0.05"]', "bn1", True), 26, 700, NAVY, "middle"))
        svg.append('<path d="M%.1f %.1fl13 13l-13 13l-13 -13z" fill="#2F6AA3"/>' % (xs(m10), cy - 13))
        fyc = V('passthrough.named_capex.by_beta["1.00"].ramp_off.fy25_actual.capex')
        left = abs(m10 - fyc) < 600  # label would sit on the FY25 line: put it on the other side
        svg.append(t(xs(m10) + (-20 if left else 20), cy + 9, N(m + '["gbm_0.1"]', "bn1", True), 26, 700, "#2F6AA3",
                     "end" if left else "start"))
    fy = 'passthrough.named_capex.by_beta["1.00"].ramp_off.fy25_actual'
    fx = xs(V(fy + ".capex"))
    svg.append(line(fx, y0 - 50, fx, yb, GREY, 3, "6 6"))
    svg.append(t(fx, y0 - 60, "FY25 actual " + N(fy + ".capex", "bn1", True), 26, 700, GREY, "middle"))
    gx = xs(V(GUIDE))
    svg.append('<g class="rv" data-step="1">' + line(gx, y0 - 50, gx, yb, RED, 4, "10 6") +
               t(gx, y0 - 60, "guidance " + N(GUIDE, "bn1", True), 28, 800, RED, "middle") + "</g>")
    svg.append("</svg>")
    legend = ('<div class="legend"><span><i class="dot"></i>%s%% frontier, monthly calibration</span>'
              '<span><i class="ring"></i>%s%% frontier, annual-scale</span>'
              '<span><i class="dia blue"></i>%s%% frontier, monthly</span></div>' % (
                  N("passthrough.limits[0]", "pct0"), N("passthrough.limits[0]", "pct0"), N("passthrough.limits[1]", "pct0")))
    hd = lambda b: 'passthrough.by_beta["%s"].headline[2].any_year.p' % b
    fa = lambda b: 'passthrough.named_capex.by_beta["%s"].ramp_off.fy25_actual.any_year_high.p' % b
    reveal = caption('<span class="rv" data-step="1"><b class="red">At guidance, breach is %s&ndash;%s%%.</b> '
                     '</span>At FY25 actual capex it is %s&ndash;%s%%.' % (
                         N(hd("0.50"), "pct0"), N(hd("1.00"), "pct0"), N(fa("0.50"), "pct1"), N(fa("1.00"), "pct1")))
    cr = 'passthrough.sensitivity.capex_return.named_capex["0.75"].guidance.any_year_high.p'
    note = caption("Costs fixed: %s%% of paths end with EBITDA &le; 0. A %s%% return on capex from year %s cuts "
                   "guidance breach at %s from %s%% to %s%%, still above the frontier." % (
                       N('passthrough.by_beta["1.00"].share_paths_ebitda_nonpositive.p', "pct1"),
                       N("passthrough.sensitivity.capex_return.roic", "pct0"),
                       N("passthrough.sensitivity.capex_return.lag_years", "int"), BL("0.75"), N(hd("0.75"), "pct1"),
                       N(cr, "pct1")), "small")
    title = "Guidance sits above the frontier at every pass-through and calibration"
    body = head(title, "Recommendation for a lender") + '<div class="exhibit">%s%s%s%s</div>' % (
        legend, "".join(svg), reveal, note) + box("Ask how Ma'aden's costs move when its prices move")
    src = ("Frontiers: <code>overnight.q12_optimize*.frontier[0]</code>, n = %s, %s%% upper bound. Breach: "
           "<code>passthrough.by_beta[&beta;].headline[2]</code>, <code>passthrough.named_capex</code>, n = %s, seed %s." % (
               N('overnight["q12_optimize__beta0.75"].n_paths', "int"), conf(), N("passthrough.n_paths", "int"),
               N("passthrough.seed", "int")))
    return slide(9, body, steps=1, source=src, sid="lender")


def s_method():
    Slide.current = "A1 method"
    items = [
        ("Prices: correlated GBM, zero drift, annual steps",
         tex(r"S_{i,t}=S_{i,t-1}\exp\!\big(-\tfrac12\sigma_i^2+\sigma_i\varepsilon_{i,t}\big),\quad "
             r"\varepsilon_t=C Z_t,\ CC^{\top}=R", [], True)),
        ("EBITDA: pass-through &beta; of the revenue change",
         tex(r"E_t=\sum_k\big[E_k^{\mathrm{FY25}}+\beta\, r_k\,(S_{k,t}-S_{k,0})\big]-\text{corporate}", [], True)),
        ("Breach and frontier",
         tex(r"L_t=\frac{\text{net debt}_t}{E_t},\qquad s^*=\max\{s:\hat p(s)+z\,\widehat{\mathrm{SE}}(s)\le %s\%%\}",
             [("passthrough.limits[0]", "pct0")], True)),
        ("Antithetic pairs: run Z and &minus;Z; SE from the pair means",
         tex(r"\hat p\pm z\,\frac{s}{\sqrt{n/2}},\quad s=\text{sd of pair means}", [], True)),
        ("Common random numbers: one set of draws, reused for every capex level, pass-through and policy", ""),
        ("Sequential selection (Kim&ndash;Nelson) at guidance: indifference zone &delta; = %s pt, &alpha; = %s" % (
            N('overnight["q12_optimize__beta0.75"].selection_guidance.delta_pts', "x0"),
            N('overnight["q12_optimize__beta0.75"].selection_guidance.alpha', "dec2")), ""),
    ]
    li = "".join('<li><div class="mlab">%s</div>%s</li>' % (a, ('<div class="meq">%s</div>' % b) if b else "")
                 for a, b in items)
    body = head("Method", "Appendix") + '<div class="exhibit top"><ul class="method">%s</ul></div>' % li
    src = "Code: <code>src/credit_mc.py</code>, <code>src/optimize.py</code>. Choices and reasons: <code>docs/decisions.md</code>."
    return slide(10, body, cls="appx", source=src, sid="method")


def s_repro():
    Slide.current = "A2 reproducibility"
    q75 = 'overnight["q12_optimize__beta0.75"]'
    rows = [
        ("Breach grid, pass-through cases", N("passthrough.n_paths", "int"), N("passthrough.seed", "int"),
         "passthrough.by_beta"),
        ("Frontier search (independent stream)", N(q75 + ".n_paths", "int"), N("passthrough.seed", "seed_main"),
         "overnight.q12_optimize*"),
        ("Knife-edge check at zero capex", N("joint_confidence.zero_capex_beta_1_pooled_1m.constant_rate.n", "int"),
         N("overnight.q12_optimize.zero_capex_no_policy_large_sample[0].seed", "raw") + " + " +
         N("overnight.q12_optimize.zero_capex_no_policy_large_sample[1].seed", "raw"), "joint_confidence"),
        ("Policy ranking, per configuration", N(q75 + ".selection_guidance.rows[0].p.n", "int"),
         N("passthrough.seed", "seed_main"), "selection_guidance"),
        ("Overnight items (deferral, outages, model risk)", N("overnight.q9_deferral.rows[298].p_ci.n", "int"),
         N("passthrough.seed", "int"), "overnight.q5&ndash;q10"),
    ]
    tr = "".join('<tr><th>%s</th><td class="r">%s</td><td>%s</td><td><code>%s</code></td></tr>' % r for r in rows)
    table = ('<table class="tbl compact"><thead><tr><th>Experiment</th><th class="r">Paths n</th><th>Seed</th>'
             '<th>credit.json key</th></tr></thead><tbody>%s</tbody></table>' % tr)
    srcs = ('<ul class="sources"><li><b>Ma\'aden</b>: 2025 integrated report and audited statements (incl. Note '
            '46.1.3), quarterly results releases; every input row in <code>inputs/assumptions.csv</code> with its page.'
            '</li><li><b>World Bank</b> Pink Sheet monthly prices (aluminium, DAP, gold), committed snapshot '
            '<code>inputs/prices_monthly.csv</code>.</li><li>Results commit <code>%s</code>. Rebuild: '
            '<code>python scripts/run_all.py --full</code>, then <code>python scripts/build_html_deck.py</code>.'
            '</li></ul>' % N("git_hash", "hash7"))
    body = head("Reproducibility and data", "Appendix") + '<div class="exhibit top">%s%s</div>' % (table, srcs)
    src = ("Every number is read from <code>results/credit.json</code> (<code>slides/html/number_check.md</code>). "
           "Frontier and ranking seed = base seed + the stream offset in <code>scripts/run_overnight.py</code> (q12).")
    return slide(10, body, cls="appx", source=src, sid="repro")


SLIDE_FNS = [s_title, s_hook, s_question, s_model, s_costs, s_data, s_policies, s_outages, s_risk, s_lender,
             s_method, s_repro]

# ---------------------------------------------------------------- assets
def b64(p):
    return base64.b64encode(p.read_bytes()).decode("ascii")


def font_css():
    faces = []
    for w, style, f in [(300, "normal", "300-normal"), (400, "normal", "400-normal"), (400, "italic", "400-italic"),
                        (600, "normal", "600-normal"), (700, "normal", "700-normal"), (800, "normal", "800-normal")]:
        faces.append("@font-face{font-family:'Open Sans';font-style:%s;font-weight:%d;font-display:block;"
                     "src:url(data:font/woff2;base64,%s) format('woff2');}" % (
                         style, w, b64(VENDOR / "fonts" / ("open-sans-latin-%s.woff2" % f))))
    return "\n".join(faces)


def katex_css():
    css = (VENDOR / "katex" / "katex.min.css").read_text(encoding="utf-8")

    def repl(m):
        srcs = m.group(1)
        w2 = re.search(r"url\((fonts/[^)]+\.woff2)\)", srcs)
        return "src:url(data:font/woff2;base64,%s) format(\"woff2\")" % b64(VENDOR / "katex" / w2.group(1))
    return re.sub(r"src:([^;}]+)", repl, css)


def page_css():
    return """
:root{--navy:%(NAVY)s;--paper:%(PAPER)s;--off:%(OFFWHITE)s;--grey:%(GREY)s;--lblue:%(LBLUE)s;--pblue:%(PBLUE)s;--red:%(RED)s;--rule:%(RULE)s}
*{box-sizing:border-box;margin:0;padding:0}
html,body{height:100%%;background:#1b1f24;overflow:hidden}
body{font-family:%(FONT)s;color:var(--navy);-webkit-font-smoothing:antialiased}
#stage{position:absolute;left:0;top:0;width:1920px;height:1080px;transform-origin:0 0}
.slide{position:absolute;inset:0;width:1920px;height:1080px;background:var(--paper);color:var(--navy);text-align:left;display:none;flex-direction:column;padding:45px 85px 0 85px;overflow:hidden}
.slide.active{display:flex}
.head{flex:none}
.title{font-weight:800;font-size:60px;line-height:1.12;letter-spacing:-0.5px;max-width:1750px;text-wrap:balance}
.kicker{display:flex;align-items:center;margin-top:30px;height:53px}
.kicker .bar{width:603px;height:53px;background:var(--navy);flex:none}
.kicker span{margin-left:45px;font-weight:700;font-size:46px;text-transform:uppercase;letter-spacing:0.5px}
.exhibit{flex:1;display:flex;flex-direction:column;align-items:center;justify-content:center;min-height:0}
.ylab{font-size:28px;color:var(--grey);margin-bottom:10px}
.chart text{font-family:%(FONT)s}
.takeaway{flex:none;align-self:center;margin-top:16px;width:1510px;min-height:83px;background:var(--navy);color:var(--off);font-weight:700;font-size:40px;display:flex;align-items:center;justify-content:center;text-align:center;padding:10px 40px;margin-bottom:24px}
.foot{flex:none;height:86px;display:flex;align-items:center;justify-content:space-between;gap:40px;border-top:0;font-size:24px;color:var(--grey);line-height:1.3}
.foot code{font-family:ui-monospace,Consolas,monospace;font-size:24px;color:var(--grey)}
.foot .pg{flex:none;font-weight:700;color:var(--navy)}
.rv{transition:opacity 200ms linear}
.rv.hidden{opacity:0}
.slide.dark{background:var(--navy);color:var(--off)}
.title-wrap{flex:1;display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center}
.title-wrap h1{font-weight:800;font-size:110px;line-height:1.1;letter-spacing:-1px;color:#fff}
.title-wrap .sub{font-weight:300;font-size:48px;margin-top:28px;color:var(--off)}
.title-wrap .author{font-weight:700;font-size:40px;margin-top:56px;color:#fff}
.title-wrap .affil{font-weight:400;font-size:32px;margin-top:10px;color:var(--off)}
.title-wrap .meta{font-weight:400;font-size:32px;margin-top:56px;color:var(--lblue)}
.exhibit.row{flex-direction:row;align-items:center;justify-content:space-between;gap:40px}
.exhibit.top{justify-content:flex-start;align-items:stretch;padding-top:40px}
.col-chart{display:flex;flex-direction:column}
.col-side{width:620px;flex:none;display:flex;flex-direction:column;gap:34px}
.steps{list-style:none;display:flex;flex-direction:column;gap:22px}
.steps li{display:flex;gap:20px;align-items:flex-start;font-size:28px;line-height:1.3}
.circ{flex:none;width:56px;height:56px;border-radius:50%%;background:var(--lblue);border:2px solid #0B5394;display:flex;align-items:center;justify-content:center;font-weight:700;font-size:28px}
.def{border-top:2px solid var(--rule);padding-top:18px}
.deflab{font-size:26px;font-weight:700;text-transform:uppercase;letter-spacing:0.5px;margin-bottom:6px}
.def .katex-display{margin:0;text-align:left}.defnote{font-size:27px;color:var(--grey);margin-top:8px;line-height:1.4}.defnote .katex{font-size:29px;white-space:nowrap}.def .katex{font-size:35px}
.caption{font-size:28px;color:var(--navy);margin-top:14px;max-width:1500px;text-align:center;line-height:1.35}
.caption.small{font-size:26px;color:var(--grey);margin-top:8px}
.caption .red,.red{color:var(--red)}
.legend{display:flex;gap:44px;font-size:26px;color:var(--grey);margin:24px 0 8px}
.legend i{display:inline-block;vertical-align:middle;margin-right:10px}
.legend .ln{width:40px;height:6px}
.legend .dot{width:24px;height:24px;border-radius:50%%;background:var(--navy)}
.legend .ring{width:24px;height:24px;border-radius:50%%;border:4px solid var(--navy)}
.legend .dia{width:20px;height:20px;transform:rotate(45deg);border:4px solid var(--red);background:#fff}
.legend .dia.blue{border:0;background:#2F6AA3}
.stats{display:flex;align-items:center;gap:90px}
.stat{text-align:center;width:560px}
.stat .big{font-weight:800;font-size:200px;line-height:1;letter-spacing:-4px}
.stat .unit{font-weight:700;font-size:40px;margin-top:6px}
.stat .what{font-size:34px;color:var(--grey);margin-top:10px}
.vs{font-size:44px;color:var(--grey);font-weight:300}
.tbl{border-collapse:collapse;width:1750px;font-size:30px;line-height:1.3}
.tbl thead th{background:var(--navy);color:var(--off);font-weight:700;text-align:left;padding:16px 24px}
.tbl tbody th{text-align:left;font-weight:700;padding:22px 24px;width:430px;vertical-align:top}
.tbl td{padding:22px 24px;border-bottom:1.5px solid var(--rule);vertical-align:top}
.tbl tbody th{border-bottom:1.5px solid var(--rule)}
.tbl .r{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
.tbl.compact{font-size:27px}.tbl.compact td,.tbl.compact tbody th{padding:10px 24px}.tbl.compact tbody th{width:620px}
.tbl code,.sources code{font-family:ui-monospace,Consolas,monospace;font-size:25px}
.sources{margin-top:24px;font-size:27px;line-height:1.4;padding-left:30px}
.sources li{margin-bottom:10px}
.method{list-style:none;display:flex;flex-direction:column;gap:16px;font-size:30px}
.method li{display:grid;grid-template-columns:760px 1fr;gap:50px;align-items:center;border-bottom:1.5px solid var(--rule);padding-bottom:16px;min-height:60px}
.method li .mlab:only-child{grid-column:1 / span 2}
.method li:last-child{border-bottom:0}
.method .mlab{font-weight:700}
.method .meq .katex{font-size:35px}
.method .meq .katex-display{margin:0;text-align:left}.katex-display>.katex{text-align:left}
@media print{
 html,body{overflow:visible;background:#fff}
 #stage{position:static;transform:none!important}
 .slide{display:flex!important;position:relative;page-break-after:always;break-after:page}
 .rv.hidden{opacity:1}
 #hud{display:none}
}
@page{size:1920px 1080px;margin:0}
""" % dict(NAVY=NAVY, PAPER=PAPER, OFFWHITE=OFFWHITE, GREY=GREY, LBLUE=LBLUE, PBLUE=PBLUE, RED=RED, RULE=RULE,
           FONT=FONT)


JS = r"""
(function(){
const slides=[...document.querySelectorAll('.slide')];
const SECS=JSON.parse(document.getElementById('script-data').textContent);
let cur=0, step=0;
const stage=document.getElementById('stage');
function fit(){const s=Math.min(innerWidth/1920,innerHeight/1080);stage.style.transform=`translate(${(innerWidth-1920*s)/2}px,${(innerHeight-1080*s)/2}px) scale(${s})`;}
function steps(i){return +slides[i].dataset.steps||0}
function render(){
  slides.forEach((s,i)=>s.classList.toggle('active',i===cur));
  slides[cur].querySelectorAll('.rv').forEach(e=>e.classList.toggle('hidden',+e.dataset.step>step));
  history.replaceState(null,'','#'+(cur+1)+(step?'.'+step:''));
  broadcast();
}
function next(){ if(step<steps(cur)){step++;} else if(cur<slides.length-1){cur++;step=0;} startClock(); render(); }
function prev(){ if(step>0){step--;} else if(cur>0){cur--;step=steps(cur);} render(); }
function go(i,s){cur=Math.max(0,Math.min(slides.length-1,i));step=Math.min(s||0,steps(cur));render();}
// ---------------- presenter link
let pres=null, t0=null, secT0={}, lastSec=null;
function startClock(){ if(t0===null){t0=Date.now();} }
function broadcast(){
  const sec=+slides[cur].dataset.sec;
  if(t0!==null && sec!==lastSec){secT0[sec]=secT0[sec]||Date.now(); lastSec=sec;}
  const msg={type:'state',cur,step,t0,secT0};
  if(pres && !pres.closed) pres.postMessage(msg,'*');
  if(window.opener && isPresenter) {}
}
const isPresenter=location.hash==='#presenter';
window.addEventListener('message',e=>{
  const d=e.data||{};
  if(d.type==='key' && !isPresenter) handleKey(d.key);
  if(d.type==='hello' && !isPresenter) broadcast();
  if(d.type==='state' && isPresenter) presRender(d);
});
function handleKey(k){
  if(['ArrowRight','ArrowDown','PageDown',' ','Enter','n'].includes(k)) next();
  else if(['ArrowLeft','ArrowUp','PageUp','Backspace','b'].includes(k)) prev();
  else if(k==='Home') go(0); else if(k==='End') go(slides.length-1,99);
  else if(k==='r'||k==='R'){t0=null;secT0={};lastSec=null;render();}
}
document.addEventListener('keydown',e=>{
  if(isPresenter){ if(window.opener) window.opener.postMessage({type:'key',key:e.key},'*'); e.preventDefault(); return; }
  if(e.key==='p'||e.key==='P'){ openPresenter(); return; }
  if(e.key==='f'||e.key==='F'){ document.fullscreenElement?document.exitFullscreen():document.documentElement.requestFullscreen(); return; }
  if([' ','ArrowDown','ArrowUp','PageDown','PageUp'].includes(e.key)) e.preventDefault();
  handleKey(e.key);
});
document.addEventListener('click',e=>{ if(!isPresenter && e.button===0 && !e.target.closest('a')) next(); });
function openPresenter(){
  pres=window.open(location.href.split('#')[0]+'#presenter','presenter','width=1500,height=900');
  if(!pres){ alertless(); return; }
  setTimeout(broadcast,600);
}
function alertless(){ document.getElementById('hud').textContent='Pop-up blocked: allow pop-ups for this file, then press P again.'; document.getElementById('hud').style.display='block'; }
// ---------------- presenter view
function fmt(ms){ if(ms<0)ms=0; const s=Math.floor(ms/1000); return Math.floor(s/60)+':'+String(s%60).padStart(2,'0'); }
let P=null;
function presInit(){
  document.body.classList.add('presenter');
  document.body.innerHTML=`<div id="pv">
   <div class="pv-cur"><div class="pv-lab">Current <span id="pv-pos"></span></div><div class="pv-frame" id="pv-curf"></div></div>
   <div class="pv-side"><div class="pv-lab">Next</div><div class="pv-frame small" id="pv-nextf"></div>
     <div class="pv-timers"><div><div class="pv-lab">Total elapsed</div><div id="pv-tot" class="pv-huge"></div><div id="pv-totnote" class="pv-note"></div><div id="pv-pace" class="pv-note"></div></div>
     <div><div class="pv-lab">Section</div><div id="pv-sec" class="pv-big"></div><div id="pv-sectarget" class="pv-note"></div></div></div></div>
   <div class="pv-script"><div class="pv-lab" id="pv-secname"></div><div id="pv-text"></div></div></div>`;
  P={state:null};
  window.opener && window.opener.postMessage({type:'hello'},'*');
  setInterval(tick,250);
}
function clone(i,target,w){
  target.innerHTML='';
  if(i<0||i>=slides.length){target.innerHTML='<div class="pv-end">End</div>';return;}
  const c=slides[i].cloneNode(true); c.classList.add('active'); c.style.transform=`scale(${w/1920})`; c.style.transformOrigin='0 0';
  target.style.width=w+'px'; target.style.height=(w*1080/1920)+'px'; target.appendChild(c); return c;
}
function presRender(d){
  P.state=d;
  const c=clone(d.cur,document.getElementById('pv-curf'),860);
  if(c) c.querySelectorAll('.rv').forEach(e=>e.classList.toggle('hidden',+e.dataset.step>d.step));
  const nxt = d.step<steps(d.cur) ? d.cur : d.cur+1;
  const n=clone(nxt,document.getElementById('pv-nextf'),520);
  if(n && nxt===d.cur) n.querySelectorAll('.rv').forEach(e=>e.classList.toggle('hidden',+e.dataset.step>d.step+1));
  if(n && nxt!==d.cur) n.querySelectorAll('.rv').forEach(e=>e.classList.add('hidden'));
  document.getElementById('pv-pos').textContent=`${d.cur+1} / ${slides.length}`+(steps(d.cur)?`  ·  reveal ${d.step}/${steps(d.cur)}`:'');
  const sec=+slides[d.cur].dataset.sec, appx=sec>=SECS.length, S=SECS[Math.min(sec,SECS.length-1)];
  document.getElementById('pv-secname').textContent=appx?'Appendix (not in the script)':`${sec===0?'Title':sec+1}. ${S.name}  (${fmt(S.start*1000)} to ${fmt(S.end*1000)})`;
  const notes=(appx?[]:S.notes).map(n=>'<li>'+n+'</li>').join('');
  document.getElementById('pv-text').innerHTML=(appx?'':S.items.map(it=>it.cue?'<p class="cue">'+it.text+'</p>':'<p>'+it.text+'</p>').join(''))+(notes?'<div class="pv-notes"><div class="pv-lab">Speaker notes</div><ul>'+notes+'</ul></div>':'');
  tick();
}
function tick(){
  if(!P||!P.state) return; const d=P.state, now=Date.now();
  const sec=+slides[d.cur].dataset.sec, S=SECS[Math.min(sec,SECS.length-1)];
  const tot = d.t0? now-d.t0 : 0;
  const secEl = d.secT0[sec]? now-d.secT0[sec] : 0;
  const tgt=(S.end-S.start)*1000;
  const se=document.getElementById('pv-sec'); se.textContent=fmt(secEl)+' / '+fmt(tgt); se.classList.toggle('over',secEl>tgt);
  document.getElementById('pv-sectarget').textContent='section target '+fmt(tgt);
  const te=document.getElementById('pv-tot'); const end=SECS[SECS.length-1].end*1000; te.textContent=fmt(tot); te.classList.toggle('over',tot>=570000);
  document.getElementById('pv-totnote').textContent='target '+fmt(end)+'  ·  red at 9:30';
  const pace=document.getElementById('pv-pace');
  if(!d.t0){pace.textContent='starts on first advance';return;}
  const late = tot - S.end*1000, early = S.start*1000 - tot;
  pace.textContent = late>0 ? ('behind by '+fmt(late)) : early>0 ? ('ahead by '+fmt(early)) : 'on schedule';
  pace.classList.toggle('over',late>0);
}
if(isPresenter){ presInit(); }
else{ addEventListener('resize',fit); fit(); fromHash(); addEventListener('hashchange',fromHash); }
function fromHash(){ const h=location.hash.match(/^#(\d+)(?:\.(\d+))?$/); if(!h){render();return;} const i=+h[1]-1, s=+(h[2]||0); if(i!==cur||s!==step) go(i,s); else render(); }
// ---------------- math
document.querySelectorAll('.tex').forEach(el=>katex.render(el.dataset.tex,el,{displayMode:el.classList.contains('display'),throwOnError:true,output:'html'}));
})();
"""

PRES_CSS = """
body.presenter{background:#111418;color:#e7e8ea;overflow:auto}
#pv{display:grid;grid-template-columns:880px 560px;grid-template-rows:auto 1fr;gap:20px 30px;padding:24px;font-family:'Open Sans',sans-serif}
.pv-lab{font-size:15px;letter-spacing:1px;text-transform:uppercase;color:#9fc5e8;margin-bottom:8px;font-weight:700}
.pv-frame{position:relative;overflow:hidden;background:#fff;outline:1px solid #333}
.pv-frame .slide{position:absolute;left:0;top:0}
.pv-big{font-size:44px;font-weight:800;font-variant-numeric:tabular-nums}
.pv-huge{font-size:96px;line-height:1;font-weight:800;font-variant-numeric:tabular-nums}
.pv-huge.over{color:#ff3b3b}
.pv-big.over,.pv-note.over{color:#ff6b6b}
.pv-note{font-size:20px;color:#aab}
.pv-timers{display:grid;grid-template-columns:1.3fr 1fr;gap:16px;margin-top:24px}
.pv-script{grid-column:1 / span 2;font-size:38px;line-height:1.5;max-width:1440px}
.pv-script p{margin-bottom:22px}
.pv-script p.cue{color:#ffe600;font-weight:800;font-size:40px;letter-spacing:.5px;margin:26px 0}
.pv-end{color:#555;padding:40px;font-size:30px}
.pv-notes{border-top:1px solid #333;margin-top:10px;padding-top:12px;font-size:24px;color:#cdd}
.pv-notes li{margin:0 0 10px 22px}
#hud{display:none;position:fixed;left:20px;bottom:20px;background:#C00000;color:#fff;padding:10px 16px;font:16px 'Open Sans',sans-serif;z-index:9}
"""


# ---------------------------------------------------------------- speaker notes and script edits
import csv  # noqa: E402


def csv_row(path, **match):
    """(line number, row) of the first row in inputs/<path> whose columns equal match; line 1 is the header."""
    with open(ROOT / "inputs" / path, encoding="utf-8", newline="") as f:
        for i, row in enumerate(csv.DictReader(f), start=2):
            if all(row.get(k) == v for k, v in match.items()):
                return i, row
    raise KeyError("%s: no row %r" % (path, match))


def cite(path, line):
    return "<code>inputs/%s</code> line %d" % (path, line)


def build_notes():
    """Spoken-only figures with their source rows, computed from the input files (never typed)."""
    notes = {i: [] for i in range(1, len(SECTIONS) + 1)}
    segs = ("aluminum", "bmnm", "phosphate")

    def share(period):
        rows = {g: csv_row("segments.csv", period=period, segment=g) for g in segs}
        tot = sum(float(r[1]["ebitda"]) for r in rows.values())
        ph = float(rows["phosphate"][1]["ebitda"])
        lines = ", ".join(str(rows[g][0]) for g in segs)
        return ph, tot, ph / tot, lines, rows["phosphate"][1]["source"]

    ph, tot, sh, ln, src = share("FY25")
    ph2, tot2, sh2, ln2, src2 = share("Q2-26")
    notes[2].append(
        "Spoken only: <b>in 2025</b> phosphate was more than half of segment EBITDA: SAR %s m of %s m = %.1f%% "
        "(FY25; %s lines %s; %s). Say the year: in Q2-26 the share was %.0f%% (SAR %s m of %s m; lines %s; %s). "
        "Segment EBITDA = aluminium + BMNM + phosphate, before corporate." % (
            _num(ph, 0), _num(tot, 0), sh * 100, "<code>inputs/segments.csv</code>", ln, src, sh2 * 100, _num(ph2, 0),
            _num(tot2, 0), ln2, src2))
    l1, r1 = csv_row("assumptions.csv", key="dap_production_kmt", period="Q2-26")
    l0, r0 = csv_row("assumptions.csv", key="dap_production_kmt", period="Q2-25")
    le, re_ = csv_row("disruption_events.csv", event="hormuz_2026_maaden")
    notes[7].append(
        "Spoken only: DAP output <b>in Q2-26, year on year</b>: %s kt vs %s kt = %.1f%% (%s and %s, %s p.%s). "
        "Press report of the same figure: %s (<code>hormuz_2026_maaden</code>). Not a full-year or 2026-to-date figure." % (
            _num(float(r1["value"]), 0), _num(float(r0["value"]), 0),
            (float(r1["value"]) / float(r0["value"]) - 1) * 100, cite("assumptions.csv", l1),
            cite("assumptions.csv", l0), r1["source"], r1["page"], cite("disruption_events.csv", le)))
    rep = (ROOT / "docs" / "final_report.md").read_text(encoding="utf-8").splitlines()
    ln = next(i for i, l in enumerate(rep, start=1) if l.startswith("- **Crossing curves.**"))
    notes[3].append("Why the pass-through 0.50 curve ends above 1.00 at high capex (<code>docs/final_report.md</code> "
                    "line %d): %s" % (ln, html.escape(rep[ln - 1].split("**Crossing curves.**", 1)[1].strip())))
    la, ra = csv_row("assumptions.csv", key="price_anchor_date")
    notes[8].append(
        "Period: the \"2026 prices\" are the monthly Pink Sheet prices for %s (%s, <code>price_anchor_date</code>: "
        "%s), against FY25 averages." % (ra["value"][:7], cite("assumptions.csv", la), ra["note"]))
    return notes


def edited_sections():
    """Presenter items per section (cue paragraphs flagged), straight from script_final.md."""
    return [[{"cue": it["cue"], "text": html.escape(it["text"])} for it in sec["items"]] for sec in SECTIONS]


def build():
    slides = [f() for f in SLIDE_FNS]
    parts = []
    for i, s in enumerate(slides):
        foot = ""
        if s["cls"] != "dark":
            foot = '<footer class="foot"><div class="src">%s</div><div class="pg">%d</div></footer>' % (s["source"], i + 1)
        parts.append('<section class="slide %s" id="s-%s" data-sec="%d" data-steps="%d">%s%s</section>' % (
            s["cls"], s["sid"], s["sec"], s["steps"], s["body"], foot))
    paras = edited_sections()
    notes = build_notes()
    def pack(sec, items, nts):
        return {"name": sec["name"], "start": sec["start"], "end": sec["end"], "items": items, "notes": nts}
    script_json = json.dumps([pack(TITLE_SEC, [{"cue": it["cue"], "text": html.escape(it["text"])}
                                               for it in TITLE_SEC["items"]], [])] +
                             [pack(sec, paras[i], notes[i + 1]) for i, sec in enumerate(SECTIONS)])
    words_total = sum(len(p.split()) for sec in [TITLE_SEC] + SECTIONS for p in sec["paras"])
    print("spoken words %d (%.1f min at 140 wpm); target %d:%02d" % (words_total, words_total / 140,
                                                                    TOTAL_TARGET // 60, TOTAL_TARGET % 60))
    doc = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Ma'aden capex frontier: INDENG 174 video deck</title>
<style>%s</style><style>%s</style><style>%s%s</style>
</head><body><div id="stage">%s</div><div id="hud"></div>
<script type="application/json" id="script-data">%s</script>
<script>%s</script><script>%s</script>
</body></html>
""" % (font_css(), katex_css(), page_css(), PRES_CSS, "\n".join(parts), script_json.replace("</", "<\\/"),
       (VENDOR / "katex" / "katex.min.js").read_text(encoding="utf-8"), JS)
    (OUT / "deck.html").write_text(doc, encoding="utf-8")
    print("wrote %s (%d slides, %d numbers, %.0f KB)" % (OUT / "deck.html", len(slides), len(REGISTRY),
                                                          len(doc.encode("utf-8")) / 1024))


NUMWORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "ten": 10, "fifteen": 15, "half": 0.5,
            "ten thousand": 10000, "a hundred thousand": 100000, "two million": 2000000}


def spoken_numbers(text):
    """Numeric tokens in spoken text: digits, plus the number words the script uses."""
    out = [m.group(0) for m in re.finditer(r"\d+(?:[.,]\d+)*", text)]
    low = text.lower()
    for w in sorted(NUMWORDS, key=len, reverse=True):
        for m in re.finditer(r"\b%s\b" % w, low):
            out.append(w)
        low = re.sub(r"\b%s\b" % w, " ", low)
    return out


def check():
    doc = (OUT / "deck.html").read_text(encoding="utf-8")
    rows, bad = [], 0
    shown_by_sec = {}
    for sm in re.finditer(r'<section class="slide[^"]*" id="s-([^"]+)" data-sec="(\d+)"(.*?)</section>', doc, re.S):
        sid, sec, inner = sm.group(1), int(sm.group(2)), sm.group(3)
        spoken = " ".join(SECTIONS[sec - 1]["paras"]) if 0 < sec <= len(SECTIONS) else ""
        found = []
        for m in re.finditer(r'<(span|tspan) class="num" data-key="([^"]+)" data-fmt="([^"]+)">([^<]*)</\1>', inner):
            found.append((html.unescape(m.group(2)), m.group(3), m.group(4), "text"))
        for m in re.finditer(r'class="tex[^"]*" data-tex="([^"]*)" data-nums="([^"]*)"', inner):
            src = html.unescape(m.group(1))
            for key, fmt, text in json.loads(html.unescape(m.group(2))):
                found.append((key, fmt, text if text in src else "MISSING:" + text, "KaTeX"))
        for key, fmt, shown, where in found:
            val = get(key)
            ok = FMT[fmt](val) == shown
            bad += not ok
            shown_by_sec.setdefault(sec, set()).add(shown.lstrip("+-").replace(",", ""))
            core = shown.lstrip("+-").replace(",", "")
            in_script = "n/a" if not spoken else ("yes" if re.search(r"(?<![\d.])%s(?![\d])" % re.escape(core),
                                                                    spoken.replace(",", "")) else "no")
            vs = json.dumps(val) if not isinstance(val, dict) else json.dumps(
                {k: val[k] for k in ("p", "diff", "lo", "hi", "n", "slope") if k in val})
            rows.append("| %s | %s%s | `%s` | `%s` | %s | %s |" % (
                sid, shown, " (KaTeX)" if where == "KaTeX" else "", key.replace("|", "\\|"), vs[:80],
                "yes" if ok else "NO", in_script))
    md = ["# Number check", "",
          "Generated by `python scripts/build_html_deck.py --check` from `slides/html/deck.html`. For every number on "
          "a slide (text, SVG labels and KaTeX) the check re-reads the key from `results/credit.json`, re-applies the "
          "format named in the deck and compares it with what is shown. *In script* says whether the same figure is "
          "spoken in that section of `docs/video_script.md` (n/a for the title and appendix; *no* is expected for "
          "sample sizes, seeds, CI bounds and axis-side labels, which are shown but not spoken).", "",
          "Rows: %d. Mismatches: %d." % (len(rows), bad), "",
          "| Slide | Shown | credit.json key | Value | Match | In script |", "|---|---|---|---|---|---|"] + rows
    (OUT / "number_check.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("number_check.md: %d rows, %d mismatches" % (len(rows), bad))
    # spoken numbers that no slide of that section shows: candidates for the period check
    paras = edited_sections()
    for i, sec in enumerate(SECTIONS, start=1):
        text = " ".join(p for p in SECTIONS[i - 1]["paras"])
        miss = [n for n in spoken_numbers(text) if n.replace(",", "") not in shown_by_sec.get(i, set())]
        print("  %d %-32s spoken, not on slide: %s" % (i, sec["name"], ", ".join(miss) or "-"))
    return bad


if __name__ == "__main__":
    if "--check" in sys.argv:
        sys.exit(1 if check() else 0)
    build()
