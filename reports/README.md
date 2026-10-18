# 📑 Thư Mục Báo Cáo & Tài Liệu Thiết Kế (Reports & Documentation)

Thư mục này chứa toàn bộ các tài liệu báo cáo học thuật, bản thuyết trình, đặc tả thiết kế hệ thống và sơ đồ minh họa độ phân giải cao phục vụ cho Đồ án Tốt nghiệp **AI Safety Monitor**.

---

## 📂 Danh Mục Tài Liệu Báo Cáo

| Tên Tệp | Định Dạng | Mô Tả Chi Tiết |
| :--- | :--- | :--- |
| `MSSV_Họ Và Tên_Báo cáo_Mau 2026.docx` | Word (.docx) | **Báo cáo Tốt nghiệp chính thức** theo đúng mẫu quy chuẩn của Trường ĐH Thủ Dầu Một (đã hoàn thiện Chương 1, Chương 2, cập nhật Mục lục và danh mục bảng/hình). |
| `MSSV_Họ Và Tên_Báo cáo_Mau 2026_backup.docx` | Word (.docx) | Bản sao lưu nguyên gốc của mẫu báo cáo ban đầu. |
| `PhanTich_Va_ThietKe_HeThong_AISafetyMonitor.docx` | Word (.docx) | Tài liệu Báo cáo Phân tích & Thiết kế Hệ thống chi tiết. |
| `ThietKe_Va_DacTa_UseCase_AISafetyMonitor.docx` | Word (.docx) | Tài liệu Thiết kế & Đặc tả 12 Use Case cốt lõi chuẩn RUP/IEEE. |
| `BaoCao_TienDo_AISafetyMonitor.pptx` | PowerPoint | Slide thuyết trình Báo cáo Tiến độ Đồ án Tốt nghiệp. |
| `thesis_draft.md` | Markdown | Bản thảo học thuật tổng hợp các chương của luận văn. |
| `testing_report.md` | Markdown | Báo cáo kiểm thử hiệu năng và độ chính xác của hệ thống. |
| `QUY_TRINH_KIEM_THU_TOAN_BO_CHUC_NANG.md` | Markdown | Kế hoạch và kịch bản kiểm thử toàn diện từng chức năng. |
| `extracted_uc_tables.json` | JSON | Dữ liệu trích xuất cấu trúc bảng đặc tả 10 Use Case chính. |
| `extracted_meta_tables.json` | JSON | Dữ liệu bảng tác nhân, danh mục Use Case và ma trận phân quyền. |

---

## 🎨 Danh Mục Sơ Đồ & Bản Vẽ Thiết Kế (300 DPI)

| Tên Sơ Đồ | Hình Thức | Mục Đích Minh Họa |
| :--- | :--- | :--- |
| `architecture_diagram.png` | Phân tầng Enterprise | Sơ đồ Kiến trúc Phân tầng Tổng thể của Hệ thống (5 tầng). |
| `data_flow_diagram.png` | DFD Cấp 1 | Sơ đồ Luồng Dữ liệu từ Camera $\rightarrow$ AI $\rightarrow$ Deduplication $\rightarrow$ CSDL $\rightarrow$ Cảnh báo. |
| `usecase_diagram.png` | UML Use Case | Sơ đồ Use Case Tổng thể (3 Tác nhân & 12 Chức năng theo 5 phân hệ). |
| `activity_diagram.png` | UML Activity | Sơ đồ Hoạt động Giám sát, Khử trùng lặp Cooldown và Điều phối Cảnh báo. |
| `sequence_diagram.png` | UML Sequence | Sơ đồ Tuần tự 13 bước tương tác thời gian thực giữa các thành phần. |
| `database_erd_diagram.png` | CSDL ERD | Sơ đồ Quan hệ Thực thể Cơ sở dữ liệu PostgreSQL. |

---

## 🛠️ Công Cụ Tự Động Hóa (Automation Scripts)

* `build_thesis_chapters.py`: Mã nguồn Python tự động hóa việc đưa nội dung nghiên cứu, bảng biểu và chèn sơ đồ vào tệp mẫu Word `MSSV_Họ Và Tên_Báo cáo_Mau 2026.docx`.
* `create_diagrams.py`: Mã nguồn Matplotlib xuất các sơ đồ thiết kế hệ thống dạng vector độ nét cao 300 DPI.
* `build_full_document.py`: Script hỗ trợ tạo tài liệu phân tích thiết kế hệ thống.
