"""
build_thesis_chapters.py
Script to replace Chapter 1 and Chapter 2 of MSSV_Họ Và Tên_Báo cáo_Mau 2026.docx
with the comprehensive content for AI Safety Monitor project, strictly adhering to
the university thesis format and styling rules.
"""

import os
import sys
import json
import docx
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.oxml import parse_xml, OxmlElement
from docx.oxml.ns import nsdecls, qn

sys.stdout.reconfigure(encoding='utf-8')

DOCX_PATH = "MSSV_Họ Và Tên_Báo cáo_Mau 2026.docx"
BACKUP_PATH = "MSSV_Họ Và Tên_Báo cáo_Mau 2026_backup.docx"

def style_cell(cell, bg_color=None, top_b="B0BEC5", bottom_b="B0BEC5", left_b="B0BEC5", right_b="B0BEC5",
               sz="4", top_m=100, bottom_m=100, left_m=140, right_m=140, v_align="center"):
    """Áp dụng màu nền, viền và padding cho ô bảng theo OpenXML tcPr."""
    tcPr = cell._tc.get_or_add_tcPr()
    tcW = tcPr.find(qn('w:tcW'))
    
    for child in list(tcPr):
        tcPr.remove(child)
        
    if tcW is not None:
        tcPr.append(tcW)
        
    top_xml = f'<w:top w:val="single" w:sz="{sz}" w:space="0" w:color="{top_b}"/>' if top_b else '<w:top w:val="none"/>'
    left_xml = f'<w:left w:val="single" w:sz="{sz}" w:space="0" w:color="{left_b}"/>' if left_b else '<w:left w:val="none"/>'
    bottom_xml = f'<w:bottom w:val="single" w:sz="{sz}" w:space="0" w:color="{bottom_b}"/>' if bottom_b else '<w:bottom w:val="none"/>'
    right_xml = f'<w:right w:val="single" w:sz="{sz}" w:space="0" w:color="{right_b}"/>' if right_b else '<w:right w:val="none"/>'
    
    tcBorders = parse_xml(f'''
        <w:tcBorders {nsdecls("w")}>
            {top_xml}
            {left_xml}
            {bottom_xml}
            {right_xml}
        </w:tcBorders>
    ''')
    tcPr.append(tcBorders)
    
    if bg_color:
        shd = parse_xml(f'<w:shd {nsdecls("w")} w:val="clear" w:color="auto" w:fill="{bg_color}"/>')
        tcPr.append(shd)
        
    tcMar = parse_xml(f'''
        <w:tcMar {nsdecls("w")}>
            <w:top w:w="{top_m}" w:type="dxa"/>
            <w:left w:w="{left_m}" w:type="dxa"/>
            <w:bottom w:w="{bottom_m}" w:type="dxa"/>
            <w:right w:w="{right_m}" w:type="dxa"/>
        </w:tcMar>
    ''')
    tcPr.append(tcMar)
    
    vAlign = parse_xml(f'<w:vAlign {nsdecls("w")} w:val="{v_align}"/>')
    tcPr.append(vAlign)

def set_row_cant_split(row):
    """Đảm bảo hàng không bị cắt đôi khi sang trang."""
    trPr = row._tr.get_or_add_trPr()
    cantSplit = parse_xml(f'<w:cantSplit {nsdecls("w")}/>')
    trPr.append(cantSplit)

def create_styled_table(doc, headers, data, col_widths, align_cols=None):
    """Tạo bảng dữ liệu chuẩn chỉ theo mẫu luận văn."""
    tbl = doc.add_table(rows=len(data) + 1, cols=len(headers))
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    
    # Header Row
    hdr_row = tbl.rows[0]
    set_row_cant_split(hdr_row)
    for i, h_text in enumerate(headers):
        cell = hdr_row.cells[i]
        cell.width = col_widths[i]
        style_cell(cell, bg_color="BFBFBF", top_b="78909C", bottom_b="78909C",
                   left_b="B0BEC5", right_b="B0BEC5", sz="8", top_m=120, bottom_m=120)
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(3)
        p.paragraph_format.space_after = Pt(3)
        p.paragraph_format.line_spacing = 1.15
        r = p.add_run(h_text)
        r.font.name = "Times New Roman"
        r.font.size = Pt(12)
        r.font.bold = True
        r.font.color.rgb = RGBColor(0, 0, 0)
        
    # Data Rows
    for r_idx, row_data in enumerate(data):
        row = tbl.rows[r_idx + 1]
        set_row_cant_split(row)
        bg = "F9FAFB" if r_idx % 2 == 1 else "FFFFFF"
        for c_idx, val in enumerate(row_data):
            cell = row.cells[c_idx]
            cell.width = col_widths[c_idx]
            style_cell(cell, bg_color=bg, top_b="CFD8DC", bottom_b="CFD8DC",
                       left_b="ECEFF1", right_b="ECEFF1", sz="4", top_m=90, bottom_m=90)
            p = cell.paragraphs[0]
            align = align_cols.get(c_idx, WD_ALIGN_PARAGRAPH.LEFT) if align_cols else WD_ALIGN_PARAGRAPH.LEFT
            p.alignment = align
            p.paragraph_format.space_before = Pt(2)
            p.paragraph_format.space_after = Pt(2)
            p.paragraph_format.line_spacing = 1.15
            r = p.add_run(str(val))
            r.font.name = "Times New Roman"
            r.font.size = Pt(11.5)
            r.font.color.rgb = RGBColor(0x21, 0x21, 0x21)
            
    return tbl

def create_usecase_spec_table(doc, spec_data):
    """Tạo bảng đặc tả Use Case chuẩn RUP/IEEE (2 cột: Thuộc tính & Chi tiết)."""
    headers = ["Thuộc tính", "Nội dung đặc tả chi tiết"]
    col_widths = [Inches(1.8), Inches(4.4)]
    
    tbl = doc.add_table(rows=len(spec_data) + 1, cols=2)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    
    # Header Row
    hdr_row = tbl.rows[0]
    set_row_cant_split(hdr_row)
    for i, h_text in enumerate(headers):
        cell = hdr_row.cells[i]
        cell.width = col_widths[i]
        style_cell(cell, bg_color="BFBFBF", top_b="546E7A", bottom_b="546E7A",
                   left_b="B0BEC5", right_b="B0BEC5", sz="8", top_m=120, bottom_m=120)
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(3)
        p.paragraph_format.space_after = Pt(3)
        r = p.add_run(h_text)
        r.font.name = "Times New Roman"
        r.font.size = Pt(12)
        r.font.bold = True
        
    for r_idx, (prop_name, prop_val) in enumerate(spec_data):
        row = tbl.rows[r_idx + 1]
        set_row_cant_split(row)
        
        # Col 1: Property Name
        c1 = row.cells[0]
        c1.width = col_widths[0]
        style_cell(c1, bg_color="F0F4F8", top_b="CFD8DC", bottom_b="CFD8DC",
                   left_b="B0BEC5", right_b="CFD8DC", sz="4", top_m=100, bottom_m=100)
        p1 = c1.paragraphs[0]
        p1.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p1.paragraph_format.space_before = Pt(2)
        p1.paragraph_format.space_after = Pt(2)
        r1 = p1.add_run(prop_name)
        r1.font.name = "Times New Roman"
        r1.font.size = Pt(11.5)
        r1.font.bold = True
        r1.font.color.rgb = RGBColor(0x1B, 0x36, 0x5D)
        
        # Col 2: Content
        c2 = row.cells[1]
        c2.width = col_widths[1]
        style_cell(c2, bg_color="FFFFFF", top_b="CFD8DC", bottom_b="CFD8DC",
                   left_b="CFD8DC", right_b="B0BEC5", sz="4", top_m=100, bottom_m=100)
        p2 = c2.paragraphs[0]
        p2.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p2.paragraph_format.space_before = Pt(2)
        p2.paragraph_format.space_after = Pt(2)
        p2.paragraph_format.line_spacing = 1.15
        r2 = p2.add_run(prop_val)
        r2.font.name = "Times New Roman"
        r2.font.size = Pt(11.5)
        r2.font.color.rgb = RGBColor(0x21, 0x21, 0x21)
        
    return tbl

def add_body_p(doc, text):
    """Thêm đoạn văn bản thân bài chuẩn style .nd."""
    p = doc.add_paragraph(style='.nd')
    p.text = text
    return p

def add_bullet_p(doc, text):
    """Thêm đoạn văn bản gạch đầu dòng chuẩn style .nd."""
    p = doc.add_paragraph(style='.nd')
    p.text = f"• {text}"
    return p

def add_h1(doc, title, page_break=True):
    """Thêm tiêu đề Chương (Heading 1 - style 1)."""
    p = doc.add_paragraph(style='1')
    if page_break:
        r_br = p.add_run()
        r_br.add_break(docx.enum.text.WD_BREAK.PAGE)
    p.add_run(title)
    return p

def add_h2(doc, title):
    """Thêm tiêu đề Mục lớn (Heading 2 - style 2)."""
    p = doc.add_paragraph(style='2')
    p.text = title
    return p

def add_h3(doc, title):
    """Thêm tiêu đề Tiểu mục (Heading 3 - style 3)."""
    p = doc.add_paragraph(style='3')
    p.text = title
    return p

def add_figure(doc, img_path, caption_title, width=Inches(6.0)):
    """Chèn hình ảnh canh giữa và chú thích hình chuẩn style 4."""
    p_img = doc.add_paragraph()
    p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_img.paragraph_format.space_before = Pt(6)
    p_img.paragraph_format.space_after = Pt(4)
    r = p_img.add_run()
    r.add_picture(img_path, width=width)
    
    p_cap = doc.add_paragraph(style='4')
    p_cap.text = caption_title
    return p_img, p_cap

def add_table_with_caption(doc, caption_title, headers, data, col_widths, align_cols=None):
    """Thêm bảng kèm chú thích bảng chuẩn style 5 đặt bên trên bảng."""
    p_cap = doc.add_paragraph(style='5')
    p_cap.text = caption_title
    tbl = create_styled_table(doc, headers, data, col_widths, align_cols)
    p_space = doc.add_paragraph()
    p_space.paragraph_format.space_before = Pt(0)
    p_space.paragraph_format.space_after = Pt(4)
    return p_cap, tbl, p_space

def add_spec_table_with_caption(doc, caption_title, spec_data):
    """Thêm bảng đặc tả Use Case kèm chú thích bảng chuẩn style 5."""
    p_cap = doc.add_paragraph(style='5')
    p_cap.text = caption_title
    tbl = create_usecase_spec_table(doc, spec_data)
    p_space = doc.add_paragraph()
    p_space.paragraph_format.space_before = Pt(0)
    p_space.paragraph_format.space_after = Pt(4)
    return p_cap, tbl, p_space

def main():
    print(f"Loading document: {DOCX_PATH}")
    doc = docx.Document(DOCX_PATH)
    
    # -------------------------------------------------------------
    # 1. CẬP NHẬT TRANG BÌA CHÍNH VÀ BÌA PHỤ
    # -------------------------------------------------------------
    print("Updating cover page titles...")
    new_title = "NGHIÊN CỨU VÀ XÂY DỰNG HỆ THỐNG GIÁM SÁT AN TOÀN LAO ĐỘNG THỜI GIAN THỰC SỬ DỤNG TRÍ TUỆ NHÂN TẠO (AI SAFETY MONITOR)"
    if len(doc.paragraphs) > 10:
        doc.paragraphs[10].text = new_title
        doc.paragraphs[10].alignment = WD_ALIGN_PARAGRAPH.CENTER
    if len(doc.paragraphs) > 35:
        doc.paragraphs[35].text = new_title
        doc.paragraphs[35].alignment = WD_ALIGN_PARAGRAPH.CENTER
        
    # -------------------------------------------------------------
    # 2. CẬP NHẬT BẢNG TỪ VIẾT TẮT (TBL[0])
    # -------------------------------------------------------------
    print("Updating abbreviations table...")
    t0 = doc.tables[0]
    # Remove existing rows except header
    while len(t0.rows) > 1:
        t0._tbl.remove(t0.rows[-1]._tr)
        
    abbreviations = [
        ("AI", "Artificial Intelligence (Trí tuệ nhân tạo)"),
        ("PPE", "Personal Protective Equipment (Trang thiết bị bảo hộ cá nhân)"),
        ("YOLO", "You Only Look Once (Mô hình phát hiện đối tượng thời gian thực)"),
        ("ByteTrack", "Multi-Object Tracking by Associating Every Detection Box"),
        ("RTSP", "Real-Time Streaming Protocol (Giao thức truyền phát video thời gian thực)"),
        ("DFD", "Data Flow Diagram (Sơ đồ luồng dữ liệu)"),
        ("CSDL", "Cơ sở dữ liệu (Database)"),
        ("API", "Application Programming Interface (Giao diện lập trình ứng dụng)"),
        ("NMS", "Non-Maximum Suppression (Thuật toán triệt tiêu phi cực đại)"),
        ("FPS", "Frames Per Second (Số khung hình trên một giây)"),
        ("mAP", "Mean Average Precision (Độ chính xác trung bình)"),
        ("REST", "Representational State Transfer")
    ]
    for abbr, desc in abbreviations:
        row = t0.add_row()
        set_row_cant_split(row)
        c0, c1 = row.cells[0], row.cells[1]
        style_cell(c0, bg_color="FFFFFF", top_b="CFD8DC", bottom_b="CFD8DC", left_b="B0BEC5", right_b="CFD8DC")
        style_cell(c1, bg_color="FFFFFF", top_b="CFD8DC", bottom_b="CFD8DC", left_b="CFD8DC", right_b="B0BEC5")
        p0 = c0.paragraphs[0]
        p0.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r0 = p0.add_run(abbr)
        r0.font.name = "Times New Roman"
        r0.font.bold = True
        p1 = c1.paragraphs[0]
        r1 = p1.add_run(desc)
        r1.font.name = "Times New Roman"

    # -------------------------------------------------------------
    # 3. CẬP NHẬT PHẦN MỞ ĐẦU
    # -------------------------------------------------------------
    print("Updating Phần Mở Đầu...")
    # Find paragraphs from 'PHẦN MỞ ĐẦU' to Chapter 1
    p_modau_idx = None
    for i, p in enumerate(doc.paragraphs):
        if 'PHẦN MỞ ĐẦU' in p.text and p.style.name == '11':
            p_modau_idx = i
            break
            
    if p_modau_idx is not None:
        # Paragraphs:
        # 216: Lý do thực hiện đề tài
        doc.paragraphs[p_modau_idx + 2].text = (
            "- Trong các ngành công nghiệp nặng, xây dựng công trình và sản xuất chế tạo, an toàn lao động luôn là yếu tố sống còn bảo vệ tính mạng con người và tài sản của doanh nghiệp. Hàng năm, các tai nạn lao động nghiêm trọng xảy ra chủ yếu xuất phát từ sự chủ quan của người lao động khi không tuân thủ các quy định bắt buộc về trang bị bảo hộ cá nhân (Personal Protective Equipment - PPE) như mũ bảo hộ, áo phản quang, găng tay và ủng bảo hộ."
        )
        doc.paragraphs[p_modau_idx + 3].text = (
            "- Phương thức tuần tra, giám sát an toàn thủ công bằng con người hiện nay bộc lộ nhiều hạn chế cố hữu: diện tích công trường rộng lớn, khuất tầm nhìn, nhân lực mỏng và không thể duy trì sự tập trung bao quát liên tục 24/7. Nhận thức được tầm quan trọng cấp bách đó, đề tài \"Nghiên cứu và Xây dựng Hệ thống Giám sát An toàn Lao động Thời gian thực sử dụng Trí tuệ Nhân tạo (AI Safety Monitor)\" được triển khai nhằm giải quyết triệt để bài toán tự động hóa nhận diện vi phạm, ngăn ngừa rủi ro tai nạn và số hóa toàn diện quy trình kiểm toán an toàn."
        )
        # 219: Mục đích nghiên cứu
        doc.paragraphs[p_modau_idx + 5].text = (
            "Đề tài \"Nghiên cứu và Xây dựng Hệ thống Giám sát An toàn Lao động Thời gian thực sử dụng Trí tuệ Nhân tạo (AI Safety Monitor)\" được thực hiện nhằm xây dựng một giải pháp phần mềm - trí tuệ nhân tạo toàn diện, có khả năng xử lý luồng video thời gian thực từ camera công trường để tự động phát hiện, ghi vết và cảnh báo các hành vi vi phạm an toàn lao động."
        )
        doc.paragraphs[p_modau_idx + 6].text = "• Các mục tiêu cốt lõi mà hệ thống hoàn thành:"
        doc.paragraphs[p_modau_idx + 7].text = "• Huấn luyện mô hình học sâu YOLO11 phát hiện chính xác 10 lớp trang bị bảo hộ (Safe / Unsafe) với độ trễ suy luận dưới 15ms/frame."
        doc.paragraphs[p_modau_idx + 8].text = "• Triển khai thuật toán theo dõi đa đối tượng ByteTrack kết hợp bộ lọc Kalman để duy trì định danh công nhân liên tục."
        doc.paragraphs[p_modau_idx + 9].text = "• Thiết kế thuật toán Khử trùng lặp cảnh báo (Deduplication) và bộ đệm Cooldown 5s, ngăn chặn triệt để hiện tượng spam báo động khi công nhân đứng cố định."
        doc.paragraphs[p_modau_idx + 10].text = "• Xây dựng kênh cảnh báo đa kênh tức thời qua Telegram Bot API và giao diện Web Dashboard trong thời gian dưới 1 giây."
        doc.paragraphs[p_modau_idx + 11].text = "• Tự động trích xuất báo cáo thống kê vi phạm an toàn ra định dạng bảng tính Excel (.xlsx đa sheet) và CSV phục vụ công tác nghiệm thu."

    # -------------------------------------------------------------
    # 4. THAY THẾ CHƯƠNG 1 VÀ CHƯƠNG 2
    # -------------------------------------------------------------
    print("Finding boundary elements between Chapter 1 and Chapter 3...")
    body = doc._body._element
    ch1_elem = None
    ch3_elem = None
    
    for elem in body:
        if elem.tag.endswith('p'):
            p = docx.text.paragraph.Paragraph(elem, doc)
            if 'TỔNG QUAN VỀ ĐỀ TÀI' in p.text and p.style.name == '1':
                ch1_elem = elem
            elif 'THIẾT KẾ CƠ SỞ DỮ LIỆU' in p.text and p.style.name == '1':
                ch3_elem = elem

    if not ch1_elem or not ch3_elem:
        print("ERROR: Could not locate Chapter 1 or Chapter 3 heading in body!")
        return

    print("Found Chapter 1 and Chapter 3 headings.")
    
    # Collect all elements between ch1_elem and ch3_elem (including ch1_elem, excluding ch3_elem)
    elements_to_remove = []
    curr = ch1_elem
    while curr is not None and curr != ch3_elem:
        elements_to_remove.append(curr)
        curr = curr.getnext()
        
    print(f"Removing {len(elements_to_remove)} old elements from Chapter 1 and Chapter 2...")
    for elem in elements_to_remove:
        body.remove(elem)
        
    print("Old elements removed successfully.")

    # -------------------------------------------------------------
    # 5. TẠO TẬP HỢP CÁC PHẦN TỬ MỚI CHO CHƯƠNG 1 & CHƯƠNG 2
    # -------------------------------------------------------------
    print("Building new Chapter 1 and Chapter 2 contents...")
    new_elements = []

    def record_p(p):
        new_elements.append(p._p)
        return p

    def record_tbl(tbl):
        new_elements.append(tbl._tbl)
        return tbl

    # Load extracted JSON tables
    with open('extracted_meta_tables.json', 'r', encoding='utf-8') as f:
        meta_tables = json.load(f)
    with open('extracted_uc_tables.json', 'r', encoding='utf-8') as f:
        uc_tables = json.load(f)

    # -------------------------------------------------------------
    # BẮT ĐẦU CHƯƠNG 1
    # -------------------------------------------------------------
    p_ch1 = doc.add_paragraph(style='1')
    r_br = p_ch1.add_run()
    r_br.add_break(docx.enum.text.WD_BREAK.PAGE)
    p_ch1.add_run("TỔNG QUAN VỀ ĐỀ TÀI VÀ CÔNG NGHỆ SỬ DỤNG")
    record_p(p_ch1)

    record_p(add_h2(doc, "Giới thiệu đề tài"))
    record_p(add_h3(doc, "Tên đề tài và bối cảnh nghiên cứu"))
    record_p(add_body_p(doc, 
        "Đề tài tốt nghiệp được thực hiện với định hướng: \"Nghiên cứu và Xây dựng Hệ thống Giám sát An toàn Lao động Thời gian thực sử dụng Trí tuệ Nhân tạo (AI Safety Monitor)\". Nghiên cứu xuất phát từ thực trạng cấp bách trong công tác quản lý an toàn tại các công trường xây dựng, nhà máy sản xuất và các phân xưởng công nghiệp nặng tại Việt Nam cũng như trên toàn thế giới."))
    record_p(add_body_p(doc, 
        "Theo thống kê định kỳ từ Bộ Lao động - Thương binh và Xã hội cũng như Tổ chức Lao động Quốc tế (ILO), hơn 70% các vụ tai nạn lao động thương tâm bắt nguồn từ nguyên nhân chủ quan của con người, cụ thể là việc không tuân thủ nghiêm ngặt các quy định về sử dụng trang thiết bị bảo hộ cá nhân (Personal Protective Equipment - PPE). Điển hình như: không đội mũ cứng bảo hộ dẫn đến chấn thương sọ não do vật thể rơi từ trên cao; không mặc áo phản quang khiến người vận hành xe cơ giới, xe nâng không phát hiện kịp thời gây tai nạn va chạm; không mang găng tay và ủng bảo hộ dẫn đến các chấn thương dập nát bàn chân, bỏng hóa chất hoặc điện giật."))
    record_p(add_body_p(doc, 
        "Phương thức giám sát truyền thống hiện nay vẫn dựa hoàn toàn vào đội ngũ cán bộ an toàn (Safety Officer) trực tiếp tuần tra tại hiện trường. Tuy nhiên, phương pháp này bộc lộ những nhược điểm chí mạng: diện tích công trường thường trải rộng hàng chục nghìn mét vuông, nhiều góc khuất và tầng cao phức tạp, nhân lực tuần tra mỏng nên không thể bao quát liên tục 24/7. Hơn nữa, sự tập trung của con người sẽ suy giảm dần theo thời gian làm việc, dẫn đến việc bỏ sót các vi phạm tiềm ẩn nguy cơ cao. Do đó, việc ứng dụng Trí tuệ nhân tạo (AI) và Thị giác máy tính (Computer Vision) để tự động hóa quy trình giám sát, phát hiện vi phạm và gửi cảnh báo tức thời là một giải pháp mang tính đột phá và có giá trị thực tiễn vô cùng to lớn."))

    record_p(add_h3(doc, "Mục tiêu nghiên cứu"))
    record_p(add_body_p(doc, "Để giải quyết thấu đáo các bài toán trên, đề tài xác định 7 mục tiêu kỹ thuật cụ thể cần đạt được:"))
    record_p(add_bullet_p(doc, "Nghiên cứu, huấn luyện và tối ưu hóa mô hình học sâu tiên tiến nhất YOLO11s trên tập dữ liệu đặc thù công trường, đạt độ chính xác mAP50 trên 90% đối với 10 lớp trang bị bảo hộ."))
    record_p(add_bullet_p(doc, "Tích hợp thuật toán theo dõi đa đối tượng ByteTrack kết hợp bộ lọc Kalman, cho phép gán mã định danh duy nhất (Track ID) cho từng công nhân và theo dõi liên tục qua chuỗi khung hình."))
    record_p(add_bullet_p(doc, "Xây dựng cơ chế Khử trùng lặp cảnh báo (Deduplication Engine) và bộ đếm thời gian Cooldown 5 giây, giải quyết triệt để vấn đề bão cảnh báo (Alert Fatigue) khi công nhân đứng cố định."))
    record_p(add_bullet_p(doc, "Phát triển hệ thống Backend hiệu năng cao bằng FastAPI, hỗ trợ xử lý đa luồng tách biệt giữa luồng giải mã video và luồng suy luận AI, truyền phát luồng video nén qua WebSocket với độ trễ cực thấp dưới 50ms."))
    record_p(add_bullet_p(doc, "Thiết kế giao diện Dashboard giám sát Dark Mode chuyên nghiệp bằng React và Vite, hiển thị luồng stream kèm hộp bao nhận diện, bảng checklist trang bị và biểu đồ thống kê KPI thời gian thực."))
    record_p(add_bullet_p(doc, "Tích hợp kênh cảnh báo tức thời đa nền tảng qua Telegram Bot API và Webhook HTTP, gửi hình ảnh bằng chứng snapshot kèm nội dung chi tiết tới cán bộ an toàn trong thời gian dưới 1 giây."))
    record_p(add_bullet_p(doc, "Đóng gói toàn bộ hệ thống bằng Docker và Docker Compose, sẵn sàng triển khai trên các thiết bị biên (Edge Device) cũng như máy chủ đám mây hỗ trợ GPU."))

    record_p(add_h3(doc, "Yêu cầu chi tiết của hệ thống"))
    record_p(add_body_p(doc, "Hệ thống AI Safety Monitor được thiết kế đáp ứng chặt chẽ các yêu cầu nghiệp vụ khắt khe trong môi trường công nghiệp:"))
    record_p(add_body_p(doc, "1. Yêu cầu chức năng (Functional Requirements): Hệ thống phải đáp ứng 12 nhóm chức năng chính bao gồm: Tiếp nhận đa nguồn video (Webcam, RTSP, Video File, Mock Stream); Tự động nhận diện 10 lớp PPE an toàn và không an toàn; Theo dõi đối tượng và gán Track ID; Khử trùng lặp sự kiện vi phạm; Tự động chụp và lưu trữ ảnh snapshot bằng chứng kèm đóng dấu mốc thời gian; Phát cảnh báo tức thời qua Telegram Bot và Webhook; Tra cứu và lọc lịch sử vi phạm theo thời gian, vị trí và loại lỗi; Xác nhận và cập nhật trạng thái xử lý sự cố; Xuất báo cáo nghiệm thu Excel 3 sheet chuyên nghiệp và CSV; Cấu hình linh hoạt quy tắc kiểm tra theo từng phân xưởng; Quản lý tài khoản và phân quyền người dùng theo vai trò RBAC; Quản lý và chuyển đổi luồng camera linh hoạt."))
    record_p(add_body_p(doc, "2. Yêu cầu phi chức năng (Non-Functional Requirements): Tốc độ xử lý video tối thiểu đạt 30 FPS trên máy chủ có card đồ họa GPU NVIDIA và 10-15 FPS trên CPU thông dụng; Độ trễ truyền phát khung hình qua giao thức mạng WebSocket không vượt quá 50ms; Thời gian phát tán thông báo cảnh báo qua Telegram Bot không quá 1 giây kể từ lúc phát hiện vi phạm; Đảm bảo độ sẵn sàng cao (High Availability) thông qua cơ chế Fallback In-Memory Cache tự động lưu tạm sự kiện khi mất kết nối CSDL PostgreSQL; Giao diện người dùng tối ưu hóa độ tương phản cao Dark Mode, dễ quan sát trong môi trường ánh sáng công trường; Khả năng bảo mật thông tin và phân quyền chặt chẽ giữa Quản trị viên và Cán bộ An toàn."))

    # 1.2 Công nghệ sử dụng
    record_p(add_h2(doc, "Công nghệ và kỹ thuật cốt lõi"))
    record_p(add_h3(doc, "Mô hình thị giác máy tính YOLO11"))
    record_p(add_body_p(doc, 
        "YOLO11 (You Only Look Once phiên bản 11, phát hành tháng 9 năm 2024 bởi Ultralytics) là thế hệ mạng nơ-ron tích chập phát hiện đối tượng thời gian thực hiện đại nhất hiện nay. So với các phiên bản tiền nhiệm như YOLOv8 và YOLOv10, YOLO11 mang lại những cải tiến vượt trội về cả độ chính xác (mAP) lẫn tốc độ suy luận (Inference Latency) nhờ việc tái thiết kế hoàn toàn kiến trúc Backbone và Neck."))
    record_p(add_body_p(doc, 
        "Kiến trúc YOLO11 tích hợp các khối C3k2 (Cross Stage Partial with 2 kernel configurations) giúp tăng tốc độ trích xuất đặc trưng đa tầng và giảm thiểu tham số tính toán. Đặc biệt, khối C2PSA (Convolutional Block Attention Module with Spatial Attention) được đưa vào phần Neck của mạng nhằm tăng cường khả năng chú ý không gian, giúp mô hình tập trung nhận diện chuẩn xác các chi tiết nhỏ hoặc bị che khuất một phần như quai mũ bảo hiểm, viền găng tay hoặc giày bảo hộ trong điều kiện ánh sáng công trường thay đổi phức tạp."))
    record_p(add_body_p(doc, 
        "Hệ thống huấn luyện mô hình YOLO11s trên tập dữ liệu chuẩn hóa gồm 10 lớp nhãn an toàn, phân tách rõ ràng giữa trạng thái tuân thủ (Safe) và vi phạm (Unsafe): Hardhat, NO-Hardhat, Safety Vest, NO-Safety Vest, Gloves, NO-Gloves, Boots, NO-Boots, Person, Safety Cone. Mạng sử dụng cơ chế Anchor-free kết hợp hàm mất mát CIoU (Complete IoU) và DFL (Distribution Focal Loss), đem lại khả năng hội tụ nhanh và tối ưu hóa vị trí hộp bao phát hiện."))

    # Chèn ảnh minh họa nhận diện thực tế
    img_sample = "runs/predict_results_150/00011_jpg.rf.f0172773f4f585fab51e32c2fdb6c189.jpg"
    if os.path.exists(img_sample):
        p_img, p_cap = add_figure(doc, img_sample, "Kết quả nhận diện trang bị bảo hộ lao động thực tế bằng mô hình YOLO11s", width=Inches(5.6))
        record_p(p_img)
        record_p(p_cap)

    record_p(add_h3(doc, "Thuật toán theo dõi đa đối tượng ByteTrack"))
    record_p(add_body_p(doc, 
        "Nhận diện đối tượng thuần túy trên từng khung hình độc lập không thể giải quyết trọn vẹn bài toán giám sát video vì không biết đối tượng ở khung hình hiện tại có phải là người ở khung hình trước hay không. Để giải quyết vấn đề này, hệ thống tích hợp thuật toán theo dõi đa đối tượng ByteTrack (Yifu Zhang et al.)."))
    record_p(add_body_p(doc, 
        "Điểm đột phá của ByteTrack nằm ở phương pháp liên kết dữ liệu theo hai giai đoạn (Two-stage Association): hầu hết các thuật toán theo dõi trước đây như SORT hay DeepSORT đều loại bỏ các hộp bao có điểm tin cậy thấp (Low-confidence boxes), dẫn đến việc mất dấu đối tượng khi công nhân bị che khuất hoặc bị mờ do chuyển động nhanh. Ngược lại, ByteTrack giữ lại toàn bộ các phát hiện và thực hiện liên kết lần 1 với các hộp bao ngưỡng cao, sau đó tiếp tục liên kết lần 2 giữa các vết theo dõi chưa khớp với các hộp bao ngưỡng thấp. Kết hợp cùng bộ lọc Kalman (Kalman Filter) để dự đoán vận tốc và vị trí 2D, ByteTrack giúp hệ thống duy trì mã định danh Track ID ổn định, chính xác ngay cả khi công nhân di chuyển qua lại trong vùng công trường đông đúc."))

    record_p(add_h3(doc, "Cơ chế Khử trùng lặp Cảnh báo (Spatial-Temporal Deduplication)"))
    record_p(add_body_p(doc, 
        "Một trong những thách thức lớn nhất khi đưa hệ thống thị giác AI vào vận hành thực tế là hiện tượng \"Bão cảnh báo\" (Alert Fatigue). Ở tốc độ quay chuẩn 30 khung hình/giây, nếu một công nhân không đội mũ bảo hiểm đứng làm việc cố định trong 10 giây, mô hình AI sẽ phát hiện 300 lần vi phạm. Nếu không có cơ chế lọc trùng, hệ thống sẽ gửi 300 tin nhắn cảnh báo và chụp 300 bức ảnh giống hệt nhau, gây nghẽn mạng, quá tải CSDL và làm cán bộ an toàn bị kiệt sức."))
    record_p(add_body_p(doc, 
        "Để xử lý triệt để vấn đề này, tác giả đã thiết kế module Khử trùng lặp (Deduplication Engine) kết hợp thông tin không gian và thời gian. Khi phát hiện một vi phạm mới gắn với Track ID cụ thể, hệ thống sẽ kiểm tra bộ nhớ đệm Cooldown: nếu Track ID này chưa từng vi phạm hoặc vi phạm trước đó đã vượt quá khoảng thời gian Cooldown (mặc định 5000ms), hệ thống mới xác nhận đây là sự kiện vi phạm hợp lệ, kích hoạt chụp ảnh Snapshot và điều phối cảnh báo. Ngược lại, trong các khung hình tiếp theo nằm trong khoảng thời gian Cooldown, hệ thống chỉ vẽ hộp bao cảnh báo trực tiếp trên luồng stream mà hoàn toàn không lưu thêm bản ghi trùng lặp vào CSDL hay bắn thêm tin nhắn cảnh báo."))

    record_p(add_h3(doc, "Khung ứng dụng Web Backend FastAPI & WebSocket"))
    record_p(add_body_p(doc, 
        "Backend của hệ thống được xây dựng trên nền tảng FastAPI - web framework hiện đại, hiệu năng cực cao của Python dựa trên Starlette và Pydantic. Nhờ tận dụng triệt để cơ chế bất đồng bộ AsyncIO trên máy chủ ASGI Uvicorn, FastAPI cho phép xử lý hàng nghìn kết nối đồng thời với mức tiêu thụ tài nguyên tối thiểu."))
    record_p(add_body_p(doc, 
        "Hệ thống áp dụng kiến trúc đa luồng tách biệt (Multi-threaded Pipeline): một luồng CameraGrabber chuyên trách việc đọc và giải mã luồng video RTSP/Webcam với tốc độ cao; luồng AIInferenceWorker lấy khung hình từ hàng đợi bộ nhớ dùng chung, nạp vào GPU thực thi suy luận YOLO11s và ByteTrack; cuối cùng, luồng WebSocketBroadcaster nén khung hình sau xử lý thành chuỗi JPEG Base64 và truyền phát trực tiếp tới Dashboard của người dùng qua giao thức WebSocket hai chiều với độ trễ cực thấp dưới 50ms."))

    record_p(add_h3(doc, "Hệ quản trị CSDL PostgreSQL & Cơ chế In-Memory Fallback Cache"))
    record_p(add_body_p(doc, 
        "Dữ liệu của hệ thống được lưu trữ bền vững trên hệ quản trị cơ sở dữ liệu quan hệ mã nguồn mở PostgreSQL. CSDL chịu trách nhiệm quản lý danh mục quy tắc an toàn (safety_rules), danh sách camera (camera_sources), lịch sử các sự kiện vi phạm (violations) và vết kiểm toán hệ thống (audit_logs)."))
    record_p(add_body_p(doc, 
        "Đặc biệt, tại môi trường công trường xây dựng, kết nối mạng Internet và đường truyền tới CSDL thường xuyên gặp tình trạng chập chờn, mất kết nối cục bộ. Để đảm bảo hệ thống không bị sập hay mất mát dữ liệu, tác giả đã phát triển cơ chế High Availability (HA) với bộ nhớ đệm In-Memory Fallback Cache. Khi phát hiện kết nối PostgreSQL bị gián đoạn, hệ thống tự động chuyển sang ghi nhận vi phạm vào hàng đợi Circular Buffer trong RAM máy chủ. Khi kết nối CSDL được khôi phục, một tiến trình chạy ngầm (Background Worker) sẽ tự động đồng bộ toàn bộ dữ liệu tạm thời vào PostgreSQL một cách an toàn và toàn vẹn."))

    record_p(add_h3(doc, "Hệ thống Thông báo Cảnh báo Tức thời (Telegram Bot API & Webhook)"))
    record_p(add_body_p(doc, 
        "Hệ thống tích hợp module cảnh báo tức thời qua Telegram Bot API. Khi có sự cố vi phạm an toàn xảy ra, module Notifier sẽ thực hiện một yêu cầu HTTP POST bất đồng bộ tới Telegram Gateway. Tin nhắn được định dạng Markdown chuyên nghiệp hiển thị rõ: Tiêu đề cảnh báo khẩn cấp, Mã định danh công nhân, Loại vi phạm (ví dụ: Không đội mũ bảo hiểm), Mốc thời gian chính xác, Tên camera/khu vực vi phạm, kèm theo tệp ảnh Snapshot chụp trực tiếp hiện trường vi phạm có vẽ hộp bao nổi bật màu đỏ. Ngoài ra, hệ thống hỗ trợ cấu hình Webhook HTTP mở rộng, cho phép gửi payload JSON tới các hệ thống quản trị doanh nghiệp (BMS/ERP) bên thứ ba."))

    record_p(add_h3(doc, "Nền tảng Đóng gói & Triển khai Docker"))
    record_p(add_body_p(doc, 
        "Toàn bộ hệ thống AI Safety Monitor được đóng gói hoàn chỉnh bằng Docker và điều phối qua Docker Compose. Kiến trúc container hóa bao gồm 4 dịch vụ độc lập: Container ai_safety_backend (chạy Python 3.11, CUDA, PyTorch, FastAPI), Container ai_safety_frontend (chạy Node.js / Nginx phục vụ ứng dụng React Vite), Container ai_safety_db (PostgreSQL 15) và Container ai_safety_redis. Cấu hình Dockerfile được tối ưu hóa Multi-stage build và hỗ trợ NVIDIA Container Toolkit, giúp hệ thống dễ dàng triển khai trên mọi môi trường từ máy tính cá nhân, máy chủ biên tại công trường cho đến các cụm máy chủ đám mây mạnh mẽ."))

    # -------------------------------------------------------------
    # BẮT ĐẦU CHƯƠNG 2
    # -------------------------------------------------------------
    p_ch2 = doc.add_paragraph(style='1')
    r_br2 = p_ch2.add_run()
    r_br2.add_break(docx.enum.text.WD_BREAK.PAGE)
    p_ch2.add_run("PHÂN TÍCH VÀ THIẾT KẾ HỆ THỐNG")
    record_p(p_ch2)

    record_p(add_h2(doc, "Sơ đồ Use Case và Mô hình hóa Tác nhân"))
    record_p(add_h3(doc, "Xác định các Tác nhân trong hệ thống"))
    record_p(add_body_p(doc, 
        "Qua quá trình khảo sát thực tế quy trình nghiệp vụ giám sát an toàn tại công trường, hệ thống xác định 3 tác nhân chính tham gia tương tác và vận hành hệ thống:"))

    # Bảng 2.1: Tác nhân
    tbl1_headers = ["Tác nhân (Actor)", "Loại tác nhân", "Vai trò và Trách nhiệm chính trong Hệ thống"]
    tbl1_data = meta_tables[0][1:]  # rows without original header
    p_cap, tbl, p_sp = add_table_with_caption(doc, "Mô tả chi tiết các tác nhân trong hệ thống", tbl1_headers, tbl1_data, [Inches(1.8), Inches(1.4), Inches(3.0)])
    record_p(p_cap)
    record_tbl(tbl)
    record_p(p_sp)

    record_p(add_h3(doc, "Sơ đồ Use Case tổng thể hệ thống"))
    record_p(add_body_p(doc, 
        "Sơ đồ Use Case tổng thể thể hiện mối quan hệ tương tác giữa 3 tác nhân (Cán bộ An toàn, Quản trị viên, AI Engine Worker) và 12 chức năng nghiệp vụ cốt lõi được phân nhóm thành 5 phân hệ chuyên trách."))

    # Chèn hình usecase_diagram.png
    if os.path.exists("usecase_diagram.png"):
        p_img, p_cap = add_figure(doc, "usecase_diagram.png", "Sơ đồ Use Case Tổng thể Hệ thống Giám sát An toàn Lao động", width=Inches(6.2))
        record_p(p_img)
        record_p(p_cap)

    record_p(add_h3(doc, "Danh mục 12 Use Case cốt lõi của hệ thống"))
    record_p(add_body_p(doc, "Toàn bộ các yêu cầu chức năng của hệ thống được chuẩn hóa thành 12 Use Case phân bổ theo 5 phân hệ:"))

    # Bảng 2.2: Danh mục 12 Use Case
    tbl2_headers = ["Mã UC", "Tên Use Case", "Phân hệ Nghiệp vụ", "Tác nhân chính"]
    tbl2_data = meta_tables[1][1:]
    p_cap, tbl, p_sp = add_table_with_caption(doc, "Danh mục 12 Use Case cốt lõi thuộc 5 phân hệ chuyên trách", tbl2_headers, tbl2_data, [Inches(1.1), Inches(2.3), Inches(1.8), Inches(1.0)])
    record_p(p_cap)
    record_tbl(tbl)
    record_p(p_sp)

    record_p(add_h3(doc, "Ma trận phân quyền Tác nhân - Use Case"))
    record_p(add_body_p(doc, 
        "Ma trận phân quyền mô tả chi tiết quyền hạn tác động của từng tác nhân lên các Use Case trong hệ thống (Ký hiệu: C - Khởi tạo, R - Xem/Theo dõi, U - Cập nhật/Xử lý, D - Xóa, X - Tiến trình chạy ngầm tự động):"))

    # Bảng 2.3: Ma trận phân quyền
    tbl3_headers = ["Mã UC", "Cán bộ An toàn (Safety Officer)", "Quản trị viên (System Admin)", "AI Engine Worker"]
    tbl3_data = meta_tables[2][1:]
    p_cap, tbl, p_sp = add_table_with_caption(doc, "Ma trận phân quyền Tác nhân - Use Case trong hệ thống", tbl3_headers, tbl3_data, [Inches(1.2), Inches(1.8), Inches(1.8), Inches(1.4)],
                                              align_cols={1: WD_ALIGN_PARAGRAPH.CENTER, 2: WD_ALIGN_PARAGRAPH.CENTER, 3: WD_ALIGN_PARAGRAPH.CENTER})
    record_p(p_cap)
    record_tbl(tbl)
    record_p(p_sp)

    record_p(add_h3(doc, "Đặc tả chi tiết các Use Case trọng tâm"))
    record_p(add_body_p(doc, 
        "Dưới đây là các bảng đặc tả chi tiết cho 10 Use Case trọng tâm của hệ thống theo định dạng chuẩn công nghiệp IEEE/RUP, bao gồm: Mã định danh, Tác nhân, Mục tiêu, Tiền điều kiện, Hậu điều kiện, Luồng sự kiện chính, Luồng thay thế, Luồng ngoại lệ và Yêu cầu phi chức năng."))

    # 10 Bảng đặc tả Use Case (UC-01 đến UC-10)
    uc_titles = [
        "Đặc tả Use Case UC-01: Giám sát Luồng Video Thời gian thực (Live CCTV Stream)",
        "Đặc tả Use Case UC-02: Xem Checklist & Chỉ số KPI An toàn Tức thời",
        "Đặc tả Use Case UC-03: Tiếp nhận và Xử lý Cảnh báo Đa kênh Thời gian thực",
        "Đặc tả Use Case UC-04: Tra cứu và Lọc Lịch sử Vi phạm An toàn",
        "Đặc tả Use Case UC-05: Xem Ảnh Snapshot Bằng chứng Chất lượng cao",
        "Đặc tả Use Case UC-06: Xác nhận và Cập nhật Trạng thái Xử lý Vi phạm",
        "Đặc tả Use Case UC-07: Trích xuất & Xuất Báo cáo Thống kê An toàn (Excel / CSV)",
        "Đặc tả Use Case UC-08: Cấu hình Quy tắc Kiểm tra PPE theo Phân xưởng",
        "Đặc tả Use Case UC-09: Cấu hình Kênh Cảnh báo Telegram Bot & Cooldown",
        "Đặc tả Use Case UC-10: Quản lý Nguồn Camera & Chuyển đổi Luồng Video"
    ]

    for idx in range(10):
        spec_data = uc_tables[idx][1:]  # rows without header
        p_cap, tbl, p_sp = add_spec_table_with_caption(doc, uc_titles[idx], spec_data)
        record_p(p_cap)
        record_tbl(tbl)
        record_p(p_sp)

    # 2.2 Thiết kế Kiến trúc và Sơ đồ Luồng Dữ liệu
    record_p(add_h2(doc, "Thiết kế Kiến trúc Hệ thống và Sơ đồ Luồng Dữ liệu (DFD)"))
    record_p(add_h3(doc, "Sơ đồ Kiến trúc Phân tầng Doanh nghiệp"))
    record_p(add_body_p(doc, 
        "Hệ thống AI Safety Monitor được thiết kế theo kiến trúc phân tầng doanh nghiệp (Enterprise Layered Architecture) chuẩn mực, phân tách rõ ràng trách nhiệm giữa tầng thu nhận dữ liệu, tầng suy luận AI, tầng logic nghiệp vụ, tầng lưu trữ và tầng hiển thị tương tác người dùng."))

    # Chèn hình architecture_diagram.png
    if os.path.exists("architecture_diagram.png"):
        p_img, p_cap = add_figure(doc, "architecture_diagram.png", "Sơ đồ Kiến trúc Tổng thể Phân tầng của Hệ thống AI Safety Monitor", width=Inches(6.2))
        record_p(p_img)
        record_p(p_cap)

    record_p(add_body_p(doc, "Kiến trúc hệ thống bao gồm 5 phân tầng kỹ thuật liên kết chặt chẽ:"))
    record_p(add_bullet_p(doc, "Tầng 1 - Nguồn Dữ liệu (Input & Capture Layer): Hỗ trợ đa dạng nguồn cấp video đầu vào bao gồm Webcam tích hợp/USB, Camera IP công trường (chuẩn RTSP H.264/H.265), tệp video kiểm thử (.mp4) và bộ tạo luồng giả lập (Mock Stream) phục vụ môi trường không có camera vật lý."))
    record_p(add_bullet_p(doc, "Tầng 2 - Xử lý AI & Tracking (AI Inference Pipeline): Thu nhận khung hình thô từ OpenCV, tiền xử lý chuẩn hóa RGB Tensor (640x640), nạp vào mạng nơ-ron tích chập YOLO11s thực thi suy luận với tốc độ trung bình 10.3ms/frame và gán định danh đối tượng qua thuật toán ByteTrack."))
    record_p(add_bullet_p(doc, "Tầng 3 - Logic Nghiệp vụ & An toàn (Business Logic & Safety Engine): So khớp danh sách phát hiện với cấu hình quy tắc an toàn động. Nếu phát hiện vi phạm mới, bộ lọc không gian - thời gian sẽ kiểm tra bộ nhớ đệm Cooldown (5 giây), kích hoạt module chụp ảnh Snapshot và điều phối cảnh báo."))
    record_p(add_bullet_p(doc, "Tầng 4 - Dữ liệu & Lưu trữ Bền vững (Data Persistence & Services): Lưu trữ nhật ký sự kiện vi phạm vào CSDL PostgreSQL (kèm cơ chế Fallback In-Memory Cache tự động khi mất kết nối CSDL), lưu trữ tệp ảnh bằng chứng vào thư mục phân cấp ngày tháng (/data/violations/YYYY-MM-DD) và tạo file Excel (.xlsx 3 sheet) bằng OpenPyXL."))
    record_p(add_bullet_p(doc, "Tầng 5 - Truyền thông & Giao diện (Presentation & Integration): Truyền phát luồng video nén qua WebSocket (FastAPI) độ trễ dưới 50ms, cung cấp RESTful API và giao diện Dashboard giám sát Dark Mode chuyên nghiệp (React + Vite)."))

    record_p(add_h3(doc, "Sơ đồ Luồng Dữ liệu Cấp 1 (DFD Cấp 1)"))
    record_p(add_body_p(doc, 
        "Sơ đồ luồng dữ liệu DFD Cấp 1 mô tả chi tiết dòng dịch chuyển của thông tin và khung hình từ lúc camera ghi nhận hình ảnh cho đến khi kết quả được phân tích, lưu trữ và phản hồi tới người dùng."))

    # Chèn hình data_flow_diagram.png
    if os.path.exists("data_flow_diagram.png"):
        p_img, p_cap = add_figure(doc, "data_flow_diagram.png", "Sơ đồ Luồng Dữ liệu (DFD Cấp 1) Hệ thống Giám sát An toàn Lao động", width=Inches(6.2))
        record_p(p_img)
        record_p(p_cap)

    record_p(add_body_p(doc, "Quy trình luân chuyển dữ liệu được điều phối qua 6 tiến trình cốt lõi:"))
    record_p(add_bullet_p(doc, "Tiến trình 1.0 (Thu nhận & Giải mã Video): Camera gửi chuỗi khung hình thô (Raw Frames) tới Tiến trình 1.0 để giải mã thành mảng ma trận điểm ảnh BGR."))
    record_p(add_bullet_p(doc, "Tiến trình 2.0 (Suy luận YOLO11s & ByteTrack): Khung hình được chuyển đổi không gian màu RGB, chuẩn hóa kích thước 640x640 và nạp vào mô hình YOLO11s. Kết quả suy luận (Bounding Boxes, Classes, Scores) được ByteTrack gán Track ID liên tục."))
    record_p(add_bullet_p(doc, "Tiến trình 3.0 (Đánh giá Quy tắc & Khử trùng lặp): So sánh các vi phạm phát hiện với cấu hình quy tắc an toàn đang kích hoạt. Thuật toán kiểm tra lịch sử theo dõi đối tượng để loại bỏ các vi phạm trùng lặp từ cùng một công nhân."))
    record_p(add_bullet_p(doc, "Tiến trình 4.0 (Lưu Snapshot & Ghi CSDL): Cắt khung hình chứa vi phạm, vẽ hộp giới hạn và đóng dấu mốc thời gian, lưu tệp ảnh JPEG vào Kho lưu trữ D1 và chèn bản ghi vi phạm vào CSDL D2."))
    record_p(add_bullet_p(doc, "Tiến trình 5.0 (Phát Cảnh báo Đa kênh): Kích hoạt tác vụ bất đồng bộ gửi cảnh báo qua Telegram Bot API và phát tín hiệu cảnh báo thị giác / âm thanh lên giao diện web của Cán bộ An toàn."))
    record_p(add_bullet_p(doc, "Tiến trình 6.0 (Xuất Báo cáo Excel / CSV): Tiếp nhận yêu cầu từ Cán bộ An toàn / Quản trị viên, truy vấn CSDL D2 và biên dịch thành tệp bảng tính Excel đa sheet hoặc CSV."))

    # 2.3 Sơ đồ Hoạt động
    record_p(add_h2(doc, "Sơ đồ Hoạt động (Activity Diagrams)"))
    record_p(add_h3(doc, "Sơ đồ Hoạt động Giám sát, Khử trùng lặp và Điều phối Cảnh báo Tức thời"))
    record_p(add_body_p(doc, 
        "Sơ đồ hoạt động dưới đây mô tả chi tiết tiến trình vận hành tự động của hệ thống từ lúc thu nhận khung hình đến khi đánh giá điều kiện cảnh báo qua 3 làn bơi (Swimlanes) chuyên trách:"))

    # Chèn hình activity_diagram.png
    if os.path.exists("activity_diagram.png"):
        p_img, p_cap = add_figure(doc, "activity_diagram.png", "Sơ đồ Hoạt động Giám sát Luồng Video, Khử trùng lặp và Điều phối Cảnh báo", width=Inches(6.0))
        record_p(p_img)
        record_p(p_cap)

    record_p(add_body_p(doc, "Quy trình hoạt động được phân tách qua 3 phân làn bơi rõ ràng:"))
    record_p(add_bullet_p(doc, "Làn bơi 1 - Thu nhận & AI Pipeline: Tiếp nhận khung hình từ camera, thực hiện tiền xử lý Tensor 640x640, suy luận mạng YOLO11s để định vị 10 lớp PPE và áp dụng thuật toán ByteTrack gán mã Track ID duy nhất."))
    record_p(add_bullet_p(doc, "Làn bơi 2 - Logic Nghiệp vụ & Khử trùng lặp: Đánh giá danh sách vật thể phát hiện với các quy tắc an toàn (Mũ, Áo, Găng, Ủng). Nếu phát hiện vi phạm, hệ thống kiểm tra bộ nhớ đệm Cooldown: nếu đang trong thời gian Cooldown 5s, bỏ qua cảnh báo; nếu là vi phạm mới, trích xuất khung hình và chuyển giao cho làn bơi lưu trữ."))
    record_p(add_bullet_p(doc, "Làn bơi 3 - Lưu trữ & Phát tán Cảnh báo: Đóng dấu mốc thời gian và lưu ảnh JPEG vào thư mục ngày tháng, chèn bản ghi vào PostgreSQL, đồng thời kích hoạt tác vụ bất đồng bộ gửi cảnh báo Telegram Bot và phát tín hiệu âm thanh trên Dashboard."))

    # 2.4 Sơ đồ Tuần tự
    record_p(add_h2(doc, "Sơ đồ Tuần tự (Sequence Diagrams)"))
    record_p(add_h3(doc, "Sơ đồ Tuần tự Tương tác Giám sát Video, Phát hiện Vi phạm và Cảnh báo Tức thời"))
    record_p(add_body_p(doc, 
        "Sơ đồ tuần tự mô tả chi tiết chuỗi thông điệp trao đổi theo thời gian giữa các đối tượng trong hệ thống: Cán bộ An toàn, Giao diện React Dashboard, Máy chủ FastAPI Backend, Tiến trình AI Worker (YOLO11s + ByteTrack), Cơ sở dữ liệu PostgreSQL và Dịch vụ Telegram Bot API:"))

    # Chèn hình sequence_diagram.png
    if os.path.exists("sequence_diagram.png"):
        p_img, p_cap = add_figure(doc, "sequence_diagram.png", "Sơ đồ Tuần tự Xử lý Khung hình, Phát hiện Vi phạm và Cảnh báo Tức thời", width=Inches(6.2))
        record_p(p_img)
        record_p(p_cap)

    record_p(add_body_p(doc, "Trình tự 13 bước trao đổi thông điệp trong luồng tuần tự:"))
    record_p(add_bullet_p(doc, "Bước 1 - 2: Cán bộ an toàn mở Dashboard, trình duyệt thiết lập kết nối WebSocket tới endpoint ws://localhost:8000/ws/live trên FastAPI Backend."))
    record_p(add_bullet_p(doc, "Bước 3 - 4: FastAPI kích hoạt tiến trình AI Worker thu nhận khung hình camera, thực thi suy luận YOLO11s và thuật toán ByteTrack gán Track ID."))
    record_p(add_bullet_p(doc, "Bước 5 - 6: AI Worker trả khung hình đã vẽ hộp bao và metadata danh sách phát hiện về FastAPI, máy chủ đóng gói nén Base64 truyền tức thời qua WebSocket lên Dashboard."))
    record_p(add_bullet_p(doc, "Bước 7 - 9: Khi phát hiện vi phạm mới vượt qua bộ lọc Cooldown 5s, AI Worker gửi tín hiệu ghi nhận, FastAPI thực thi câu lệnh INSERT bản ghi vi phạm vào PostgreSQL và nhận lại ID vi phạm."))
    record_p(add_bullet_p(doc, "Bước 10 - 11: FastAPI gửi yêu cầu HTTPS POST /sendPhoto kèm ảnh snapshot và thông điệp Markdown tới Telegram Bot API, ứng dụng Telegram trên điện thoại của cán bộ an toàn rung chuông báo động."))
    record_p(add_bullet_p(doc, "Bước 12 - 13: FastAPI đồng thời bắn sự kiện new_violation qua WebSocket, Dashboard nhấp nháy viền đỏ cảnh báo và phát âm thanh còi hú báo động tại phòng điều hành."))

    # -------------------------------------------------------------
    # 6. CHÈN TẤT CẢ CÁC PHẦN TỬ MỚI VÀO TRƯỚC CHƯƠNG 3
    # -------------------------------------------------------------
    print(f"Inserting {len(new_elements)} new elements before Chapter 3 heading...")
    for elem in new_elements:
        ch3_elem.addprevious(elem)

    # -------------------------------------------------------------
    # 7. LƯU TÀI LIỆU
    # -------------------------------------------------------------
    print(f"Saving updated document to {DOCX_PATH}...")
    doc.save(DOCX_PATH)
    print("Document saved successfully!")

if __name__ == "__main__":
    main()
