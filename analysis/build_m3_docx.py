"""EE4266 - Nhom G03 - Xuat bao cao Word M3 (docs/BaoCao_M3_EE4266_G03.docx).

Doc truc tiep analysis/m3_grouped_summary.csv va nhung day du 6 do thi PNG
tu analysis/plots/, trinh bay chuan dai hoc (A4, Times New Roman, bang navy).

Cach chay:
    python analysis/build_m3_docx.py
"""

import csv
import os
from typing import List, Optional

from docx import Document
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Cm, Pt, RGBColor


NAVY_HEX = "1B365D"
NAVY_RGB = RGBColor(0x1B, 0x36, 0x5D)
DARK_RGB = RGBColor(0x1F, 0x29, 0x37)
MUTED_RGB = RGBColor(0x4B, 0x55, 0x63)
WHITE_RGB = RGBColor(0xFF, 0xFF, 0xFF)
ALT_ROW_HEX = "F4F7FA"
CALLOUT_HEX = "EDF3FA"
CODE_BG_HEX = "F2F4F7"
BORDER_HEX = "CCCCCC"


def set_run_font(
    run,
    name: str = "Times New Roman",
    size_pt: float = 12,
    bold: bool = False,
    italic: bool = False,
    color: Optional[RGBColor] = None,
) -> None:
    run.font.name = name
    rpr = run._r.get_or_add_rPr()
    rfonts = rpr.get_or_add_rFonts()
    rfonts.set(qn("w:ascii"), name)
    rfonts.set(qn("w:hAnsi"), name)
    rfonts.set(qn("w:cs"), name)
    rfonts.set(qn("w:eastAsia"), name)
    run.font.size = Pt(size_pt)
    run.bold = bold
    run.italic = italic
    if color is not None:
        run.font.color.rgb = color


def set_cell_shading(cell, fill_hex: str) -> None:
    tcpr = cell._tc.get_or_add_tcPr()
    shd = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{fill_hex}"/>')
    tcpr.append(shd)


def set_cell_margins(cell, top: int = 60, bottom: int = 60, left: int = 80, right: int = 80) -> None:
    tcpr = cell._tc.get_or_add_tcPr()
    tc_mar = OxmlElement("w:tcMar")
    for m, val in (("top", top), ("bottom", bottom), ("left", left), ("right", right)):
        node = OxmlElement(f"w:{m}")
        node.set(qn("w:w"), str(val))
        node.set(qn("w:type"), "dxa")
        tc_mar.append(node)
    tcpr.append(tc_mar)


def set_table_borders(table, color_hex: str = BORDER_HEX, sz: str = "4") -> None:
    tblpr = table._tbl.tblPr
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        f'<w:top w:val="single" w:sz="{sz}" w:space="0" w:color="{color_hex}"/>'
        f'<w:bottom w:val="single" w:sz="{sz}" w:space="0" w:color="{color_hex}"/>'
        f'<w:left w:val="single" w:sz="{sz}" w:space="0" w:color="{color_hex}"/>'
        f'<w:right w:val="single" w:sz="{sz}" w:space="0" w:color="{color_hex}"/>'
        f'<w:insideH w:val="single" w:sz="{sz}" w:space="0" w:color="{color_hex}"/>'
        f'<w:insideV w:val="single" w:sz="{sz}" w:space="0" w:color="{color_hex}"/>'
        f'</w:tblBorders>'
    )
    tblpr.append(borders)


def add_p(
    doc: Document,
    text: str = "",
    size_pt: float = 12,
    bold: bool = False,
    italic: bool = False,
    color: RGBColor = DARK_RGB,
    align=WD_ALIGN_PARAGRAPH.JUSTIFY,
    space_before: float = 0,
    space_after: float = 4,
    line_spacing: float = 1.15,
):
    p = doc.add_paragraph()
    p.alignment = align
    pf = p.paragraph_format
    pf.space_before = Pt(space_before)
    pf.space_after = Pt(space_after)
    pf.line_spacing = line_spacing
    if text:
        r = p.add_run(text)
        set_run_font(r, size_pt=size_pt, bold=bold, italic=italic, color=color)
    return p


def add_rich_p(
    doc: Document,
    segments: List[tuple],
    size_pt: float = 11.5,
    align=WD_ALIGN_PARAGRAPH.JUSTIFY,
    space_before: float = 0,
    space_after: float = 4,
    line_spacing: float = 1.15,
    left_indent_cm: float = 0.0,
    bullet: bool = False,
):
    """segments: list of (text, style_flags) where style_flags in {'', 'b', 'i', 'bi', 'code', 'bnavy'}."""
    p = doc.add_paragraph()
    p.alignment = align
    pf = p.paragraph_format
    pf.space_before = Pt(space_before)
    pf.space_after = Pt(space_after)
    pf.line_spacing = line_spacing
    if left_indent_cm:
        pf.left_indent = Cm(left_indent_cm)
    if bullet:
        pf.left_indent = Cm(0.75)
        pf.first_line_indent = Cm(-0.35)
        rb = p.add_run("•  ")
        set_run_font(rb, size_pt=size_pt, bold=True, color=NAVY_RGB)
    for txt, flag in segments:
        r = p.add_run(txt)
        if flag == "b":
            set_run_font(r, size_pt=size_pt, bold=True, color=DARK_RGB)
        elif flag == "i":
            set_run_font(r, size_pt=size_pt, italic=True, color=DARK_RGB)
        elif flag == "bi":
            set_run_font(r, size_pt=size_pt, bold=True, italic=True, color=DARK_RGB)
        elif flag == "bnavy":
            set_run_font(r, size_pt=size_pt, bold=True, color=NAVY_RGB)
        elif flag == "code":
            set_run_font(r, name="Consolas", size_pt=size_pt - 1.5, bold=False, color=RGBColor(0x0F, 0x3D, 0x6E))
        else:
            set_run_font(r, size_pt=size_pt, color=DARK_RGB)
    return p


def add_h1(doc: Document, text: str, space_before: float = 12):
    p = add_p(doc, text, size_pt=14, bold=True, color=NAVY_RGB, align=WD_ALIGN_PARAGRAPH.LEFT, space_before=space_before, space_after=6, line_spacing=1.1)
    ppr = p._p.get_or_add_pPr()
    ppr.append(parse_xml(f'<w:keepNext {nsdecls("w")}/>'))
    ppr.append(
        parse_xml(
            f'<w:pBdr {nsdecls("w")}>'
            f'<w:bottom w:val="single" w:sz="10" w:space="3" w:color="{NAVY_HEX}"/>'
            f'</w:pBdr>'
        )
    )
    return p


def add_h2(doc: Document, text: str, space_before: float = 10):
    p = add_p(doc, text, size_pt=12.5, bold=True, color=NAVY_RGB, align=WD_ALIGN_PARAGRAPH.LEFT, space_before=space_before, space_after=4, line_spacing=1.12)
    p._p.get_or_add_pPr().append(parse_xml(f'<w:keepNext {nsdecls("w")}/>'))
    return p


def add_callout(doc: Document, title: str, body_segments: List[tuple], bg_hex: str = CALLOUT_HEX, left_color: str = NAVY_HEX) -> None:
    tbl = doc.add_table(rows=1, cols=1)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False
    cell = tbl.cell(0, 0)
    cell.width = Cm(16.5)
    set_cell_shading(cell, bg_hex)
    set_cell_margins(cell, top=110, bottom=110, left=160, right=140)
    tcpr = cell._tc.get_or_add_tcPr()
    tcpr.append(
        parse_xml(
            f'<w:tcBorders {nsdecls("w")}>'
            f'<w:top w:val="single" w:sz="4" w:space="0" w:color="D0DCEB"/>'
            f'<w:bottom w:val="single" w:sz="4" w:space="0" w:color="D0DCEB"/>'
            f'<w:left w:val="single" w:sz="24" w:space="0" w:color="{left_color}"/>'
            f'<w:right w:val="single" w:sz="4" w:space="0" w:color="D0DCEB"/>'
            f'</w:tcBorders>'
        )
    )
    p = cell.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.line_spacing = 1.15
    rt = p.add_run(title + " ")
    set_run_font(rt, size_pt=10.5, bold=True, color=NAVY_RGB)
    for txt, flag in body_segments:
        r = p.add_run(txt)
        if flag == "b":
            set_run_font(r, size_pt=10.5, bold=True, color=DARK_RGB)
        elif flag == "code":
            set_run_font(r, name="Consolas", size_pt=9.2, color=RGBColor(0x0F, 0x3D, 0x6E))
        else:
            set_run_font(r, size_pt=10.5, color=DARK_RGB)
    sp = doc.add_paragraph()
    sp.paragraph_format.space_before = Pt(0)
    sp.paragraph_format.space_after = Pt(4)


def add_code_block(doc: Document, lines: List[str]) -> None:
    tbl = doc.add_table(rows=1, cols=1)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False
    cell = tbl.cell(0, 0)
    cell.width = Cm(16.5)
    set_cell_shading(cell, CODE_BG_HEX)
    set_cell_margins(cell, top=90, bottom=90, left=140, right=140)
    tcpr = cell._tc.get_or_add_tcPr()
    tcpr.append(
        parse_xml(
            f'<w:tcBorders {nsdecls("w")}>'
            f'<w:top w:val="single" w:sz="4" w:space="0" w:color="CBD5E1"/>'
            f'<w:bottom w:val="single" w:sz="4" w:space="0" w:color="CBD5E1"/>'
            f'<w:left w:val="single" w:sz="12" w:space="0" w:color="{NAVY_HEX}"/>'
            f'<w:right w:val="single" w:sz="4" w:space="0" w:color="CBD5E1"/>'
            f'</w:tcBorders>'
        )
    )
    p = cell.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.line_spacing = 1.15
    for idx, ln in enumerate(lines):
        if idx > 0:
            p.add_run("\n")
        r = p.add_run(ln)
        set_run_font(r, name="Consolas", size_pt=9.3, color=RGBColor(0x0F, 0x17, 0x2A))
    sp = doc.add_paragraph()
    sp.paragraph_format.space_before = Pt(0)
    sp.paragraph_format.space_after = Pt(4)


def add_styled_table(
    doc: Document,
    headers: List[str],
    rows: List[List[str]],
    col_widths_cm: Optional[List[float]] = None,
    font_size_pt: float = 9.0,
    col_aligns: Optional[List] = None,
):
    tbl = doc.add_table(rows=1 + len(rows), cols=len(headers))
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False
    set_table_borders(tbl)

    # Set tblLayout fixed & explicit widths
    if col_widths_cm:
        tblpr = tbl._tbl.tblPr
        tblpr.append(parse_xml(f'<w:tblLayout {nsdecls("w")} w:type="fixed"/>'))
        total_twips = int(sum(col_widths_cm) * 567)
        tblpr.append(parse_xml(f'<w:tblW {nsdecls("w")} w:w="{total_twips}" w:type="dxa"/>'))

    # Header row repeat across pages
    hdr_row = tbl.rows[0]
    hdr_row._tr.get_or_add_trPr().append(parse_xml(f'<w:tblHeader {nsdecls("w")}/>'))
    hdr_row._tr.get_or_add_trPr().append(parse_xml(f'<w:cantSplit {nsdecls("w")}/>'))
    for j, h in enumerate(headers):
        cell = hdr_row.cells[j]
        if col_widths_cm:
            cell.width = Cm(col_widths_cm[j])
        set_cell_shading(cell, NAVY_HEX)
        set_cell_margins(cell, top=65, bottom=65, left=55, right=55)
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.line_spacing = 1.05
        r = p.add_run(h)
        set_run_font(r, size_pt=font_size_pt, bold=True, color=WHITE_RGB)

    for i, rdata in enumerate(rows):
        row = tbl.rows[1 + i]
        row._tr.get_or_add_trPr().append(parse_xml(f'<w:cantSplit {nsdecls("w")}/>'))
        bg = ALT_ROW_HEX if (i % 2 == 1) else "FFFFFF"
        for j, val in enumerate(rdata):
            cell = row.cells[j]
            if col_widths_cm:
                cell.width = Cm(col_widths_cm[j])
            set_cell_shading(cell, bg)
            set_cell_margins(cell, top=48, bottom=48, left=55, right=55)
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            p = cell.paragraphs[0]
            if col_aligns and j < len(col_aligns):
                p.alignment = col_aligns[j]
            else:
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER if j > 0 else WD_ALIGN_PARAGRAPH.LEFT
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = 1.05
            r = p.add_run(str(val))
            set_run_font(r, size_pt=font_size_pt, bold=(j == 0 and i == 0 and False), color=DARK_RGB)

    sp = doc.add_paragraph()
    sp.paragraph_format.space_before = Pt(0)
    sp.paragraph_format.space_after = Pt(4)
    return tbl


def add_figure(doc: Document, img_path: str, caption: str, width_cm: float = 15.8) -> None:
    if not os.path.isfile(img_path):
        raise FileNotFoundError(f"Khong tim thay hinh anh: {img_path}")
    p_img = doc.add_paragraph()
    p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_img.paragraph_format.space_before = Pt(6)
    p_img.paragraph_format.space_after = Pt(2)
    p_img._p.get_or_add_pPr().append(parse_xml(f'<w:keepNext {nsdecls("w")}/>'))
    p_img.add_run().add_picture(img_path, width=Cm(width_cm))

    p_cap = add_p(
        doc,
        caption,
        size_pt=9.8,
        italic=True,
        color=MUTED_RGB,
        align=WD_ALIGN_PARAGRAPH.CENTER,
        space_before=0,
        space_after=8,
        line_spacing=1.1,
    )
    return p_cap


def add_page_number_footer(section) -> None:
    section.different_first_page_header_footer = True
    # Running header (pages 2+)
    hdr = section.header
    hp = hdr.paragraphs[0]
    hp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    hr = hp.add_run("EE4266 – Nhóm G03  |  Báo cáo Mốc M3: Kết quả thực nghiệm & Phân tích")
    set_run_font(hr, size_pt=9, italic=True, color=MUTED_RGB)

    # Running footer (pages 2+)
    ftr = section.footer
    fp = ftr.paragraphs[0]
    fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r1 = fp.add_run("Trang ")
    set_run_font(r1, size_pt=9.5, color=MUTED_RGB)
    fld = parse_xml(f'<w:fldSimple {nsdecls("w")} w:instr="PAGE"/>')
    fp._p.append(fld)
    r2 = fp.add_run(" / ")
    set_run_font(r2, size_pt=9.5, color=MUTED_RGB)
    fld2 = parse_xml(f'<w:fldSimple {nsdecls("w")} w:instr="NUMPAGES"/>')
    fp._p.append(fld2)


def add_cover_page(doc: Document) -> None:
    for _ in range(2):
        add_p(doc, "", space_after=8)

    add_p(doc, "TRƯỜNG ĐẠI HỌC BÁCH KHOA HÀ NỘI", size_pt=13.5, bold=True, color=NAVY_RGB, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=2)
    add_p(doc, "HỌC PHẦN: EE4266 – MẠNG TRUYỀN THÔNG CÔNG NGHIỆP & IOT", size_pt=12, bold=True, color=MUTED_RGB, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=22)

    # Decorative navy rule
    p_rule = doc.add_paragraph()
    p_rule.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_rule.paragraph_format.space_after = Pt(18)
    p_rule._p.get_or_add_pPr().append(
        parse_xml(
            f'<w:pBdr {nsdecls("w")}>'
            f'<w:bottom w:val="single" w:sz="18" w:space="1" w:color="{NAVY_HEX}"/>'
            f'</w:pBdr>'
        )
    )

    add_p(doc, "BÁO CÁO MỐC M3", size_pt=16, bold=True, color=NAVY_RGB, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=6)
    add_p(
        doc,
        "KẾT QUẢ THỰC NGHIỆM, PHÂN TÍCH HIỆU NĂNG\nVÀ TỔNG DUYỆT GATEWAY CoAP ↔ MQTT",
        size_pt=20,
        bold=True,
        color=DARK_RGB,
        align=WD_ALIGN_PARAGRAPH.CENTER,
        space_after=10,
        line_spacing=1.22,
    )
    add_p(
        doc,
        "Đánh giá 5 chế độ (A-CON, A-NON, B-Q0, B-Q1, B-Q2), kịch bản mất uplink 60 s (E5)\nvà độ tin cậy luồng điều khiển (E6) dưới mạng suy giảm kiểm soát bằng tc netem",
        size_pt=11.5,
        italic=True,
        color=MUTED_RGB,
        align=WD_ALIGN_PARAGRAPH.CENTER,
        space_after=26,
        line_spacing=1.2,
    )

    # Info box table
    info_rows = [
        ["Nhóm thực hiện", "Nhóm G03"],
        ["Thành viên & MSSV", "1. [Điền Họ và Tên – MSSV]\n2. [Điền Họ và Tên – MSSV]\n3. [Điền Họ và Tên – MSSV]"],
        ["Giảng viên hướng dẫn", "[Điền tên giảng viên]"],
        ["Kho mã nguồn GitHub", "https://github.com/quagha999-afk/EE4266-G03."],
        ["Dữ liệu thực nghiệm", "69 / 69 lượt E1–E6 (68/69 lượt hợp lệ 100%, ngày 25–26/12/2026)"],
    ]
    tbl = doc.add_table(rows=len(info_rows), cols=2)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False
    set_table_borders(tbl, color_hex="CBD5E1", sz="6")
    for i, (k, v) in enumerate(info_rows):
        row = tbl.rows[i]
        c0, c1 = row.cells[0], row.cells[1]
        c0.width = Cm(5.2)
        c1.width = Cm(10.8)
        set_cell_shading(c0, CALLOUT_HEX)
        set_cell_shading(c1, "FFFFFF")
        set_cell_margins(c0, top=90, bottom=90, left=120, right=100)
        set_cell_margins(c1, top=90, bottom=90, left=120, right=100)
        p0 = c0.paragraphs[0]
        p0.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p0.paragraph_format.space_after = Pt(0)
        set_run_font(p0.add_run(k), size_pt=11, bold=True, color=NAVY_RGB)
        p1 = c1.paragraphs[0]
        p1.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p1.paragraph_format.space_after = Pt(0)
        p1.paragraph_format.line_spacing = 1.18
        set_run_font(p1.add_run(v), size_pt=11, color=DARK_RGB)

    for _ in range(5):
        add_p(doc, "", space_after=8)

    add_p(doc, "Hà Nội, tháng 12 năm 2026", size_pt=11.5, italic=True, color=MUTED_RGB, align=WD_ALIGN_PARAGRAPH.CENTER)
    doc.add_page_break()


def load_summary_rows(csv_path: str) -> List[List[str]]:
    out = []
    with open(csv_path, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["experiment"].startswith("E6"):
                continue
            ov_w = f"{float(r['overhead_wifi_avg']):.2f}" if r["overhead_wifi_avg"] else "—"
            ov_u = f"{float(r['overhead_up_avg']):.2f}" if r["overhead_up_avg"] else "—"
            p50 = f"{float(r['e2e_p50_ms']):.1f}" if r["e2e_p50_ms"] else "—"
            p95 = f"{float(r['e2e_p95_ms']):.1f}" if r["e2e_p95_ms"] else "—"
            mx = f"{float(r['e2e_max_ms']):.1f}" if r["e2e_max_ms"] else "—"
            loss_s = f"{float(r['loss_pct_avg']):.2f}"
            if r["experiment"] in ("E2-L10", "E2-L20") and r["mode"] == "A-CON":
                loss_s += "*"
            out.append([
                r["experiment"],
                r["mode"],
                f"{r['clock_valid_runs']}/{r['n_runs']}",
                f"{float(r['unique_avg']):.1f}",
                loss_s,
                str(r["late_total"]),
                str(r["dup_logger_total"]),
                f"{float(r['dropped_src_avg']):.1f}",
                p50,
                p95,
                mx,
                f"{ov_w} / {ov_u}",
            ])
    return out


def build_docx(root_dir: str, out_path: str) -> None:
    doc = Document()

    # Configure page setup (A4)
    section = doc.sections[0]
    section.page_width = Cm(21.0)
    section.page_height = Cm(29.7)
    section.top_margin = Cm(2.0)
    section.bottom_margin = Cm(2.0)
    section.left_margin = Cm(2.5)
    section.right_margin = Cm(2.0)
    section.header_distance = Cm(1.0)
    section.footer_distance = Cm(1.0)
    add_page_number_footer(section)

    # Set default Normal style font
    normal = doc.styles["Normal"]
    normal.font.name = "Times New Roman"
    normal.font.size = Pt(12)
    rpr = normal.element.get_or_add_rPr()
    rfonts = rpr.get_or_add_rFonts()
    rfonts.set(qn("w:ascii"), "Times New Roman")
    rfonts.set(qn("w:hAnsi"), "Times New Roman")

    # ==================== COVER PAGE ====================
    add_cover_page(doc)

    # ==================== SECTION 1 ====================
    add_h1(doc, "1. Kiến trúc hệ thống, cấu hình tham chiếu & kiểm chứng tính hợp lệ", space_before=0)
    add_p(
        doc,
        "Báo cáo này tổng hợp toàn bộ kết quả thực nghiệm Mốc M3 của đồ án EE4266 (Nhóm G03), "
        "tuân thủ quy định trung thực dữ liệu tại Mục 9.1: mọi số liệu, bảng và đồ thị đều được "
        "trích xuất trực tiếp từ dữ liệu thô thu trên phần cứng thật (thư mục experiments/ trên repo Git).",
        size_pt=11.5,
    )

    add_h2(doc, "1.1. Sơ đồ phần cứng, địa chỉ IP và phiên bản phần mềm (Phụ lục A.1)")
    add_styled_table(
        doc,
        ["Tầng", "Thiết bị & Hệ điều hành", "Giao diện & IP", "Phần mềm / Phiên bản chính"],
        [
            ["Nút biên\n(Node)", "1 × ESP32-S3 (esp32-1)\nCảm biến giả lập, LED GPIO 2", "Wi-Fi STA (wlan0)\n10.42.0.99/24", "ESP-IDF v5.3.5, espressif/coap 4.3.5~8\nWIFI_PS_NONE, max_tx_power = 11 dBm"],
            ["Gateway\n(Bridge)", "Raspberry Pi (Linux 6.18)\nchrony NTP server", "wlan0: 10.42.0.1/24\neth0: 192.168.100.1/24", "Python 3.13.5, aiocoap 0.4.17, paho-mqtt 2.2.0\nchrony 4.6.1, tc netem + ifb0/ifb1, tcpdump, ethtool"],
            ["Server\n(Broker)", "Laptop Windows\nCáp Ethernet trực tiếp tới Pi", "Ethernet 2:\n192.168.100.2/24", "Eclipse Mosquitto 2.1.4 (port 1883)\nPython 3.14.6, paho-mqtt 2.2.0, Logger F7"],
        ],
        col_widths_cm=[2.1, 4.3, 3.6, 6.5],
        font_size_pt=9.0,
    )

    add_h2(doc, "1.2. Cấu hình tham chiếu cho thí nghiệm E1–E6 (Mục 6.5)")
    add_styled_table(
        doc,
        ["Thành phần", "Cấu hình áp dụng (được ghi lại trong run.json của từng lượt)"],
        [
            ["ESP32 – MQTT (Luồng B)", "Clean Session = 0; Client ID cố định g03-esp32-1; Keep Alive = 30 s; outbox expiry = 360 s (≥ 300 s); message_retransmit_timeout = 10000 ms; tự động kết nối lại; LWT offline (QoS 1, retained)."],
            ["ESP32 – CoAP (Luồng A)", "Mặc định RFC 7252: ACK_TIMEOUT = 2 s, MAX_RETRANSMIT = 4, NSTART = 1; POST coap://10.42.0.1/telemetry (CON/NON); chỉ coi giao xong khi nhận 2.04 Changed."],
            ["Bridge – MQTT & Queue", "Clean Session = 0; Client ID cố định bridge-g03; publish telemetry QoS 1; subscribe cmd QoS 1; reconnect backoff 1–8 s; hàng đợi FIFO 500 mẫu (đầy bỏ mẫu cũ nhất); chống trùng CoAP theo (peer_ip, peer_port, MID)."],
            ["Logger (Server – F7)", "Subscribe ee4266/g03/# với QoS 2; kiểm tra SUBACK Granted QoS = 2; Clean Session = 0; Client ID cố định logger-g03; ghi log thô trước mọi bước lọc trùng."],
            ["Luồng lệnh C (E6)", "Topic cmd/led (QoS 1, không retained) → PUT coap://10.42.0.99/actuator/led (CON) → cmd/led/ack; lệnh đặt trạng thái led=0/1; nhớ 32 cmd_id; ttl_ms = 10000 ms kiểm tra ở cả Bridge và ESP32."],
        ],
        col_widths_cm=[4.2, 12.3],
        font_size_pt=9.0,
    )

    add_h2(doc, "1.3. Quy mô ma trận đo & kiểm chứng tính hợp lệ (Mục 6.2, 6.7)")
    add_rich_p(doc, [
        ("Tổng số lượt đã hoàn thành: ", "b"),
        ("69 / 69 lượt ", "bnavy"),
        ("(15 lượt E1, 15 lượt E2-L10, 15 lượt E2-L20, 5 lượt E3-L10, 5 lượt E4-D50, 6 lượt E5a, 6 lượt E5b và 2 lượt E6). "
         "Mỗi lượt telemetry sinh 200 mẫu (1 mẫu/s) sau 10 s warm-up, xả hàng đợi (drain) tối đa 120 s (180 s cho E5), "
         "theo dõi thêm 30 s (tail) để bắt bản trùng/đến muộn; thứ tự chế độ được xáo trộn theo seed cố định.", ""),
    ], bullet=True)
    add_rich_p(doc, [
        ("Kiểm chứng độ tin cậy phép đo: ", "b"),
        ("68 / 69 lượt đạt trọn vẹn cả 4 điều kiện: ", ""),
        ("clock_valid = true", "code"),
        (" (10 lần GET /time trước và sau khi đặt netem đều có RTT_min ≤ 20 ms, sai số bảo thủ ≤ 15 ms, không nhảy đồng hồ SNTP), ", ""),
        ("boot_consistent = true", "code"),
        (" (không reset giữa chừng), ", ""),
        ("offload_ok = true", "code"),
        (" (đã tắt GRO/GSO/TSO trên wlan0 & eth0) và ", ""),
        ("max_frame_len ≤ 1514 B", "code"),
        (".", ""),
    ], bullet=True)
    add_rich_p(doc, [
        ("Đồng hồ Server ↔ Gateway & lọc trùng: ", "b"),
        ("Cả 3 mốc kiểm tra bằng NTP (m3_e1_r1_server_clock.json, m3_server_clock_after_e2l10.json, m3_server_clock_final.json) đều hợp lệ với sai số bảo thủ ", ""),
        ("5.51 – 8.17 ms ≤ 15 ms", "b"),
        (". Toàn bộ 69 lượt đạt ", ""),
        ("dup_after_app_dedup = 0", "code"),
        (" sau bước loại trùng khóa (run, dev, boot, seq).", ""),
    ], bullet=True)
    add_callout(
        doc,
        "Ghi chú minh bạch (Mục 6.7):",
        [
            ("Lượt ", ""),
            ("E2-L20-A-NON-r1-20261225_200953", "code"),
            (" có sai số đồng hồ trước lượt là ", ""),
            ("18.833 ms", "b"),
            (" (vượt ngưỡng 15 ms nhẹ 3.8 ms; sau lượt đạt 14.761 ms). Dữ liệu thô của lượt này vẫn được lưu nguyên trạng trong repo nhưng đã được ", ""),
            ("loại khỏi thống kê độ trễ", "b"),
            (" (p50/p95/max của E2-L20 A-NON chỉ tính trên 2 lượt hợp lệ r2, r3).", ""),
        ],
    )

    # ==================== SECTION 2 ====================
    add_h1(doc, "2. Tổng hợp kết quả thực nghiệm (Mục 6.6)")
    add_p(
        doc,
        "Bảng dưới đây tổng hợp các chỉ số chính theo từng cặp (kịch bản, chế độ), đọc trực tiếp từ file "
        "analysis/m3_grouped_summary.csv. Cột 'Ov w/u' lần lượt là Overhead (tổng byte tầng IP / byte payload "
        "duy nhất nhận trong cửa sổ) trên chặng Wi-Fi (wlan0) và chặng Uplink (eth0). "
        "Hai lượt E6 (luồng lệnh C) được trình bày riêng ở Mục 3.6.",
        size_pt=11.0,
    )

    summary_rows = load_summary_rows(os.path.join(root_dir, "analysis", "m3_grouped_summary.csv"))
    add_styled_table(
        doc,
        ["Kịch bản", "Chế độ", "Hợp lệ", "Nhận TB", "Mất %", "Muộn", "Trùng", "Drop src", "p50 (ms)", "p95 (ms)", "Max (ms)", "Ov (w / u)"],
        summary_rows,
        col_widths_cm=[1.55, 1.35, 1.1, 1.25, 1.2, 0.95, 0.95, 1.15, 1.5, 1.65, 1.75, 2.1],
        font_size_pt=8.0,
    )
    add_p(
        doc,
        "* Ghi chú: Ở E2-L10 A-CON, lần lặp r2 có 137 mẫu trong cửa sổ và 63 mẫu đến muộn ở bước tail (r1, r3 đều đạt 200/200 trong cửa sổ); "
        "theo Mục 6.3 mẫu đến muộn tính vào tỉ lệ mất cửa sổ nhưng báo riêng. Ở E2-L20 A-CON, hàng đợi nguồn 64 mẫu đầy tràn (dropped_src = 49, 61, 79). "
        "Goodput nền E1 đạt 103.46 B/s (Luồng A) và 102.46 B/s (Luồng B).",
        size_pt=9.2,
        italic=True,
        color=MUTED_RGB,
        space_after=4,
    )
    add_rich_p(doc, [
        ("Thời gian qua Gateway ở E1 (đo trên bridge_proc_ms của Luồng A): ", "b"),
        ("A-CON có ", ""), ("p50 = 10.3 ms, p95 = 26.7 ms", "b"),
        ("; A-NON có ", ""), ("p50 = 9.0 ms, p95 = 18.0 ms", "b"),
        (". Thời gian xử lý dịch giao thức trên Raspberry Pi rất nhỏ so với trễ mạng.", ""),
    ], size_pt=11.0, bullet=True)

    plots_dir = os.path.join(root_dir, "analysis", "plots")
    add_figure(
        doc,
        os.path.join(plots_dir, "fig1_e1_latency_cdf.png"),
        "Hình 1. Kịch bản E1 (nền 0% mất gói): CDF độ trễ đầu-cuối của 5 chế độ (gộp r1–r3, n = 600 mẫu/chế độ, loss = 0%).",
        width_cm=15.0,
    )
    add_figure(
        doc,
        os.path.join(plots_dir, "fig2_e2_e3_loss_and_cdf.png"),
        "Hình 2. So sánh tỉ lệ nhận giữa E2 (mất gói Wi-Fi) và E3 (mất gói Uplink) cùng CDF độ trễ đầu-cuối tại E2-L10.",
        width_cm=16.0,
    )

    # ==================== SECTION 3 ====================
    add_h1(doc, "3. Trả lời 6 câu hỏi bắt buộc trong phần phân tích (Mục 6.9)")

    # Q6.9.1
    add_h2(doc, "3.1. Câu 6.9.1 — Độ trễ của Luồng B khi mất gói: TCP retransmission vs MQTT DUP = 1")
    add_p(
        doc,
        "Phân tích trực tiếp các gói tin TCP/MQTT trên file wlan0.pcap trong cửa sổ đo của các lượt E2-L10 và E2-L20 tiêu biểu "
        "cho kết quả như sau:",
        size_pt=11.2,
    )
    add_styled_table(
        doc,
        ["Lượt chạy", "TCP data (→1883)", "TCP retrans", "MQTT PUBLISH", "MQTT DUP=1", "Trùng Logger"],
        [
            ["E2-L10-B-Q1-r1-20261225_183945", "229", "25", "218", "12", "0"],
            ["E2-L10-B-Q2-r1-20261225_184354", "400", "36", "185", "0", "0"],
            ["E2-L20-B-Q1-r1-20261225_200538", "175", "40", "168", "0", "1"],
            ["E2-L20-B-Q1-r3-20261225_203502", "181", "48", "169", "9", "3"],
            ["E2-L20-B-Q2-r1-20261225_195708", "366", "63", "158", "0", "0"],
        ],
        col_widths_cm=[6.2, 2.3, 2.0, 2.2, 1.9, 1.9],
        font_size_pt=8.7,
    )
    add_rich_p(doc, [
        ("TCP retransmission là nguyên nhân phổ biến nhất: ", "b"),
        ("xảy ra 25–63 lần/lượt do mất gói hoặc mất TCP ACK trên chặng Wi-Fi. Ví dụ trong ", ""),
        ("E2-L10-B-Q1-r1/wlan0.pcap", "code"),
        (" là các Frame ", ""), ("#48, #74", "b"),
        (" (phát lại cùng số TCP sequence); trong ", ""),
        ("E2-L20-B-Q1-r3/wlan0.pcap", "code"),
        (" là các Frame ", ""), ("#30, #36, #69", "b"), (".", ""),
    ], size_pt=11.0, bullet=True)
    add_rich_p(doc, [
        ("MQTT DUP = 1 chỉ kích hoạt khi vượt ngưỡng cấu hình esp-mqtt: ", "b"),
        ("vì ", ""), ("message_retransmit_timeout = 10000 ms", "code"),
        (", hầu hết gói mất lẻ được tầng TCP tự chữa trước khi hết 10 s. Khi nghẽn nặng vượt 10 s mới xuất hiện MQTT DUP=1, "
         "ví dụ Frame ", ""), ("#62 → #104 (cách đúng 10.000 s) → #174", "b"),
        (" tại ", ""), ("E2-L10-B-Q1-r1/wlan0.pcap", "code"),
        (" và Frame ", ""), ("#157, #256, #373", "b"),
        (" tại ", ""), ("E2-L20-B-Q1-r3/wlan0.pcap", "code"),
        (". Khi kết hợp rớt kết nối/reconnect, độ trễ đuôi tăng mạnh (p95 = 20–29 s). Đáng chú ý 3 bản trùng tới Logger ở E2-L20-B-Q1-r3 có cờ DUP = 0 "
         "do phát sinh ở ranh giới mất PUBACK khi phiên TCP đứt và nối lại.", ""),
    ], size_pt=11.0, bullet=True)

    # Q6.9.2
    add_h2(doc, "3.2. Câu 6.9.2 — Bậc trễ T, 3T, 7T và hàng đợi NSTART = 1 của A-CON")
    add_p(
        doc,
        "Phân rã ba mốc thời gian t_gen, t_send_start và t_done từ log UART esp32_serial.log của cả 3 lượt E2-L10-A-CON "
        "(600 mẫu tổng cộng):",
        size_pt=11.2,
    )
    add_styled_table(
        doc,
        ["Lượt chạy", "n", "Chờ hàng đợi\n(t_start − t_gen)", "Truyền CoAP\n(t_done − t_start)", "wait_p50\n(ms)", "tx_p50 / max\n(ms)", "Phân bố bậc thời gian truyền"],
        [
            ["E2-L10-A-CON-r1", "200", "93.3%", "6.7%", "12411", "9 / 20826", "0-retry: 160 | ~T: 26 | ~3T: 13 | ~7T: 1"],
            ["E2-L10-A-CON-r2", "200", "95.6%", "4.4%", "8042", "9 / 69829", "0-retry: 173 | ~T: 21 | ~3T: 4 | ~7T: 1 | ≥4: 1"],
            ["E2-L10-A-CON-r3", "200", "73.7%", "26.3%", "51", "9 / 8008", "0-retry: 167 | ~T: 30 | ~3T: 3"],
        ],
        col_widths_cm=[2.85, 0.75, 2.2, 2.2, 1.4, 2.1, 5.0],
        font_size_pt=8.4,
    )
    add_rich_p(doc, [
        ("Xuất hiện rõ các bậc backoff RFC 7252 (T ∈ [2, 3] s, 3T, 7T): ", "b"),
        ("trong 600 mẫu có 500 mẫu đi ngay (< 1 s), 77 mẫu truyền lại 1 lần (~T: 2–3 s), 20 mẫu 2 lần (~3T: 6–9 s), 2 mẫu 3 lần (~7T: 14–21 s) và 1 mẫu ≥ 4 lần.", ""),
    ], size_pt=11.0, bullet=True)
    add_rich_p(doc, [
        ("Tác nhân chính làm phình độ trễ là hàng đợi nguồn do NSTART = 1: ", "b"),
        ("thời gian chờ trong hàng đợi (t_start − t_gen) chiếm tới ", ""),
        ("73.7% – 95.6%", "bnavy"),
        (" tổng độ trễ tại ESP32 (hiện tượng Head-of-Line blocking). Khi mất gói lên 20% (E2-L20), tốc độ gửi trung bình nhỏ hơn tốc độ sinh 1 mẫu/s (ρ > 1), "
         "làm đầy tràn hàng đợi 64 ô và gây mất tại nguồn dropped_src = 49, 61, 79 mẫu.", ""),
    ], size_pt=11.0, bullet=True)

    add_figure(
        doc,
        os.path.join(plots_dir, "fig3_q2_acon_decomposition.png"),
        "Hình 3. Câu 6.9.2: Phân bố thời gian truyền CoAP CON theo bậc T, 3T, 7T (trái) và tỉ trọng trễ chờ hàng đợi NSTART=1 so với trễ truyền (phải).",
        width_cm=16.0,
    )

    # Q6.9.3
    add_h2(doc, "3.3. Câu 6.9.3 — Overhead từng đoạn: QoS 0/1/2 so với NON/CON")
    add_figure(
        doc,
        os.path.join(plots_dir, "fig4_overhead_by_segment.png"),
        "Hình 4. Câu 6.9.3: So sánh Overhead (tổng byte IP / payload duy nhất) của 5 chế độ trên chặng wlan0 và eth0 qua 5 kịch bản.",
        width_cm=15.5,
    )
    add_rich_p(doc, [
        ("Chặng Wi-Fi (wlan0): ", "b"),
        ("Ở điều kiện nền E1, ", ""), ("A-CON (1.86) ≈ A-NON (1.87)", "b"),
        (" thấp hơn rõ rệt so với B-Q0 (2.22), B-Q1 (2.64) và B-Q2 (3.51) — tiết kiệm ", ""),
        ("16% – 47%", "bnavy"),
        (" byte IP nhờ CoAP/UDP gọn hơn MQTT/TCP (B-Q2 cao nhất do bắt tay 4 gói PUBLISH/PUBREC/PUBREL/PUBCOMP). "
         "Ở E2-L10, A-NON (1.95) và A-CON (2.26) vẫn gọn hơn toàn bộ Luồng B. Riêng E2-L20, A-CON tăng lên 3.44 vì phải truyền lại dày đặc "
         "trong khi mẫu số (số mẫu nhận trong cửa sổ) tụt xuống ~76 mẫu.", ""),
    ], size_pt=11.0, bullet=True)
    add_rich_p(doc, [
        ("Chặng Uplink (eth0): ", "b"),
        ("Luồng A (2.55–2.87) có Overhead gần tương đương B-Q1 (2.60–2.69) trên mọi kịch bản vì Bridge đều chuyển tiếp lên Broker bằng MQTT QoS 1 trên TCP.", ""),
    ], size_pt=11.0, bullet=True)

    # Q6.9.4
    add_h2(doc, "3.4. Câu 6.9.4 — E5a vs E5b: Phát hiện mất uplink, khôi phục & xả tồn đọng")
    add_styled_table(
        doc,
        ["Kịch bản – Chế độ", "Broker phát hiện đứt\n(sau t_outage)", "Bridge phát hiện đứt\n(sau t_outage)", "Mẫu đầu sau\nkhôi phục", "Xả xong ≤125\nsau khôi phục", "Đúng thứ tự\n(in_order)", "Trùng\nLogger"],
        [
            ["E5a A-CON (eth0 down)", "+0.1 – 0.4 s", "+34.1 – 57.1 s", "+18.0 – 25.1 s", "+19.0 – 26.0 s", "True (3/3)", "6 (2/lượt)"],
            ["E5a B-Q1 (eth0 down)", "−0.4 – 0.4 s", "—", "+17.5 – 20.3 s", "+185.2 – 212.6 s", "False (3/3)", "1"],
            ["E5b A-CON (loss 100%)", "+18.1 – 44.7 s", "+31.1 – 56.1 s", "+1.4 – 8.8 s", "+4.8 – 9.6 s", "True (3/3)", "6 (2/lượt)"],
            ["E5b B-Q1 (loss 100%)", "+18.8 – 44.3 s", "—", "+0.2 – 1.9 s", "+184.1 – 196.2 s", "False (3/3)", "2"],
        ],
        col_widths_cm=[3.2, 2.45, 2.45, 2.15, 2.35, 1.95, 1.95],
        font_size_pt=8.1,
    )
    add_figure(
        doc,
        os.path.join(plots_dir, "fig5_e5_outage_comparison.png"),
        "Hình 5. Câu 6.9.4: Độ trễ theo số thứ tự mẫu seq (trái) và so sánh thời điểm phát hiện đứt, phục hồi, xả bù giữa E5a và E5b (phải).",
        width_cm=16.0,
    )
    add_rich_p(doc, [
        ("Vai trò của lỗi TCP và Keep Alive (30 s): ", "b"),
        ("Trên Laptop Server, E5a (eth0 down) bị phát hiện tức thì (0.1–0.4 s) do rớt tín hiệu vật lý đóng socket; "
         "còn E5b (loss 100%) buộc phải chờ lỗi TCP (18.1–37.5 s) hoặc hết hạn Keep Alive 1.5 × 30 s (44.3–44.7 s). "
         "Ngược lại, trên Gateway Linux cả E5a lẫn E5b đều phát hiện qua Keep alive timeout sau 31.1–57.1 s — chứng tỏ cách (a) "
         "không phải lúc nào cũng phát hiện nhanh hơn cách (b). Khi khôi phục, E5b lại nối lại nhanh hơn E5a khoảng 16 s "
         "vì eth0 down → up cần thời gian thương lượng lại liên kết Ethernet vật lý.", ""),
    ], size_pt=11.0, bullet=True)
    add_rich_p(doc, [
        ("Ưu thế tuyệt đối của hàng đợi FIFO trên Bridge: ", "b"),
        ("A-CON giữ đủ 200/200 mẫu ở cả 6/6 lượt, ", ""), ("đúng thứ tự thời gian (in_order = True)", "bnavy"),
        (", xả sạch tồn đọng trong chỉ 1–5 s sau khi nối lại (2 bản trùng biên QoS 1/lượt đều về 0 sau lọc trùng). "
         "Ngược lại, outbox esp-mqtt của B-Q1 xả ", ""), ("lộn xộn thứ tự (in_order = False ở 6/6 lượt)", "b"),
        (", kéo dài 184–212 s mới xong và mất 1 mẫu ở E5b-r3.", ""),
    ], size_pt=11.0, bullet=True)

    # Q6.9.5
    add_h2(doc, "3.5. Câu 6.9.5 — Kết luận mức hệ thống A/B & Giới hạn của phép so sánh")
    add_callout(
        doc,
        "Giới hạn phép so sánh (Mục 6.1):",
        [
            ("Thí nghiệm E1–E5 so sánh ", ""),
            ("hai hệ thống kiến trúc khác nhau", "b"),
            (" (Luồng A: CoAP/UDP tách TCP tại Bridge + hàng đợi FIFO 500 mẫu; Luồng B: MQTT/TCP trực tiếp từ ESP32 xuyên NAT). "
             "Vì vậy kết quả phản ánh ưu/nhược điểm ở mức hệ thống, ", ""),
            ("không đủ để kết luận tổng quát 'CoAP tốt hơn MQTT'", "b"),
            (".", ""),
        ],
    )
    add_rich_p(doc, [
        ("Mất gói trên Uplink (E3-L10): ", "b"),
        ("Cả A-NON lẫn A-CON đều đạt 200/200 (0% mất) nhờ Bridge tách TCP và bảo vệ chặng eth0 bằng MQTT QoS 1 (trong khi E2-L10 A-NON mất 9.17%).", ""),
    ], size_pt=11.0, bullet=True)
    add_rich_p(doc, [
        ("Mất gói nặng trên Wi-Fi (E2-L20): ", "b"),
        ("Cơ chế cửa sổ trượt (sliding window / pipelining) của TCP giúp B-Q1 giữ 99% mẫu trong cửa sổ (198/200), còn A-CON bị nghẽn NSTART = 1 làm đầy hàng đợi nguồn 64 mẫu.", ""),
    ], size_pt=11.0, bullet=True)
    add_rich_p(doc, [
        ("Đứt uplink kéo dài (E5a/E5b): ", "b"),
        ("Hàng đợi FIFO trên Gateway của Luồng A giúp xả nhanh (< 10 s sau nối lại) và bảo toàn đúng thứ tự dữ liệu.", ""),
    ], size_pt=11.0, bullet=True)
    add_rich_p(doc, [
        ("Chi phí băng thông Wi-Fi (wlan0): ", "b"),
        ("UDP + CoAP nhẹ hơn TCP + MQTT từ 16% đến 47% khi mạng sạch hoặc mất gói nhẹ (≤ 10%).", ""),
    ], size_pt=11.0, bullet=True)

    # Q6.9.6
    add_h2(doc, "3.6. Câu 6.9.6 — Kết quả E6 & Đề xuất cấu hình cho U1, U2, U3 (Mục 6.8)")
    add_figure(
        doc,
        os.path.join(plots_dir, "fig6_e6_command_cdf.png"),
        "Hình 6. Thí nghiệm E6 (Luồng lệnh C): CDF độ trễ ACK đầu tiên (trái) và phân loại kết quả thực thi 100 lệnh (phải).",
        width_cm=16.0,
    )
    add_styled_table(
        doc,
        ["Hồ sơ", "Yêu cầu định lượng", "Cấu hình đề xuất", "Cơ sở số liệu & đánh đổi"],
        [
            ["U1\nGiám sát định kỳ", "1 mẫu/s; mất ≤ 5%;\nưu tiên overhead thấp", "A-NON (mạng sạch)\nA-CON (Wi-Fi mất ≤ 10%)", "Ở E1/E4, A-NON có overhead Wi-Fi thấp nhất (1.81–1.87), 0% mất, p95 = 68–122 ms. Khi mất gói Wi-Fi 10%, A-NON mất 9.17% và B-Q0 mất 7.50% (> 5%), nên chọn A-CON (ov_w = 2.26). Đánh đổi: suy giảm mạnh ở loss 20%."],
            ["U2\nCảnh báo quan trọng", "0 mất mẫu; p95 ≤ 3 s\n@ loss 10%; chịu đứt\nuplink 60 s", "Không cấu hình tham chiếu\nđạt trọn @ Wi-Fi loss 10%;\nkhuyến nghị A-CON (có tinh chỉnh)", "Ở E2-L10, cả 3 chế độ 0% mất đều có p95 > 3 s (A-CON: 14.1 s, B-Q1: 20.7 s, B-Q2: 3.68 s). Ở E3-L10 (p95 = 272 ms, 0% mất) và E5a/E5b (200/200, FIFO đúng thứ tự, xả < 10 s), A-CON vượt trội. Cần giảm ACK_TIMEOUT / tăng NSTART cho Wi-Fi xấu."],
            ["U3\nĐiều khiển (E6)", "p95 ≤ 1 s @ loss 10%;\nlệnh lặp không gây sai", "Hợp đồng lệnh ĐẠT 100%;\nmặc định RFC 7252 KHÔNG\nĐẠT p95 ≤ 1 s @ E6-L10", "E6-L0: 100/100 applied, p50 = 58 ms, p95 = 87 ms (ver=100, led=0). E6-L10: 84 applied, 7 duplicate, 8 expired (ver=300, led=0) nhưng p95 = 6388 ms > 1 s do xác suất rơi ít nhất 1 chiều là 1 − 0.9² = 19% > 5%, 1 lần backoff 2–3 s đã vượt 1 s. Đề xuất hạ ACK_TIMEOUT xuống 0.3–0.5 s trong LAN."],
        ],
        col_widths_cm=[2.5, 3.2, 3.7, 7.1],
        font_size_pt=8.4,
        col_aligns=[WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.JUSTIFY],
    )

    # ==================== SECTION 4 ====================
    add_h1(doc, "4. Phụ lục: Gợi ý minh họa Wireshark (bổ sung khi nộp bản cuối)")
    add_p(
        doc,
        "Nhóm đã lưu đầy đủ 138 file .pcap thật (đã tắt offload GRO/GSO/TSO) trong các thư mục con của experiments/. "
        "Để trực quan hóa thêm trong bản nộp cuối hoặc khi giảng viên yêu cầu soi gói tin tại lớp, có thể mở nhanh hai file tiêu biểu sau:",
        size_pt=11.0,
    )
    add_styled_table(
        doc,
        ["Minh họa", "Đường dẫn file .pcap", "Display Filter trên Wireshark", "Điểm cần soi"],
        [
            ["Câu 6.9.1\nTCP vs MQTT DUP", "experiments/E2-L10-B-Q1-r1-20261225_183945/wlan0.pcap", "tcp.analysis.retransmission || mqtt.dupflag == 1", "Frame #48, #74 (TCP retrans) và #62 → #104 (DUP=1 cách 10.000 s)"],
            ["Câu 6.9.2\nCoAP CON backoff", "experiments/E2-L10-A-CON-r1-20261225_185626/wlan0.pcap", "coap", "Chuỗi CON POST truyền lại quanh T = 2–3 s, 3T = 6–9 s và phản hồi 2.04"],
        ],
        col_widths_cm=[2.6, 5.4, 4.3, 4.2],
        font_size_pt=8.4,
    )

    # ==================== SECTION 5 ====================
    add_h1(doc, "5. Tái lập kết quả tại lớp, nguồn tham khảo & khai báo AI")
    add_p(doc, "Từ thư mục gốc của kho mã nguồn EE4266-G03, chạy hai lệnh sau để tái tạo toàn bộ bảng tổng hợp và 6 đồ thị trực tiếp từ dữ liệu thô:", size_pt=11.2)
    add_code_block(doc, [
        r"python analysis\analyze.py --all experiments --out analysis\summary_table.csv",
        r"python analysis\generate_m3_charts.py",
    ])
    add_h2(doc, "5.1. Nguồn tham khảo & tiêu chuẩn")
    add_rich_p(doc, [("OASIS MQTT Version 3.1.1; IETF RFC 7252 (The Constrained Application Protocol – CoAP).", "")], size_pt=10.8, bullet=True)
    add_rich_p(doc, [("Tài liệu chính thức ESP-IDF v5.3.5 (esp-mqtt, espressif/coap, lwIP SNTP, NVS, FreeRTOS), Eclipse Mosquitto 2.x, aiocoap, paho-mqtt, chrony, tc-netem(8), ethtool và Wireshark.", "")], size_pt=10.8, bullet=True)
    add_rich_p(doc, [("Đề bài dự án học tập EE4266 (DeBai_DuAn_EE4266 (1).pdf).", "")], size_pt=10.8, bullet=True)

    add_h2(doc, "5.2. Khai báo sử dụng AI (Mục 9.1)")
    add_rich_p(doc, [
        ("Nhóm sử dụng trợ lý AI để kiểm toán mã nguồn, tái cấu trúc repo theo Mục 5.4, hỗ trợ sửa code/script (firmware/, gateway/, server/, analysis/), "
         "tổng hợp biểu đồ và định dạng tài liệu báo cáo.", ""),
    ], size_pt=10.8, bullet=True)
    add_rich_p(doc, [
        ("Toàn bộ dữ liệu thực nghiệm (.pcap, .csv, .log, run.json) đều do nhóm thu trực tiếp trên phần cứng thật (ESP32-S3, Raspberry Pi, Laptop Windows); "
         "tuyệt đối không tạo giả hay chỉnh sửa dữ liệu đo thô.", ""),
    ], size_pt=10.8, bullet=True)

    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
    doc.save(out_path)
    print(f"DA XUAT FILE WORD THANH CONG: {out_path} ({os.path.getsize(out_path):,} bytes)")


if __name__ == "__main__":
    build_docx(
        root_dir=os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        out_path=os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "docs", "BaoCao_M3_EE4266_G03.docx"),
    )
