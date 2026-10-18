# 🤖 BẢNG TỔNG HỢP HỆ THỐNG AGENTS & SKILLS DỰ ÁN AI SAFETY MONITOR

> **Dự án**: Hệ thống giám sát an toàn lao động bằng AI sử dụng Computer Vision & Cảnh báo thời gian thực  
> **Cấu hình gốc**: [`.agents/AGENTS.md`](.agents/AGENTS.md) | **Workflow**: [`.agents/workflows/ai-safety-monitor/WORKFLOW.md`](.agents/workflows/ai-safety-monitor/WORKFLOW.md)  
> **Phiên bản tài liệu**: 1.0.0 (Cập nhật: 2026-09-23)

---

## 📌 MỤC LỤC
1. [Tổng quan Kiến trúc Đa Agent (Multi-Agent System)](#1-tổng-quan-kiến-trúc-đa-agent)
2. [Quy tắc Hoạt động Cốt lõi (Core Rules)](#2-quy-tắc-hoạt-động-cốt-lõi)
3. [Danh mục 14 Chuyên gia AI Agents / Skills](#3-danh-mục-14-chuyên-gia-ai-agents--skills)
   - [3.1. Nhóm Kỹ thuật Trí tuệ Nhân tạo & Dữ liệu (AI & Data)](#31-nhóm-kỹ-thuật-trí-tuệ-nhân-tạo--dữ-liệu)
   - [3.2. Nhóm Kiến trúc Phần mềm & Triển khai (Engineering & Ops)](#32-nhóm-kiến-trúc-phần-mềm--triển-khai)
   - [3.3. Nhóm Học thuật & Báo cáo Luận văn (Academic & Reporting)](#33-nhóm-học-thuật--báo-cáo-luận-văn)
   - [3.4. Nhóm Giao diện, Thiết kế & Tự động hóa Văn phòng (UI/UX & Automation)](#34-nhóm-giao-diện-thiết-kế--tự-động-hóa-văn-phòng)
4. [Ma trận Phối hợp Agent theo 11 Giai đoạn Vòng đời (RACI Matrix)](#4-ma-trận-phối-hợp-agent-theo-11-giai-đoạn-vòng-đời)
5. [Hướng dẫn Kích hoạt và Sử dụng Agent](#5-hướng-dẫn-kích-hoạt-và-sử-dụng-agent)

---

## 1. TỔNG QUAN KIẾN TRÚC ĐA AGENT

Dự án **AI Safety Monitor** được vận hành theo mô hình **Agentic AI Architecture**, trong đó từng tác vụ từ nghiên cứu, thiết kế kiến trúc, làm sạch dữ liệu, huấn luyện mô hình YOLO11, đóng gói Docker, viết luận văn đến thiết kế slide bảo vệ đều được chuyên môn hóa bởi các AI Agent / Skill riêng biệt.

```mermaid
flowchart TD
    subgraph Core ["🎯 Orchestrator & Governance"]
        PM["📋 project-manager"]
        ARCH["🏛️ system-architect"]
        WORKFLOW["🔄 Workflow Engine (11 Phases)"]
    end

    subgraph AIData ["🧠 AI & Data Engineering"]
        DATA["📊 dataset-engineer"]
        YOLO["⚡ yolo-engineer"]
        EXP["📈 experiment-reviewer"]
        LIT["📚 literature-review"]
    end

    subgraph SystemDev ["⚙️ Software & Deployment"]
        DEV["💻 python-reviewer"]
        DEPLOY["🚀 deployment-engineer"]
        BUG["🔍 bug-investigator"]
    end

    subgraph AcademicUI ["📝 Academic & Presentation"]
        THESIS["🎓 thesis-writer"]
        REP["📄 report-generator"]
        SLIDE["📽️ presentation-builder"]
        UI["🎨 impeccable (UI/UX)"]
        OFFICE["📎 officecli"]
    end

    Core --> AIData
    Core --> SystemDev
    AIData --> AcademicUI
    SystemDev --> AcademicUI
```

---

## 2. QUY TẮC HOẠT ĐỘNG CỐT LÕI

Toàn bộ các Agent trong hệ thống bắt buộc phải tuân thủ nghiêm ngặt các nguyên tắc định nghĩa tại [`.agents/AGENTS.md`](.agents/AGENTS.md):

### 2.1. Quy tắc Lập trình (Coding Standards)
- **Môi trường**: Python 3.11+
- **Đặc tả kiểu dữ liệu**: 100% Type Hints đầy đủ trên mọi hàm và lớp.
- **Tài liệu hóa**: Google Docstring chuẩn mực cho mọi module, class, method.
- **Ghi nhật ký**: Sử dụng thư viện chuẩn `logging`, không dùng lệnh `print()` tùy tiện trong mã nguồn production.
- **Chuẩn định dạng & Linter**: Tuân thủ tiêu chuẩn code của `Black` và `Ruff`.

### 2.2. Quy tắc Thiết kế AI (AI System Principles)
- **Luôn ưu tiên (Always Prefer)**:
  - Tái sử dụng mã nguồn (*Reusable Code*).
  - Kiến trúc doanh nghiệp chuẩn mực (*Enterprise Architecture*).
  - Thiết kế hướng module, phân tách trách nhiệm độc lập (*Modular Design*).
  - Kiểm thử đơn vị toàn diện (*Unit Testing*).
- **Tuyệt đối không (Never)**:
  - Nhân bản mã nguồn (*Duplicate Code*).
  - Hard-code đường dẫn tĩnh (*Hard-code Paths*).
  - Tạo các file quá lớn, nguyên khối (*Monolithic Files*).
- **Yêu cầu bắt buộc**: Luôn phân tích rõ các đánh đổi (*Trade-offs: độ trễ, FPS, tài nguyên GPU/RAM, độ phức tạp*) trước khi thay đổi kiến trúc.

---

## 3. DANH MỤC 14 CHUYÊN GIA AI AGENTS / SKILLS

### 3.1. Nhóm Kỹ thuật Trí tuệ Nhân tạo & Dữ liệu

| STT | Tên Agent / Skill | Đường dẫn Skill | Mục tiêu & Trách nhiệm chính |
| :---: | :--- | :--- | :--- |
| **01** | **`yolo-engineer`** | [`.agents/skills/yolo-engineer`](.agents/skills/yolo-engineer/SKILL.md) | • Cấu hình tham số huấn luyện mô hình YOLO11 (yolo11s, yolo11n-pose).<br>• Phân tích chỉ số mAP50, mAP50-95, Precision, Recall.<br>• Tối ưu FPS và giảm độ trễ suy luận thời gian thực.<br>• Xuất mô hình sang định dạng tối ưu ONNX / TensorRT.<br>• *Quy tắc*: Không tự ý thay đổi nhãn dataset; lưu trữ lệnh tái lập (reproducible commands). |
| **02** | **`dataset-engineer`** | [`.agents/skills/dataset-engineer`](.agents/skills/dataset-engineer/SKILL.md) | • Rà soát nhãn thiếu (*Missing labels*), ảnh trùng lặp (*Duplicate images*), ảnh hỏng (*Corrupt images*).<br>• Phân tích mất cân bằng lớp (*Class imbalance*) giữa các lớp PPE.<br>• Phát hiện bounding box dị thường.<br>• Xuất báo cáo điểm chất lượng dữ liệu (*Quality Score > 90%*). |
| **03** | **`experiment-reviewer`** | [`.agents/skills/experiment-reviewer`](.agents/skills/experiment-reviewer/SKILL.md) | • Đọc và mổ xẻ file `results.csv`, `confusion_matrix.png`, đồ thị `PR_curve.png`, `F1_curve.png`.<br>• Phân tích hiện tượng Overfitting / Underfitting sau các epoch huấn luyện.<br>• Tổng hợp điểm mạnh, hạn chế và khuyến nghị tinh chỉnh cho luận văn tốt nghiệp. |
| **04** | **`literature-review`** | [`.agents/skills/literature-review`](.agents/skills/literature-review/SKILL.md) | • Khảo sát các bài báo khoa học SOTA về Computer Vision và PPE Safety.<br>• So sánh đối chuẩn kiến trúc YOLO11 với RT-DETR, YOLOv10, YOLOv8.<br>• Tóm tắt phương pháp, tập dữ liệu, độ chính xác, ưu điểm và hạn chế làm cơ sở cho Chương 2 (Cơ sở lý thuyết). |

---

### 3.2. Nhóm Kiến trúc Phần mềm & Triển khai

| STT | Tên Agent / Skill | Đường dẫn Skill | Mục tiêu & Trách nhiệm chính |
| :---: | :--- | :--- | :--- |
| **05** | **`system-architect`** | [`.agents/skills/system-architect`](.agents/skills/system-architect/SKILL.md) | • Thiết kế kiến trúc tổng thể: High-level, Component, Module, DFD, Sequence, Deployment diagrams.<br>• Lựa chọn mẫu kiến trúc phần mềm (Layered, Modular, Event-driven) và phân tích trade-off.<br>• Thiết kế RESTful API & WebSocket specs, thiết kế AI Video Pipeline (Capture → Preprocess → YOLO → Pose → Geofencing → Tracker → Risk HUD → WebSocket).<br>• Soạn thảo nội dung chuẩn mực học thuật cho Chương 3 (Thiết kế hệ thống). |
| **06** | **`deployment-engineer`** | [`.agents/skills/deployment-engineer`](.agents/skills/deployment-engineer/SKILL.md) | • Đóng gói Docker & Docker Compose đa container (Database, FastAPI Backend, React Frontend).<br>• Cấu hình FastAPI production, CORS, WebSocket streaming.<br>• Tối ưu tăng tốc phần cứng GPU NVIDIA CUDA.<br>• Thiết lập pipeline nhận luồng Webcam USB (DSHOW) và camera RTSP.<br>• Tích hợp hệ thống thông báo tức thì (Telegram Bot, Webhook). |
| **07** | **`bug-investigator`** | [`.agents/skills/bug-investigator`](.agents/skills/bug-investigator/SKILL.md) | • Chẩn đoán toàn diện lỗi hệ thống trên 4 tầng: *Dataset → Training → Inference → Deployment/Network*.<br>• Phân tích xung đột socket/port (như xung đột port 8000 với Docker container ngầm).<br>• Lập báo cáo phân tích nguyên nhân cốt lõi (Root Cause Analysis - RCA) và phương án khắc phục dứt điểm. |
| **08** | **`python-reviewer`** | [`.agents/skills/python-reviewer`](.agents/skills/python-reviewer/SKILL.md) | • Thẩm tra chất lượng mã nguồn Python định kỳ.<br>• Kiểm tra tính chặt chẽ của Type Hints, độ phức tạp thuật toán, xử lý ngoại lệ (try-except).<br>• Đảm bảo chuẩn hóa logging và tuân thủ các quy tắc trong `.agents/AGENTS.md`. |

---

### 3.3. Nhóm Học thuật & Báo cáo Luận văn

| STT | Tên Agent / Skill | Đường dẫn Skill | Mục tiêu & Trách nhiệm chính |
| :---: | :--- | :--- | :--- |
| **09** | **`thesis-writer`** | [`.agents/skills/thesis-writer`](.agents/skills/thesis-writer/SKILL.md) | • Chấp bút toàn bộ nội dung luận văn tốt nghiệp theo phong cách học thuật chuẩn mực tiếng Việt.<br>• *Quy tắc bất biến*: Tuyệt đối không dùng đại từ nhân xưng ("tôi", "chúng tôi"); không bịa đặt nguồn trích dẫn; trích dẫn bảng biểu, phương trình toán học và hình vẽ rõ ràng, logic. |
| **10** | **`project-manager`** | [`.agents/skills/project-manager`](.agents/skills/project-manager/SKILL.md) | • Theo dõi tiến độ tổng thể của đồ án tốt nghiệp thông qua các mốc Milestone chính.<br>• Đồng bộ và cập nhật trạng thái thực tế tại `.agents/workflows/ai-safety-monitor/state.md`.<br>• Lập danh sách công việc tiếp theo (Next actions), phân tích rủi ro trễ hạn. |
| **11** | **`report-generator`** | [`.agents/skills/report-generator`](.agents/skills/report-generator/SKILL.md) | • Tự động xuất các báo cáo định kỳ: Báo cáo tiến độ tuần/tháng, Phụ lục luận văn, Báo cáo kết quả kiểm thử chức năng theo định dạng Word chuẩn via OfficeCLI. |
| **12** | **`presentation-builder`** | [`.agents/skills/presentation-builder`](.agents/skills/presentation-builder/SKILL.md) | • Xây dựng cấu trúc bài thuyết trình bảo vệ đồ án tốt nghiệp (Đặt vấn đề → Mục tiêu → Dữ liệu → Kiến trúc đề xuất → Kết quả thực nghiệm → Demo trực tiếp → Kết luận).<br>• *Nguyên tắc thiết kế*: 1 thông điệp chính/slide, gạch đầu dòng cô đọng, ưu tiên sơ đồ và số liệu đối chứng trực quan. |

---

### 3.4. Nhóm Giao diện, Thiết kế & Tự động hóa Văn phòng

| STT | Tên Agent / Skill | Đường dẫn Skill | Mục tiêu & Trách nhiệm chính |
| :---: | :--- | :--- | :--- |
| **13** | **`impeccable`** | [`.agents/skills/impeccable`](.agents/skills/impeccable/SKILL.md) | • Giám đốc thiết kế UI/UX cho toàn bộ Dashboard React/Vite.<br>• Xây dựng hệ thống giao diện Dark Mode cao cấp, kính mờ (Glassmorphism), bảng màu HSL chuẩn xác.<br>• Trực quan hóa HUD đo lường rủi ro công nhân (WRI), nón rơi vật lý (Drop Cone), quỹ đạo té ngã (Ghost Fall), đa giác vùng nguy hiểm (Geofencing).<br>• Đảm bảo trải nghiệm thời gian thực đạt chuẩn 30-60 FPS không giật lag. |
| **14** | **`officecli`** | [`.agents/skills/officecli`](.agents/skills/officecli/SKILL.md) | • Bộ công cụ thao tác trực tiếp với các tệp tin Microsoft Office (`.docx`, `.xlsx`, `.pptx`) thông qua dòng lệnh CLI mà không cần cài Office.<br>• Kiểm tra tính hợp lệ OpenXML (`validate`), chẩn đoán định dạng (`view issues`), chỉnh sửa cấu trúc DOM và chèn bảng biểu/đồ thị tự động. |

---

## 4. MA TRẬN PHỐI HỢP AGENT THEO 11 GIAI ĐOẠN VÒNG ĐỜI

Quy trình phát triển đồ án tuân thủ nghiêm ngặt 11 pha theo workflow chuẩn định nghĩa trong [`WORKFLOW.md`](.agents/workflows/ai-safety-monitor/WORKFLOW.md):

| Pha (Phase) | Tên Giai Đoạn | Agent Chủ Trì (Lead) | Agent Phối Hợp (Support) | Sản Phẩm Đầu Ra (Deliverables) |
| :---: | :--- | :--- | :--- | :--- |
| **1** | **Research** | `literature-review` | `project-manager` | Tổng quan tài liệu, so sánh SOTA, Chương 1 & 2 luận văn. |
| **2** | **Architecture** | `system-architect` | `python-reviewer` | Thiết kế sơ đồ kiến trúc, DFD, API specs, Chương 3 luận văn. |
| **3** | **Dataset** | `dataset-engineer` | `yolo-engineer` | Bộ dữ liệu gán nhãn đạt điểm chất lượng > 90%, data balance. |
| **4** | **Training** | `yolo-engineer` | `dataset-engineer` | File trọng số `weights/best.pt`, log huấn luyện `results.csv`. |
| **5** | **Evaluation** | `experiment-reviewer` | `yolo-engineer` | Ma trận nhầm lẫn (Confusion Matrix), mAP50-95, biểu đồ PR/F1. |
| **6** | **Improvement Loop** | `yolo-engineer` | `experiment-reviewer`, `bug-investigator` | Tinh chỉnh siêu tham số, giải quyết false positive / missing. |
| **7** | **Deployment** | `deployment-engineer` | `system-architect` | Docker compose, FastAPI server, WebSocket video streamer. |
| **8** | **Testing** | `bug-investigator` | `deployment-engineer`, `python-reviewer` | `testing_report.md`, báo cáo thử nghiệm thực tế & kiểm thử chức năng. |
| **9** | **Thesis** | `thesis-writer` | Toàn bộ các Agent | Bản thảo hoàn chỉnh luận văn tốt nghiệp `thesis_draft.md` / `.docx`. |
| **10** | **Reporting** | `report-generator` | `officecli`, `project-manager` | Các báo cáo tiến độ tuần/tháng, phụ lục thử nghiệm nghiệm thu. |
| **11** | **Presentation** | `presentation-builder` | `impeccable`, `officecli` | Bộ slide bảo vệ đồ án tốt nghiệp PowerPoint (`.pptx`). |

---

## 5. HƯỚNG DẪN KÍCH HOẠT VÀ SỬ DỤNG AGENT

Mỗi Agent có thể được triệu hồi linh hoạt tùy theo ngữ cảnh của câu lệnh hoặc chỉ định trực tiếp:

### 5.1. Ví dụ Kích hoạt theo Ngữ cảnh

1. **Khi cần huấn luyện hoặc xuất mô hình:**
   > *"Sử dụng `yolo-engineer` để cấu hình export mô hình `weights/best.pt` sang định dạng TensorRT FP16 và tính toán FPS dự kiến."*

2. **Khi gặp sự cố hệ thống hoặc lỗi kết nối mạng/cổng:**
   > *"Kích hoạt `bug-investigator` để truy vết nguyên nhân gây lỗi WebSocket hoặc xung đột port giữa Docker và tiến trình Python."*

3. **Khi cần thẩm định kiến trúc hoặc bổ sung sơ đồ:**
   > *"Yêu cầu `system-architect` vẽ sơ đồ Data Flow Diagram (DFD) thể hiện luồng dữ liệu từ RTSP Camera đến giao diện React."*

4. **Khi cần viết hoặc cập nhật luận văn:**
   > *"Dùng `thesis-writer` để viết phân tích đánh giá kết quả thực nghiệm trong `results.csv` cho Chương 4 của luận văn tốt nghiệp."*

5. **Khi cần tối ưu giao diện Dashboard:**
   > *"Nhờ `impeccable` tinh chỉnh bảng điều khiển thời gian thực, bổ sung hiệu ứng cảnh báo vi phạm trực quan và tối ưu Dark Mode."*

---

> 📌 **Trạng thái Dự án Hiện tại**: Đã hoàn thành 10/11 pha (Research, Architecture, Dataset, Training, Evaluation, Real-world Testing, Dashboard, Connection & Alerts, Docker, Thesis Draft). Xem chi tiết tại [`.agents/workflows/ai-safety-monitor/state.md`](.agents/workflows/ai-safety-monitor/state.md).
