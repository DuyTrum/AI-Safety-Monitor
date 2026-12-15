"""Text & Typography Utility Functions for OpenCV Rendering.

Cung cấp các hàm chuẩn hóa chuỗi, loại bỏ dấu tiếng Việt và các ký tự đặc biệt
trước khi truyền vào cv2.putText() để tránh lỗi font hiển thị dấu chấm hỏi '???'.
"""

import re
import unicodedata


def strip_accents(text: str) -> str:
    """Chuyển đổi tiếng Việt có dấu và emoji thành ký tự ASCII thuần cho OpenCV cv2.putText.

    Tránh tuyệt đối lỗi hiển thị dấu chấm hỏi '???' do font Hershey của OpenCV không hỗ trợ Unicode.

    Args:
        text: Chuỗi văn bản đầu vào.

    Returns:
        str: Chuỗi văn bản ASCII thuần an toàn cho OpenCV.
    """
    if not text:
        return ""

    # Chuyển các ký tự có dấu phổ biến
    text = text.replace("đ", "d").replace("Đ", "D")

    # Tách dấu tổ hợp (Combining Diacritical Marks)
    nfkd = unicodedata.normalize("NFKD", text)
    ascii_text = "".join(c for c in nfkd if not unicodedata.combining(c))

    # Loại bỏ các emoji và ký tự ngoài dải ASCII in được (32 - 126)
    clean_text = "".join(c if 32 <= ord(c) <= 126 else " " for c in ascii_text)

    # Rút gọn khoảng trắng thừa
    clean_text = re.sub(r"\s+", " ", clean_text).strip()
    return clean_text


VIOLATION_VIETNAMESE_LABELS: dict[str, str] = {
    "no-helmet": "Không đội mũ bảo hộ",
    "no-vest": "Không mặc áo phản quang",
    "no-boots": "Không đi ủng bảo hộ",
    "no-gloves": "Không đeo găng tay bảo hộ",
    "no-goggles": "Không đeo kính bảo hộ",
    "fall_detected": "Phát hiện té ngã / Bất động",
    "zone_intrusion": "Xâm nhập vùng nguy hiểm / Hố móng",
    "on_scaffold_no_harness": "Trên giàn giáo không đeo dây an toàn",
    "on_scaffold_unhooked": "Dây an toàn chưa móc chốt neo",
    "tool_drop_hazard": "Nguy cơ rơi dụng cụ từ trên cao",
    "fire_smoke_detected": "Phát hiện khói / lửa / tia lửa hàn",
    "zone_overcrowding": "Quá tải quân số trong vùng hạn chế",
    "phone_usage_hazard": "Sử dụng điện thoại trong vùng nguy hiểm",
}


def get_violation_vietnamese_label(violation_type: str) -> str:
    """Chuẩn hóa mã vi phạm thành tên tiếng Việt chuẩn mực cho nhật ký, cảnh báo và báo cáo.

    Args:
        violation_type: Chuỗi mã vi phạm kỹ thuật (vd: 'no-helmet', 'fall_detected', 'relation_imminent_collision_with_(ttc_1.4s)').

    Returns:
        str: Tiêu đề vi phạm bằng tiếng Việt đầy đủ và chuyên nghiệp.
    """
    if not violation_type:
        return "Sự cố không xác định"

    v_str = str(violation_type).strip()

    if v_str in VIOLATION_VIETNAMESE_LABELS:
        return VIOLATION_VIETNAMESE_LABELS[v_str]

    # 3. Nhóm quan hệ ngữ nghĩa thị giác & tương tác máy móc (Scene Graph & Relation Reasoning)
    if v_str.startswith("relation_"):
        rel = v_str[len("relation_"):].lower()

        # 3.1. Va chạm khẩn cấp có thời gian va chạm TTC
        ttc_match = re.search(r"ttc[_\s]*([0-9.]+s?)", rel)
        if "collision" in rel or "imminent" in rel:
            if ttc_match:
                sec = ttc_match.group(1)
                if not sec.endswith("s"):
                    sec = f"{sec}s"
                return f"Nguy cơ va chạm khẩn cấp (TTC {sec})"
            return "Nguy cơ va chạm phương tiện cơ giới"

        # 3.2. Điểm mù và luồng di chuyển
        if "blind_spot" in rel:
            return "Đứng trong điểm mù phương tiện"
        if "path_of" in rel:
            return "Cắt ngang đường di chuyển của xe"

        # 3.3. Vùng nguy hiểm & máy móc đang vận hành
        if "danger_zone" in rel or "approaching" in rel:
            return "Tiếp cận vùng nguy hiểm máy móc"

        # 3.4. Dưới tải trọng treo
        if "underneath" in rel or "working_underneath" in rel:
            return "Làm việc dưới vật nâng / tải treo"

        # 3.5. Giàn giáo & dây đai an toàn
        if "unhooked" in rel:
            return "Chưa chốt dây an toàn vào điểm neo"
        if "leaning" in rel:
            return "Nghiêng người nguy hiểm ngoài lan can"
        if "riding_on" in rel:
            return "Đu bám trái phép trên xe cơ giới"
        if "climbing" in rel:
            return "Leo trèo giàn giáo không an toàn"
        if "standing_on" in rel:
            return "Đang đứng thao tác trên giàn giáo"
        if "wearing" in rel:
            return "Đang mặc trang bị bảo hộ"

        # Fallback dịch ngữ cảnh nếu có
        clean_rel = rel.replace("_", " ")
        return f"Cảnh báo tương tác: {clean_rel}"

    return v_str.replace("_", " ")

