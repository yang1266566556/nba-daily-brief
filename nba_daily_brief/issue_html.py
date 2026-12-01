"""A print-like HTML companion. The Markdown file remains the archive."""

from __future__ import annotations

import html
import re


def render_issue_html(bundle: dict, markdown: str) -> str:
    cover = bundle.get("cover") or {}
    accent = cover.get("accent") or "#E03A3E"
    paper = cover.get("paper") or "#F3EEE4"
    ink = cover.get("ink") or "#141414"
    gold = cover.get("gold") or "#C6A15A"
    body = _markdown_to_html(markdown)
    title = html.escape(cover.get("issue_title") or bundle.get("slate") or "NBA 画报")
    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<style>
  :root {{
    --ink: {ink};
    --paper: {paper};
    --accent: {accent};
    --gold: {gold};
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0;
    background: var(--ink);
    color: var(--ink);
    font-family: "Noto Serif CJK SC", "Source Han Serif SC", "Songti SC", serif;
    line-height: 1.65;
  }}
  .sheet {{
    max-width: 760px;
    margin: 0 auto;
    background: var(--paper);
  }}
  .sheet img {{
    display: block;
    width: 100%;
    height: auto;
  }}
  article {{
    padding: 2.2rem 1.6rem 4rem;
  }}
  h1 {{
    font-size: 2.4rem;
    line-height: 1.15;
    margin: 0.2rem 0 0.8rem;
    letter-spacing: -0.02em;
  }}
  h2 {{
    font-family: "Noto Sans CJK SC", "Source Han Sans SC", sans-serif;
    font-size: 0.95rem;
    letter-spacing: 0.18em;
    text-transform: none;
    margin: 2.4rem 0 0.8rem;
    padding-top: 0.7rem;
    border-top: 3px solid var(--accent);
  }}
  h3 {{
    font-size: 1.15rem;
    margin: 1.6rem 0 0.4rem;
  }}
  p, li {{ font-size: 1.05rem; }}
  em {{ color: #5c564c; font-style: normal; font-size: 0.92rem; }}
  a {{ color: var(--accent); }}
  table {{
    width: 100%;
    border-collapse: collapse;
    font-family: "Noto Sans CJK SC", sans-serif;
    font-size: 0.86rem;
    margin: 1rem 0 1.4rem;
  }}
  th, td {{
    text-align: left;
    padding: 0.45rem 0.35rem;
    border-bottom: 1px solid #ddd4c6;
    vertical-align: top;
  }}
  th {{ color: #6b6458; font-weight: 600; }}
  blockquote {{
    margin: 1rem 0;
    padding: 0.2rem 0 0.2rem 1rem;
    border-left: 3px solid var(--gold);
  }}
  .note {{
    font-family: "Noto Sans CJK SC", sans-serif;
    font-size: 0.8rem;
    color: #6b6458;
  }}
</style>
</head>
<body>
<main class="sheet">
<article>
{body}
<p class="note">版式页只是阅读用。存档仍以同目录的 report.md 为准。封面由 R / ggplot2 绘制，没有球员肖像。</p>
</article>
</main>
</body>
</html>
"""


def _markdown_to_html(markdown: str) -> str:
    lines = markdown.splitlines()
    out: list[str] = []
    paragraph: list[str] = []
    in_list = False
    in_table = False
    table_rows: list[str] = []

    def flush_paragraph() -> None:
        nonlocal paragraph
        if paragraph:
            text = " ".join(paragraph).strip()
            if text.startswith("<"):
                out.append(text)
            else:
                out.append(f"<p>{_inline(text)}</p>")
            paragraph = []

    def flush_list() -> None:
        nonlocal in_list
        if in_list:
            out.append("</ul>")
            in_list = False

    def flush_table() -> None:
        nonlocal in_table, table_rows
        if not in_table:
            return
        out.append("<table>")
        for index, row in enumerate(table_rows):
            cells = [cell.strip() for cell in row.strip("|").split("|")]
            tag = "th" if index == 0 else "td"
            if index == 1 and set("".join(cells)) <= set("-: "):
                continue
            inner = "".join(f"<{tag}>{_inline(cell)}</{tag}>" for cell in cells)
            out.append(f"<tr>{inner}</tr>")
        out.append("</table>")
        in_table = False
        table_rows = []

    for raw in lines:
        line = raw.rstrip()
        if not line.strip():
            flush_paragraph()
            flush_list()
            flush_table()
            continue
        if line.startswith("<"):
            flush_paragraph()
            flush_list()
            flush_table()
            out.append(line)
            continue
        if line.startswith("|"):
            flush_paragraph()
            flush_list()
            in_table = True
            table_rows.append(line)
            continue
        flush_table()
        if line.startswith("### "):
            flush_paragraph()
            flush_list()
            out.append(f"<h3>{_inline(line[4:])}</h3>")
            continue
        if line.startswith("## "):
            flush_paragraph()
            flush_list()
            out.append(f"<h2>{_inline(line[3:])}</h2>")
            continue
        if line.startswith("# "):
            flush_paragraph()
            flush_list()
            out.append(f"<h1>{_inline(line[2:])}</h1>")
            continue
        if line.startswith("> "):
            flush_paragraph()
            flush_list()
            out.append(f"<blockquote><p>{_inline(line[2:])}</p></blockquote>")
            continue
        if line.startswith("- "):
            flush_paragraph()
            if not in_list:
                out.append("<ul>")
                in_list = True
            out.append(f"<li>{_inline(line[2:])}</li>")
            continue
        paragraph.append(line.strip())
    flush_paragraph()
    flush_list()
    flush_table()
    return "\n".join(out)


def _inline(text: str) -> str:
    escaped = html.escape(text)
    escaped = re.sub(r"!\[([^\]]*)\]\(([^)]+)\)", r'<img alt="\1" src="\2">', escaped)
    escaped = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r'<a href="\2">\1</a>', escaped)
    escaped = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", escaped)
    escaped = re.sub(r"(?<!\*)\*([^*]+)\*(?!\*)", r"<em>\1</em>", escaped)
    return escaped
