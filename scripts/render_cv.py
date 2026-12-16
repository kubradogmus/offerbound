"""Render a CV JSON file to an A4 PDF in a clean, ATS-friendly one-column layout.

Usage: python3 render_cv.py cv.json out.pdf
"""

import html
import json
import re
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

CSS = """
@page { size: A4; margin: 15mm 14mm 14mm 14mm; }
* { box-sizing: border-box; }
body { font-family: Arial, "Liberation Sans", Helvetica, sans-serif; font-size: 10.5pt;
       color: #000; margin: 0; line-height: 1.28; }
.name { text-align: center; color: #1F3864; font-weight: bold; font-size: 13pt; margin: 0 0 6pt; }
.title { text-align: center; color: #1F3864; font-weight: bold; font-size: 12pt; margin: 0 0 6pt; }
.contact { border-top: 1px solid #000; padding-top: 2pt; display: grid;
           grid-template-columns: 58% 42%; column-gap: 0; row-gap: 0; }
.contact div { white-space: nowrap; }
.contact .lbl { font-weight: bold; display: inline-block; }
.contact .l1 { width: 46pt; } .contact .l2 { width: 48pt; }
a { color: #1155CC; }
h2 { color: #2E74B5; font-size: 11pt; font-weight: bold; margin: 12pt 0 3pt; text-transform: uppercase; }
h2.ruled { border-bottom: 1px solid #000; padding-bottom: 2pt; margin-bottom: 5pt; }
p { margin: 0 0 3pt; text-align: justify; }
.job { display: flex; justify-content: space-between; font-weight: bold; margin: 6pt 0 3pt; break-after: avoid; }
.job .date { font-weight: normal; margin-left: 4pt; }
ul { margin: 0; padding-left: 15pt; }
ul.dots { list-style: none; padding-left: 0; }
ul.dots li { position: relative; padding-left: 15pt; }
ul.dots li::before { content: "\\25CF"; position: absolute; left: 1pt; font-size: 9pt; top: 1pt; }
li { margin: 0 0 5pt; text-align: justify; }
.serif li { font-family: "Times New Roman", "Liberation Serif", serif; font-size: 10.5pt; margin-bottom: 1pt; }
.serif li b { font-family: Arial, "Liberation Sans", sans-serif; }
ul.small li { margin-bottom: 1pt; }
.edu { display: flex; justify-content: space-between; margin: 5pt 0 1pt; break-after: avoid; }
.edu b { font-weight: bold; }
.row { display: flex; justify-content: space-between; }
section { break-inside: auto; }
.plain p { text-align: left; }
"""


def md(text: str) -> str:
    """Escape text, then allow **bold** and [label](url)."""
    out = html.escape(text)
    out = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", out)
    out = re.sub(r"\[(.+?)\]\((.+?)\)", r'<a href="\2">\1</a>', out)
    return out


def render(cv: dict) -> str:
    c = cv["contact"]
    parts = [
        f'<div class="name">{md(cv["name"].upper())}</div>',
        f'<div class="title">{md(cv["title"])}</div>',
        '<div class="contact">'
        f'<div><span class="lbl l1">E-mail</span>: <a href="mailto:{c["email"]}">{md(c["email"])}</a></div>'
        f'<div><span class="lbl l2">Phone</span>: {md(c["phone"])}</div>'
        f'<div><span class="lbl l1">Linkedin</span>: <a href="https://{c["linkedin"]}">{md(c["linkedin"])}</a></div>'
        f'<div><span class="lbl l2">Address</span>: {md(c["address"])}</div>'
        + (
            f'<div><span class="lbl l1">GitHub</span>: <a href="https://{c["github"]}">{md(c["github"])}</a></div>'
            if c.get("github")
            else ""
        )
        + "</div>",
        '<h2>Summary</h2>',
        f'<p>{md(cv["summary"])}</p>',
        '<h2 class="ruled">Work Experience</h2>',
    ]
    for job in cv["experience"]:
        bullets = "".join(f"<li>{md(b)}</li>" for b in job["bullets"])
        parts.append(
            f'<div class="job"><span>{md(job["company"])}<span class="date">{md(job["dates"])}</span></span>'
            f'<span>{md(job["role"])}</span></div><ul class="dots">{bullets}</ul>'
        )

    parts.append("<h2>Technical Skills</h2><ul class='small'>")
    parts += [f"<li><b>{md(k)}:</b> {md(v)}</li>" for k, v in cv["skills"].items()]
    parts.append("</ul>")

    if cv.get("soft_skills"):
        parts.append(f'<h2>Soft Skills</h2><div class="plain"><p>{md(cv["soft_skills"])}</p></div>')

    parts.append('<h2 class="ruled">Projects</h2><ul class="serif">')
    parts += [f"<li><b>{md(p['name'])}:</b> {md(p['description'])}</li>" for p in cv["projects"]]
    parts.append("</ul>")

    parts.append('<h2 class="ruled">Education</h2>')
    for e in cv["education"]:
        parts.append(
            f'<div class="edu"><b>{md(e["school"])}</b><span>{md(e["dates"])}</span></div>'
            f'<p style="text-align:left">{md(e["degree"])}</p>'
        )
        if e.get("details"):
            parts.append(f"<p>{md(e['details'])}</p>")

    parts.append('<h2 class="ruled">Certifications</h2><ul class="dots small">')
    parts += [
        f'<li class="row"><span>{md(x["name"])}</span><span>{md(x["date"])}</span></li>'
        for x in cv["certifications"]
    ]
    parts.append("</ul>")

    parts.append('<h2 class="ruled">Language Competencies</h2><ul class="dots small">')
    parts += [f"<li>{md(x)}</li>" for x in cv["languages"]]
    parts.append("</ul>")

    return f"<!doctype html><html><head><meta charset='utf-8'><style>{CSS}</style></head><body>{''.join(parts)}</body></html>"


def main() -> None:
    src, out = Path(sys.argv[1]), Path(sys.argv[2])
    page_html = render(json.loads(src.read_text(encoding="utf-8")))
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        page.set_content(page_html, wait_until="load")
        page.pdf(path=str(out), format="A4", print_background=True, prefer_css_page_size=True)
        browser.close()
    print(out)


if __name__ == "__main__":
    main()
