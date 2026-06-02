"""
DocxBuilder — professional DOCX generation matching the reference PDF format.
Cover page (navy blue), TOC, blue headings, styled tables, callout boxes,
running headers/footers, A4 layout.
"""

import asyncio
import re
from pathlib import Path
from docx import Document
from docx.shared import Pt, Inches, RGBColor, Cm
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.oxml import OxmlElement
from utils.markdown_parser import markdown_to_docx


# ── Colour palette ────────────────────────────────────────────────────────────
_NAVY = "1E3A5F"
_BLUE = "1E4D8C"


# ── Low-level XML helpers ─────────────────────────────────────────────────────

def _set_cell_bg(cell, hex_color: str):
    tc = cell._tc
    tcPr = tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_color)
    tcPr.append(shd)


def _set_para_bg(para, hex_color: str):
    pPr = para._p.get_or_add_pPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_color)
    pPr.append(shd)


def _para_border(para, side: str, color: str, sz: str = "4"):
    pPr = para._p.get_or_add_pPr()
    pBdr = OxmlElement("w:pBdr")
    bd = OxmlElement(f"w:{side}")
    bd.set(qn("w:val"), "single")
    bd.set(qn("w:sz"), sz)
    bd.set(qn("w:space"), "1")
    bd.set(qn("w:color"), color)
    pBdr.append(bd)
    pPr.append(pBdr)


def _set_table_pct_width(table, pct: int = 100):
    tbl = table._tbl
    tblPr = tbl.tblPr
    tblW = OxmlElement("w:tblW")
    tblW.set(qn("w:w"), str(pct * 50))
    tblW.set(qn("w:type"), "pct")
    tblPr.append(tblW)


def _remove_table_borders(table):
    tbl = table._tbl
    tblPr = tbl.tblPr
    tblBorders = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        el = OxmlElement(f"w:{edge}")
        el.set(qn("w:val"), "none")
        tblBorders.append(el)
    tblPr.append(tblBorders)


def _set_row_height(row, twips: int, exact: bool = False):
    tr = row._tr
    trPr = tr.get_or_add_trPr()
    trHeight = OxmlElement("w:trHeight")
    trHeight.set(qn("w:val"), str(twips))
    if exact:
        trHeight.set(qn("w:hRule"), "exact")
    trPr.append(trHeight)


def _cell_valign(cell, val: str = "center"):
    tc = cell._tc
    tcPr = tc.get_or_add_tcPr()
    vAlign = OxmlElement("w:vAlign")
    vAlign.set(qn("w:val"), val)
    tcPr.append(vAlign)


def _add_page_number_field(para):
    """Append an auto PAGE field to a footer paragraph."""
    for fld_type, text in (("begin", None), (None, " PAGE "), ("end", None)):
        run = para.add_run()
        run.font.size = Pt(9)
        run.font.color.rgb = RGBColor(0x88, 0x88, 0x88)
        run.font.name = "Calibri"
        if fld_type:
            el = OxmlElement("w:fldChar")
            el.set(qn("w:fldCharType"), fld_type)
        else:
            el = OxmlElement("w:instrText")
            el.set(qn("xml:space"), "preserve")
            el.text = text
        run._r.append(el)


# ── Page setup ────────────────────────────────────────────────────────────────

def _setup_page(doc: Document):
    style = doc.styles["Normal"]
    style.font.name = "Calibri"
    style.font.size = Pt(11)
    for section in doc.sections:
        section.page_width    = Cm(21)
        section.page_height   = Cm(29.7)
        section.top_margin    = Inches(1)
        section.bottom_margin = Inches(1)
        section.left_margin   = Inches(1.25)
        section.right_margin  = Inches(1.25)


# ── Cover page ────────────────────────────────────────────────────────────────

def _add_cover_page(doc: Document, title: str):
    """Navy-blue cover page matching professional report format (Image 2 reference)."""
    from datetime import datetime

    # A4 content height: 29.7cm − 2×2.54cm ≈ 24.6cm → ~13950 twips
    table = doc.add_table(rows=1, cols=1)
    table.autofit = False
    _set_table_pct_width(table, 100)
    _remove_table_borders(table)
    _set_row_height(table.rows[0], 13950, exact=True)

    cell = table.cell(0, 0)
    _set_cell_bg(cell, _NAVY)
    _cell_valign(cell, "top")  # top-align so we control exact positioning

    # 1-inch cell padding on all sides
    tc = cell._tc
    tcPr = tc.get_or_add_tcPr()
    tcMar = OxmlElement("w:tcMar")
    for side in ("top", "left", "bottom", "right"):
        m = OxmlElement(f"w:{side}")
        m.set(qn("w:w"), "1440")
        m.set(qn("w:type"), "dxa")
        tcMar.append(m)
    tcPr.append(tcMar)

    def _cp(text, size, bold=False, italic=False,
             rgb=(0xFF, 0xFF, 0xFF), align=WD_ALIGN_PARAGRAPH.CENTER,
             sb=0, sa=0):
        p = cell.add_paragraph()
        p.alignment = align
        p.paragraph_format.space_before = Pt(sb)
        p.paragraph_format.space_after  = Pt(sa)
        _set_para_bg(p, _NAVY)
        r = p.add_run(text)
        r.bold, r.italic = bold, italic
        r.font.size = Pt(size)
        r.font.color.rgb = RGBColor(*rgb)
        r.font.name = "Calibri"
        return p

    # Fix auto-created first paragraph
    first = cell.paragraphs[0]
    _set_para_bg(first, _NAVY)
    first.paragraph_format.space_before = Pt(0)
    first.paragraph_format.space_after  = Pt(0)

    # ── Upper spacer: push title ~30% down the page ──────────────────────
    for _ in range(3):
        _cp("", 36, sa=12)

    # ── Title ─────────────────────────────────────────────────────────────
    _cp(title.upper(), 34, bold=True, sb=0, sa=14)

    # ── Subtitle / description ─────────────────────────────────────────────
    _cp("A Comprehensive Professional Report", 14, italic=True,
        rgb=(0xAA, 0xBB, 0xCC), sa=0)

    # ── White divider line ─────────────────────────────────────────────────
    div = cell.add_paragraph(" ")
    div.alignment = WD_ALIGN_PARAGRAPH.CENTER
    _set_para_bg(div, _NAVY)
    div.paragraph_format.space_before = Pt(20)
    div.paragraph_format.space_after  = Pt(20)
    _para_border(div, "bottom", "FFFFFF", sz="6")
    div.runs[0].font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)

    # ── Metadata block (mirrors "Covering … · Edition …" in reference PDF) ─
    _cp("Comprehensive Analysis  ·  Professional Document",
        12, rgb=(0x8A, 0xA5, 0xC0), sa=8)
    _cp(f"AI Generated  ·  {datetime.now().strftime('%B %Y')}",
        11, rgb=(0x8A, 0xA5, 0xC0), sa=0)

    # ── Middle spacer: push prepared-by block to near the bottom ──────────
    for _ in range(6):
        _cp("", 28, sa=10)

    # ── Prepared by / classification (mirrors reference PDF bottom block) ──
    _cp("Prepared by: AI Document Generator",
        10, rgb=(0x8A, 0xA5, 0xC0), sa=6)
    _cp("AI Generated Document  ·  For Internal Use",
        9, italic=True, rgb=(0x70, 0x88, 0x99), sa=0)

    doc.add_page_break()


# ── TOC page ──────────────────────────────────────────────────────────────────

def _extract_headings(text: str) -> list[tuple[int, str]]:
    result = []
    for line in text.splitlines():
        m = re.match(r'^(#{1,3}) +(.+)', line)
        if m:
            result.append((len(m.group(1)), m.group(2).strip()))
    return result


def _estimate_page_numbers(content: str, headings: list[tuple[int, str]]) -> list[int]:
    """Estimate starting page per heading via cumulative word offsets. Cover=1, TOC=2, body=3+."""
    WORDS_PER_PAGE = 400
    lines = content.splitlines()

    # Walk every line; record (level, normalised_title, word_offset_so_far) for H2/H3
    word_offset = 0
    heading_positions: list[tuple[int, str, int]] = []
    for line in lines:
        m = re.match(r'^(#{2,3}) +(.+)', line)
        if m:
            lvl = len(m.group(1))
            ttl = re.sub(r'\s+', ' ', m.group(2).strip())
            heading_positions.append((lvl, ttl, word_offset))
        word_offset += len(line.split())

    if not heading_positions:
        return [3] * len(headings)

    body_start_offset = heading_positions[0][2]

    result: list[int] = []
    for level, title in headings:
        key = re.sub(r'\s+', ' ', title.strip())
        found_offset: int | None = None
        for lvl, ttl, offset in heading_positions:
            if lvl == level and ttl == key:
                found_offset = offset
                break
        if found_offset is not None:
            relative = max(0, found_offset - body_start_offset)
            result.append(3 + round(relative / WORDS_PER_PAGE))
        else:
            result.append(result[-1] if result else 3)

    return result


def _add_dot_leader_tab(para, right_pos_twips: int = 8000):
    """Add a right-aligned dot-leader tab stop at the given twips position."""
    pPr = para._p.get_or_add_pPr()
    tabs = OxmlElement("w:tabs")
    tab = OxmlElement("w:tab")
    tab.set(qn("w:val"), "right")
    tab.set(qn("w:leader"), "dot")
    tab.set(qn("w:pos"), str(right_pos_twips))
    tabs.append(tab)
    pPr.append(tabs)


def _add_toc_page(doc: Document, headings: list[tuple[int, str]], page_nums: list[int] | None = None):
    if page_nums is None:
        page_nums = [3] * len(headings)

    # "TABLE OF CONTENTS" centred heading with bottom border
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after  = Pt(18)
    r = p.add_run("TABLE OF CONTENTS")
    r.bold = True
    r.font.size = Pt(18)
    r.font.color.rgb = RGBColor.from_string(_BLUE)
    r.font.name = "Calibri"
    _para_border(p, "bottom", _BLUE, sz="6")

    for (_, title), pg in zip(headings, page_nums):
        entry = doc.add_paragraph()
        # Every entry — H2 or H3 — starts at the same left edge and uses identical styling
        entry.paragraph_format.left_indent  = Inches(0)
        entry.paragraph_format.space_before = Pt(4)
        entry.paragraph_format.space_after  = Pt(4)
        _add_dot_leader_tab(entry, right_pos_twips=8000)

        # Heading text already carries its section number (e.g. "1. Introduction"),
        # so the TOC mirrors the body exactly — no separate counter prefix.
        label = title

        r_title = entry.add_run(label + "\t")
        r_title.bold           = False
        r_title.font.size      = Pt(11)
        r_title.font.color.rgb = RGBColor.from_string(_BLUE)
        r_title.font.name      = "Calibri"

        r_pg = entry.add_run(str(pg))
        r_pg.bold           = False
        r_pg.font.size      = Pt(11)
        r_pg.font.color.rgb = RGBColor.from_string(_BLUE)
        r_pg.font.name      = "Calibri"

    doc.add_page_break()


# ── Running header / footer ───────────────────────────────────────────────────

def _add_header_footer(doc: Document, title: str):
    section = doc.sections[-1]
    # Cover (page 1) gets blank header/footer; all others get the styled ones
    section.different_first_page_header_footer = True

    short60 = (title[:57] + "…") if len(title) > 60 else title
    short40 = (title[:37] + "…") if len(title) > 40 else title

    # ── Header ──
    hp = section.header.paragraphs[0]
    hp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    hp.paragraph_format.space_after = Pt(0)
    _para_border(hp, "bottom", "DDDDDD", sz="4")
    r = hp.add_run(short60)
    r.italic = True
    r.font.size = Pt(9)
    r.font.color.rgb = RGBColor(0x88, 0x88, 0x88)
    r.font.name = "Calibri"

    # ── Footer ──
    fp = section.footer.paragraphs[0]
    fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    fp.paragraph_format.space_before = Pt(0)
    _para_border(fp, "top", "DDDDDD", sz="4")
    r1 = fp.add_run(f"{short40}  |  Page ")
    r1.font.size = Pt(9)
    r1.font.color.rgb = RGBColor(0x88, 0x88, 0x88)
    r1.font.name = "Calibri"
    _add_page_number_field(fp)


# ── Content helpers ───────────────────────────────────────────────────────────

def _extract_title(content: str) -> str:
    for line in content.splitlines():
        m = re.match(r'^# +(.+)', line)
        if m:
            return m.group(1).strip()
    return "Document"


def _strip_toc_section(content: str) -> str:
    """Remove the markdown TOC block inserted by formatter_agent."""
    lines = content.splitlines()
    result, in_toc = [], False
    for line in lines:
        if re.match(r'^## +Table of Contents', line, re.IGNORECASE):
            in_toc = True
            continue
        if in_toc:
            # End of TOC: non-blank line that isn't a list item
            if line.strip() and not line.startswith((' ', '\t', '-', '*', '+')):
                in_toc = False
                result.append(line)
        else:
            result.append(line)
    return "\n".join(result)


# ── Main entry point ──────────────────────────────────────────────────────────

def build_docx(content: str, output_path: Path) -> Path:
    """Convert markdown content to a professionally-styled .docx file."""
    doc = Document()
    _setup_page(doc)

    title = _extract_title(content)
    doc.core_properties.title = title

    # 1. Cover
    _add_cover_page(doc, title)

    # 2. TOC (main sections only — H2; H1 is the cover title, H3+ subtopics live in the body)
    clean = _strip_toc_section(content)
    toc_headings = [(lvl, t) for lvl, t in _extract_headings(clean) if lvl == 2]
    page_nums = _estimate_page_numbers(clean, toc_headings)
    _add_toc_page(doc, toc_headings, page_nums)

    # 3. Headers / footers (different_first_page keeps cover clean)
    _add_header_footer(doc, title)

    # 4. Body — drop the H1 title line (it's already on the cover)
    body = re.sub(r'^# +[^\n]+\n*', '', clean, count=1)
    markdown_to_docx(doc, body)

    doc.save(str(output_path))
    return output_path


async def docx_consumer(docx_queue: asyncio.Queue, output_path: Path) -> Path:
    """Reads token events from docx_queue, accumulates content, builds docx."""
    content_parts: list[str] = []
    while True:
        event = await docx_queue.get()
        if event is None:
            break
        if event.get("type") == "token":
            content_parts.append(event.get("content", ""))

    full_content = "".join(content_parts)
    if full_content.strip():
        loop = asyncio.get_event_loop()
        await loop.run_in_executor(None, build_docx, full_content, output_path)

    return output_path
