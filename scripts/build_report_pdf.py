"""Render docs/final_report.md to docs/final_report.html and docs/final_report.pdf.

Not part of run_all.py: it needs the `markdown` package (not in requirements.txt) and Microsoft Edge or Chrome for
headless printing. Usage:
    python scripts/build_report_pdf.py [--browser PATH] [--pylib DIR]
--pylib adds a folder with the markdown package to the import path (for example a pip --target scratch folder).
Inline math $...$ becomes \\(...\\) and display math $$...$$ becomes \\[...\\] for MathJax; figures are embedded as base64,
so the HTML is self-contained apart from the MathJax script."""
import base64
import html
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"


def arg(name, default=None):
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else default


def front_matter(text):
    m = re.match(r"---\n(.*?)\n---\n", text, re.S)
    meta = dict(re.findall(r'^(\w+):\s*"(.*)"\s*$', m.group(1), re.M))
    return meta, text[m.end():]


def protect_math(text):
    """Swap math for placeholders so markdown leaves it alone; returns text and the restore map."""
    store = {}

    def keep(tex, display):
        k = f"MATHPLACEHOLDER{len(store)}X"
        store[k] = (r"\[" + tex + r"\]") if display else (r"\(" + tex + r"\)")
        return k
    text = re.sub(r"\$\$(.+?)\$\$", lambda m: keep(m.group(1).strip(), True), text, flags=re.S)
    text = re.sub(r"(?<![\\$])\$([^$\n]+?)\$", lambda m: keep(m.group(1), False), text)
    return text, store


def embed_images(body, base):
    def sub(m):
        src = m.group(1)
        if src.startswith("data:"):
            return m.group(0)
        data = base64.b64encode((base / src).resolve().read_bytes()).decode()
        return f'src="data:image/png;base64,{data}"'
    return re.sub(r'src="([^"]+\.png)"', sub, body)


def main():
    if arg("--pylib"):
        sys.path.insert(0, arg("--pylib"))
    import markdown
    src = (DOCS / "final_report.md").read_text(encoding="utf-8")
    if "\x08" in src:
        raise ValueError("final_report.md contains a backspace character (a broken \\b escape)")
    meta, body_md = front_matter(src)
    body_md, store = protect_math(body_md)
    body = markdown.markdown(body_md, extensions=["tables", "fenced_code"])
    for k, v in store.items():
        body = body.replace(k, html.escape(v, quote=False))
    body = embed_images(body, DOCS)
    head = (DOCS / "report_head.html").read_text(encoding="utf-8").replace("{title}", html.escape(meta["title"]))
    page = (head + "<body>\n<header class=\"title-block\">\n"
            f"  <h1 class=\"title\">{html.escape(meta['title'])}</h1>\n"
            f"  <p class=\"subtitle\">{html.escape(meta['subtitle'])}</p>\n"
            f"  <p class=\"byline\">{html.escape(meta['author'])} · {html.escape(meta['date'])}</p>\n"
            "</header>\n<main>\n" + body + "\n</main>\n</body>\n</html>\n")
    out_html = DOCS / "final_report.html"
    out_html.write_text(page, encoding="utf-8", newline="\n")
    browser = arg("--browser", EDGE)
    out_pdf = DOCS / "final_report.pdf"
    subprocess.run([browser, "--headless", "--disable-gpu", "--no-pdf-header-footer", "--virtual-time-budget=20000",
                    f"--print-to-pdf={out_pdf}", out_html.resolve().as_uri()], check=True)
    print(f"wrote {out_html.relative_to(ROOT)} and {out_pdf.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
