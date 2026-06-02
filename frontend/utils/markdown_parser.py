"""
Converts markdown text to python-docx elements using the mistune AST.
Professional styling: blue headings, callout blockquotes, styled tables,
justified paragraphs, code blocks.
"""

import mistune
from docx import Document
from docx.shared import Pt, RGBColor, Inches
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.oxml import OxmlElement


# ── Colour palette ────────────────────────────────────────────────────────────
_NAVY       = "1E3A5F"
_BLUE       = "1E4D8C"
_BLUE_LIGHT = "2E6DB4"
_CALLOUT_BG = "EBF4FF"
_ROW_ALT    = "F5F8FC"


# ── XML helpers ───────────────────────────────────────────────────────────────

def _set_cell_bg(cell, hex_color: str):
    tc = cell._tc
    tcPr = tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_color)
    tcPr.append(shd)


def _shade_paragraph(para, hex_color: str = "F3F4F6"):
    pPr = para._p.get_or_add_pPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_color)
    pPr.append(shd)


def _add_left_border(para, color: str = "2E6DB4", sz: str = "24"):
    pPr = para._p.get_or_add_pPr()
    pBdr = OxmlElement("w:pBdr")
    left = OxmlElement("w:left")
    left.set(qn("w:val"), "single")
    left.set(qn("w:sz"), sz)
    left.set(qn("w:space"), "8")
    left.set(qn("w:color"), color)
    pBdr.append(left)
    pPr.append(pBdr)


def _add_bottom_border(para, color: str = "CCDDEE", sz: str = "4"):
    pPr = para._p.get_or_add_pPr()
    pBdr = OxmlElement("w:pBdr")
    bd = OxmlElement("w:bottom")
    bd.set(qn("w:val"), "single")
    bd.set(qn("w:sz"), sz)
    bd.set(qn("w:space"), "1")
    bd.set(qn("w:color"), color)
    pBdr.append(bd)
    pPr.append(pBdr)


# ── Text extraction ───────────────────────────────────────────────────────────

def _extract_raw(children: list) -> str:
    text = ""
    for child in children:
        if child.get("type") in ("text", "softline", "softbreak", "linebreak", "hardbreak"):
            text += child.get("raw", "")
        elif child.get("children"):
            text += _extract_raw(child["children"])
    return text


# ── Inline renderer ───────────────────────────────────────────────────────────

def _render_inline(para, children: list):
    for child in children:
        t = child.get("type")
        raw = child.get("raw", "")
        kids = child.get("children", [])

        if t in ("text", "softline", "softbreak"):
            para.add_run(raw)
        elif t in ("linebreak", "hardbreak"):
            para.add_run("\n")
        elif t == "strong":
            run = para.add_run(_extract_raw(kids))
            run.bold = True
        elif t == "emphasis":
            run = para.add_run(_extract_raw(kids))
            run.italic = True
        elif t == "codespan":
            run = para.add_run(raw)
            run.font.name = "Courier New"
            run.font.size = Pt(9.5)
            run.font.color.rgb = RGBColor(0xC7, 0x25, 0x4E)
        elif t == "link":
            run = para.add_run(_extract_raw(kids) or raw)
            run.font.color.rgb = RGBColor(0x1A, 0x73, 0xE8)
        elif kids:
            _render_inline(para, kids)
        else:
            if raw:
                para.add_run(raw)


# ── Table renderer ────────────────────────────────────────────────────────────

def _render_table(doc: Document, token: dict):
    children = token.get("children") or []
    header_cells: list[str] = []
    body_rows: list[list[str]] = []

    for child in children:
        ctype = child.get("type")
        if ctype == "table_head":
            hc = child.get("children", [])
            # Handle flat (table_head > table_cell) and
            # nested (table_head > table_row > table_cell)
            if hc and hc[0].get("type") == "table_row":
                for row in hc:
                    header_cells = [
                        _extract_raw(c.get("children", []))
                        for c in row.get("children", [])
                        if c.get("type") == "table_cell"
                    ]
            else:
                header_cells = [
                    _extract_raw(c.get("children", []))
                    for c in hc
                    if c.get("type") == "table_cell"
                ]
        elif ctype == "table_body":
            for row_tok in child.get("children", []):
                if row_tok.get("type") == "table_row":
                    body_rows.append([
                        _extract_raw(c.get("children", []))
                        for c in row_tok.get("children", [])
                        if c.get("type") == "table_cell"
                    ])

    num_cols = max(
        len(header_cells),
        max((len(r) for r in body_rows), default=0),
    )
    if num_cols == 0:
        return

    total_rows = (1 if header_cells else 0) + len(body_rows)
    if total_rows == 0:
        return

    table = doc.add_table(rows=total_rows, cols=num_cols)
    table.style = "Table Grid"
    tbl = table._tbl
    tblPr = tbl.tblPr
    tblW = OxmlElement("w:tblW")
    tblW.set(qn("w:w"), "5000")
    tblW.set(qn("w:type"), "pct")
    tblPr.append(tblW)

    row_offset = 0
    if header_cells:
        hrow = table.rows[0]
        for ci in range(num_cols):
            cell = hrow.cells[ci]
            text = header_cells[ci] if ci < len(header_cells) else ""
            _set_cell_bg(cell, _NAVY)
            p = cell.paragraphs[0]
            p.paragraph_format.space_before = Pt(3)
            p.paragraph_format.space_after  = Pt(3)
            run = p.add_run(text)
            run.bold = True
            run.font.size = Pt(10)
            run.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
            run.font.name = "Calibri"
        row_offset = 1

    for ri, row_data in enumerate(body_rows):
        brow = table.rows[row_offset + ri]
        bg = _ROW_ALT if ri % 2 == 0 else "FFFFFF"
        for ci in range(num_cols):
            cell = brow.cells[ci]
            text = row_data[ci] if ci < len(row_data) else ""
            _set_cell_bg(cell, bg)
            p = cell.paragraphs[0]
            p.paragraph_format.space_before = Pt(2)
            p.paragraph_format.space_after  = Pt(2)
            run = p.add_run(text)
            run.font.size = Pt(10)
            run.font.name = "Calibri"

    doc.add_paragraph().paragraph_format.space_after = Pt(4)


# ── Block renderer ────────────────────────────────────────────────────────────

def _render_token(doc: Document, token: dict, list_level: int = 0):
    t = token.get("type")
    children = token.get("children") or []
    attrs = token.get("attrs", {})
    raw = token.get("raw", "")

    if t == "heading":
        level = int(attrs.get("level", 1))
        text = _extract_raw(children)

        para = doc.add_paragraph()
        para.paragraph_format.space_before = Pt(14 if level <= 2 else 10)
        para.paragraph_format.space_after  = Pt(6)

        cfg = {
            1: (RGBColor(0x1E, 0x3A, 0x5F), Pt(22), True),
            2: (RGBColor(0x1E, 0x4D, 0x8C), Pt(16), True),
            3: (RGBColor(0x2E, 0x6D, 0xB4), Pt(13), True),
            4: (RGBColor(0x44, 0x66, 0x88), Pt(12), False),
        }
        color, size, bold = cfg.get(level, (RGBColor(0x44, 0x66, 0x88), Pt(11), False))

        run = para.add_run(text)
        run.font.color.rgb = color
        run.font.size = size
        run.bold = bold
        run.font.name = "Calibri"

        if level <= 2:
            _add_bottom_border(
                para,
                color="1E3A5F" if level == 1 else "CCDDEE",
                sz="6" if level == 1 else "2",
            )

    elif t == "paragraph":
        para = doc.add_paragraph()
        para.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        para.paragraph_format.space_after = Pt(6)
        _render_inline(para, children)

    elif t == "block_code":
        code_text = raw or _extract_raw(children)
        para = doc.add_paragraph(style="No Spacing")
        para.paragraph_format.left_indent  = Inches(0.3)
        para.paragraph_format.space_before = Pt(6)
        para.paragraph_format.space_after  = Pt(6)
        _shade_paragraph(para, "F1F3F4")
        run = para.add_run(code_text)
        run.font.name = "Courier New"
        run.font.size = Pt(9)

    elif t == "block_quote":
        for child in children:
            p = doc.add_paragraph(style="No Spacing")
            p.paragraph_format.left_indent  = Inches(0.4)
            p.paragraph_format.right_indent = Inches(0.2)
            p.paragraph_format.space_before = Pt(4)
            p.paragraph_format.space_after  = Pt(4)
            _shade_paragraph(p, _CALLOUT_BG)
            _add_left_border(p, color=_BLUE_LIGHT, sz="24")

            if child.get("type") == "paragraph":
                _render_inline(p, child.get("children", []))
                for run in p.runs:
                    run.font.color.rgb = RGBColor(0x1E, 0x4D, 0x8C)
                    run.font.size = Pt(10.5)
                    run.font.name = "Calibri"
            elif child.get("children"):
                run = p.add_run(_extract_raw(child["children"]))
                run.font.color.rgb = RGBColor(0x1E, 0x4D, 0x8C)
                run.font.size = Pt(10.5)
                run.font.name = "Calibri"

    elif t == "table":
        _render_table(doc, token)

    elif t == "list":
        ordered = bool(attrs.get("ordered", False))
        style = "List Number" if ordered else "List Bullet"
        for item in children:
            item_children = item.get("children", [])
            para = doc.add_paragraph(style=style)
            para.paragraph_format.left_indent = Inches(0.25 * (list_level + 1))
            para.paragraph_format.space_after = Pt(2)
            for ic in item_children:
                if ic.get("type") == "paragraph":
                    _render_inline(para, ic.get("children", []))
                elif ic.get("type") == "list":
                    _render_token(doc, ic, list_level + 1)
                elif ic.get("children"):
                    _render_inline(para, ic.get("children", []))
                else:
                    para.add_run(ic.get("raw", ""))

    elif t == "thematic_break":
        para = doc.add_paragraph()
        _add_bottom_border(para, color="DDDDDD", sz="4")

    elif t == "blank_line":
        pass

    else:
        if raw.strip():
            doc.add_paragraph(raw)


# ── Public API ────────────────────────────────────────────────────────────────

def markdown_to_docx(doc: Document, markdown_text: str):
    """Parse markdown_text and append formatted elements to doc."""
    md = mistune.create_markdown(renderer='ast', plugins=['table'])
    tokens = md(markdown_text)
    for token in tokens:
        _render_token(doc, token)
