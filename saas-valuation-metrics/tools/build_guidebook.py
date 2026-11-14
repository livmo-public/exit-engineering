"""Build the SaaS valuation metrics guidebook (HTML and PDF) from the Markdown master.

The style block and the two logo images come from the SaaS Sellability Checklist, byte for byte, as in the
QoE Readiness guidebook. One extra style block sets the flowing text. The page text comes from
guidebook/saas-valuation-metrics-guidebook.md. The PDF comes from headless Chrome.

Page rules:
  - The text before the first "##" heading is the cover.
  - Each "##" heading starts a part page, with the text below it.
  - Each "###" heading starts a content page. A "<!-- pagebreak -->" line starts a continuation page.

Usage: python tools/build_guidebook.py [--no-pdf] [--no-check]
"""
import argparse
import base64
import html
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_REPO = ROOT.parent
CHECKLIST = Path("saas/saas-sellability-checklist/detailed/saas-sellability-checklist-1-under-500k-arr.html")
GUIDEBOOK_MD = ROOT / "guidebook" / "saas-valuation-metrics-guidebook.md"
OUT_HTML = ROOT / "guidebook" / "saas-valuation-metrics-guidebook.html"
OUT_PDF = ROOT / "guidebook" / "saas-valuation-metrics-guidebook.pdf"
CHROME = Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe")

LIABILITY = "Designed by LIVMO. LIVMO is not responsible for the output."
VALUATION_LABEL = "Owner-prepared estimate, not an appraisal or a fairness opinion."
LICENSE_LINE = "This guidebook is licensed under CC BY-NC-ND 4.0."
FOOTER_TEXT = f"{LIABILITY} {VALUATION_LABEL} {LICENSE_LINE}"
TITLE = "SaaS valuation metrics guidebook"
FLOW_HEIGHT_PX = 800

FOOTER_COLOR = {"ink": "var(--ocean-200)", "white": "var(--gray-600)"}
DARK = {"ink"}

FLOW_STYLE = """<style>
.flow{height:%dpx;overflow:hidden;font-size:13.5px;line-height:1.42;color:var(--gray-700)}
.flow p{max-width:none;font-size:13.5px;line-height:1.42;margin-bottom:6px}
.flow .sub{font-family:var(--display);font-weight:700;font-size:12.5px;letter-spacing:.1em;text-transform:uppercase;color:var(--ocean-600);margin:9px 0 3px}
.flow ul,.flow ol{margin:0 0 6px 20px}
.flow li{font-size:13.5px;line-height:1.4;padding:1px 0}
.flow b{color:var(--ink-900);font-weight:600}
.flow code{font-family:Consolas,monospace;font-size:.92em;background:var(--gray-100);padding:0 4px}
.flow pre{font-family:Consolas,monospace;font-size:12px;line-height:1.4;background:var(--gray-100);padding:5px 10px;margin:2px 0 6px;white-space:pre-wrap}
.flow blockquote{border-left:3px solid var(--ocean-300);padding-left:10px;margin:2px 0 6px;font-style:italic}
.flow a{color:var(--ocean-600)}
table.tbl{border-collapse:collapse;width:100%%;margin:3px 0 7px;font-size:12px;line-height:1.35}
table.tbl th{text-align:left;font-weight:700;color:var(--ink-900);border-bottom:2px solid var(--ocean-600);padding:3px 8px 3px 0}
table.tbl td{border-bottom:1px solid var(--gray-200);padding:3px 8px 3px 0;vertical-align:top}
.g-ink .flow{color:var(--cream-50)}
.g-ink .flow p,.g-ink .flow li{font-size:16px;line-height:1.5}
.g-ink .flow b{color:var(--white)}
</style>""" % FLOW_HEIGHT_PX


# ---- brand sources ------------------------------------------------------------------

def read_checklist(repo_root: Path) -> str:
    return (Path(repo_root) / CHECKLIST).read_text(encoding="utf-8")


def extract_style(checklist: str) -> str:
    """The checklist style block, byte for byte."""
    match = re.search(r"<style>.*?</style>", checklist, flags=re.S)
    if not match:
        raise ValueError("checklist has no style block")
    return match.group(0)


def extract_logos(checklist: str) -> dict[str, str]:
    """The data URI of the logo for light pages and for dark pages."""
    dark = re.search(r'<div class="cover-logo"><img src="(data:image/png;base64,[^"]+)"', checklist)
    light = re.search(r'<section class="page g-white"><div class="logo"><img src="(data:image/png;base64,[^"]+)"',
                      checklist)
    if not (dark and light):
        raise ValueError("checklist logos not found")
    return {"dark": dark.group(1), "light": light.group(1)}


def png_size(data_uri: str) -> tuple[int, int]:
    """Width and height of a base64 PNG data URI, from the PNG header."""
    raw = base64.b64decode(data_uri.split(",", 1)[1][:40])
    return int.from_bytes(raw[16:20], "big"), int.from_bytes(raw[20:24], "big")


def logo_style(logos: dict[str, str]) -> str:
    """One style block that holds each logo once, in place of one image copy on every page."""
    rules = []
    for tone in ("light", "dark"):
        uri = logos[tone]
        w, h = png_size(uri)
        rules.append(f'.lg-{tone}{{width:{round(34 * w / h)}px;background-image:url({uri})}}'
                     f'.lg-cover.lg-{tone}{{width:{round(128 * w / h)}px;height:128px}}')
    return ("<style>.lg{height:34px;background-repeat:no-repeat;background-position:left center;"
            "background-size:contain}" + "".join(rules) + "</style>")


# ---- Markdown ------------------------------------------------------------------------

def esc(text: str) -> str:
    return html.escape(text, quote=True)


def inline(text: str) -> str:
    """Escape text; turn `code`, **bold**, and [text](url) into tags."""
    out = []
    for i, part in enumerate(re.split(r"`([^`]+)`", text)):
        if i % 2:
            out.append(f"<code>{esc(part)}</code>")
            continue
        safe = esc(part)
        safe = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", safe).replace("*", "")
        safe = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r'<a href="\2">\1</a>', safe)
        out.append(safe)
    return "".join(out)


def parse_blocks(lines: list[str]) -> list[tuple]:
    """Turn Markdown lines into blocks: (kind, payload)."""
    blocks: list[tuple] = []
    i = 0
    while i < len(lines):
        line = lines[i]
        stripped = line.strip()
        if not stripped:
            i += 1
        elif stripped.startswith("```"):
            body = []
            i += 1
            while i < len(lines) and not lines[i].strip().startswith("```"):
                body.append(lines[i])
                i += 1
            i += 1
            blocks.append(("code", "\n".join(body)))
        elif stripped == "<!-- pagebreak -->":
            blocks.append(("pagebreak", None))
            i += 1
        elif m := re.match(r"^(#{1,4}) (.+)$", stripped):
            blocks.append((f"h{len(m.group(1))}", m.group(2).strip()))
            i += 1
        elif stripped.startswith("|"):
            rows = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                rows.append([c.strip() for c in lines[i].strip().strip("|").split("|")])
                i += 1
            rows = [r for r in rows if not re.match(r"^[\s:-]+$", "".join(r))]
            blocks.append(("table", rows))
        elif stripped.startswith(">"):
            body = []
            while i < len(lines) and lines[i].strip().startswith(">"):
                body.append(lines[i].strip().lstrip(">").strip())
                i += 1
            blocks.append(("quote", " ".join(body)))
        elif re.match(r"^([-*]|\d+\.)\s", stripped):
            ordered = bool(re.match(r"^\d+\.", stripped))
            items: list[str] = []
            while i < len(lines) and lines[i].strip():
                cur = lines[i].strip()
                if re.match(r"^([-*]|\d+\.)\s", cur):
                    items.append(re.sub(r"^([-*]|\d+\.)\s+", "", cur))
                else:
                    items[-1] += " " + cur
                i += 1
            blocks.append(("ol" if ordered else "ul", items))
        else:
            body = []
            while (i < len(lines) and lines[i].strip() and not lines[i].strip().startswith(("#", "|", "```", ">"))
                   and not re.match(r"^([-*]|\d+\.)\s", lines[i].strip())):
                body.append(lines[i].strip())
                i += 1
            blocks.append(("p", " ".join(body)))
    return blocks


def render_block(kind: str, payload) -> str:
    if kind == "p":
        return f"<p>{inline(payload)}</p>"
    if kind in ("ul", "ol"):
        return f"<{kind}>" + "".join(f"<li>{inline(item)}</li>" for item in payload) + f"</{kind}>"
    if kind == "table":
        head, *rows = payload
        th = "".join(f"<th>{inline(c)}</th>" for c in head)
        body = "".join("<tr>" + "".join(f"<td>{inline(c)}</td>" for c in r) + "</tr>" for r in rows)
        return f'<table class="tbl"><thead><tr>{th}</tr></thead><tbody>{body}</tbody></table>'
    if kind == "code":
        return f"<pre>{esc(payload)}</pre>"
    if kind == "quote":
        return f"<blockquote>{inline(payload)}</blockquote>"
    if kind == "h4":
        return f'<div class="sub">{esc(payload)}</div>'
    if kind == "h3":
        return f"<h3>{esc(payload)}</h3>"
    raise ValueError(kind)


def render(blocks: list[tuple]) -> str:
    return "\n".join(render_block(k, p) for k, p in blocks)


# ---- pages ---------------------------------------------------------------------------

def footer(background: str) -> str:
    return (f'<div style="position:absolute;left:64px;right:132px;bottom:22px;font-size:10.5px;line-height:1.35;'
            f'color:{FOOTER_COLOR[background]}">{esc(FOOTER_TEXT)}</div>')


def page(background: str, number: int, body: str, cover: bool = False) -> str:
    tone = "dark" if background in DARK else "light"
    if cover:
        top = f'<div class="cover-logo"><div class="lg lg-cover lg-{tone}"></div></div>'
        style, pageno = ' style="padding-top:64px"', ""
    else:
        top = f'<div class="logo"><div class="lg lg-{tone}"></div></div>'
        style, pageno = "", f'<div class="pageno">{number}</div>'
    return (f'<section class="page g-{background}"{style}>{top}\n{body}\n'
            f'{footer(background)}{pageno}</section>')


def flow(number: int, inner: str) -> str:
    return f'<div class="flow" data-page="{number}">{inner}</div>'


def title_html(text: str, size: int = 34) -> str:
    return (f'<div class="title" style="font-size:{size}px;line-height:1.1;margin-bottom:10px;max-width:none">'
            f'{esc(text)}</div>')


def cover_page(blocks: list[tuple]) -> str:
    paras = [p for k, p in blocks if k == "p"]
    label, rest = paras[0], paras[1:]
    lead = rest[0] if rest else ""
    small = "".join(f'<p style="color:var(--ocean-200);font-size:14px;margin-top:10px">{esc(p)}</p>' for p in rest[1:])
    body = (
        f'<div class="title" style="font-size:64px;max-width:640px">{esc(TITLE)}</div>\n'
        f'<div class="lead" style="font-size:21px;max-width:620px">{esc(lead)}</div>\n'
        f'<div class="panel panel-ink" style="margin-top:28px;max-width:640px"><h3>Read this first</h3>'
        f'<p style="font-size:17px">{esc(label)}</p></div>\n{small}<div class="dots"></div>'
    )
    return page("ink", 1, body, cover=True)


def part_page(number: int, heading: str, blocks: list[tuple]) -> str:
    body = (f'<div class="title" style="font-size:48px;max-width:640px">{esc(heading)}</div>\n'
            f'{flow(number, render(blocks))}<div class="dots"></div>')
    return page("ink", number, body)


def content_page(number: int, part: str, heading: str, blocks: list[tuple],
                 continued: bool) -> str:
    over = f'{part}, continued' if continued else part
    overline = f'<div class="overline">{esc(over)}</div>' if over else ""
    body = f"{overline}{title_html(heading)}\n{flow(number, render(blocks))}"
    return page("white", number, body)


def split_pages(blocks: list[tuple]) -> list[list[tuple]]:
    pages, current = [], []
    for block in blocks:
        if block[0] == "pagebreak":
            pages.append(current)
            current = []
        else:
            current.append(block)
    pages.append(current)
    return [p for p in pages if p]


def build_pages(md_text: str) -> list[str]:
    blocks = parse_blocks(md_text.splitlines())
    cover: list[tuple] = []
    sections: list[tuple[str, list[tuple]]] = []  # (level heading, blocks) in order
    for block in blocks:
        if block[0] == "h1":
            continue
        if block[0] in ("h2", "h3"):
            sections.append((block[0], [block]))
        elif sections:
            sections[-1][1].append(block)
        else:
            cover.append(block)
    pages = [cover_page(cover)]
    part = ""
    for level, body in sections:
        heading, rest = body[0][1], body[1:]
        if level == "h2":
            part = re.match(r"^(Part \d+)", heading).group(1) if heading.startswith("Part") else ""
            pages.append(part_page(len(pages) + 1, heading, rest))
        else:
            for n, chunk in enumerate(split_pages(rest) or [[]]):
                pages.append(content_page(len(pages) + 1, part, heading, chunk, continued=n > 0))
    return pages


def build(repo_root: Path, out_html: Path, md_path: Path = GUIDEBOOK_MD) -> Path:
    """Write the guidebook HTML to out_html and return the path."""
    repo_root, out_html = Path(repo_root), Path(out_html)
    checklist = read_checklist(repo_root)
    style, logos = extract_style(checklist), extract_logos(checklist)
    pages = build_pages(Path(md_path).read_text(encoding="utf-8"))
    document = ('<!doctype html><html lang="en"><head><meta charset="utf-8">'
                f'<title>{esc(TITLE)}</title>\n'
                '<meta name="viewport" content="width=device-width, initial-scale=1">'
                f'{style}{FLOW_STYLE}{logo_style(logos)}</head>\n<body>{"".join(pages)}</body></html>\n')
    out_html.parent.mkdir(parents=True, exist_ok=True)
    out_html.write_text(document, encoding="utf-8", newline="\n")
    return out_html


# ---- chrome --------------------------------------------------------------------------

def to_pdf(html_path: Path, pdf: Path, chrome: Path = CHROME) -> Path:
    """Print html_path to pdf with headless Chrome, without header and footer."""
    html_path, pdf = Path(html_path).resolve(), Path(pdf).resolve()
    if not Path(chrome).is_file():
        raise FileNotFoundError(f"Chrome not found at {chrome}")
    pdf.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as profile:
        subprocess.run(
            [str(chrome), "--headless", "--disable-gpu", f"--user-data-dir={profile}",
             "--no-pdf-header-footer", f"--print-to-pdf={pdf}", html_path.as_uri()],
            check=True, capture_output=True, timeout=300)
    if not pdf.is_file():
        raise RuntimeError("Chrome did not write the PDF")
    return pdf


CHECK_SCRIPT = ("<script>window.addEventListener('load',()=>{const o=[];"
                "document.querySelectorAll('.flow').forEach(f=>{if(f.scrollHeight>f.clientHeight+1)"
                "o.push(Number(f.dataset.page))});document.body.insertAdjacentHTML('beforeend',"
                "'<pre id=\"overflow\">'+JSON.stringify(o)+'</pre>')})</script>")


def overflowing_pages(html_path: Path, chrome: Path = CHROME) -> list[int]:
    """Page numbers whose text is taller than the page body. Needs Chrome."""
    source = Path(html_path).read_text(encoding="utf-8").replace("</body>", CHECK_SCRIPT + "</body>")
    with tempfile.TemporaryDirectory() as folder:
        probe = Path(folder) / "probe.html"
        probe.write_text(source, encoding="utf-8")
        profile = Path(folder) / "profile"
        result = subprocess.run(
            [str(chrome), "--headless", "--disable-gpu", f"--user-data-dir={profile}",
             "--virtual-time-budget=5000", "--dump-dom", probe.as_uri()],
            check=True, capture_output=True, timeout=300)
    found = re.findall(r'<pre id="overflow">(\[[0-9,]*\])</pre>', result.stdout.decode("utf-8"))
    if not found:
        raise RuntimeError("overflow probe did not run")
    return json.loads(found[-1])


def main() -> int:
    parser = argparse.ArgumentParser(description="Build the SaaS valuation metrics guidebook.")
    parser.add_argument("--repo", type=Path, default=DEFAULT_REPO, help="repository root")
    parser.add_argument("--md", type=Path, default=GUIDEBOOK_MD, help="Markdown master")
    parser.add_argument("--html", type=Path, default=OUT_HTML, help="HTML file to write")
    parser.add_argument("--pdf", type=Path, default=OUT_PDF, help="PDF file to write")
    parser.add_argument("--no-pdf", action="store_true", help="write the HTML only")
    parser.add_argument("--no-check", action="store_true", help="skip the page overflow check")
    args = parser.parse_args()
    out = build(args.repo, args.html, args.md)
    print(out)
    if not args.no_check:
        over = overflowing_pages(out)
        if over:
            print(f"Pages with text taller than the page: {over}", file=sys.stderr)
            return 1
    if not args.no_pdf:
        print(to_pdf(out, args.pdf))
    return 0


if __name__ == "__main__":
    sys.exit(main())
