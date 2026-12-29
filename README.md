<div align="center">

# 🛡️ AI Safety Monitor

### Real-Time Construction Safety & PPE Monitoring Platform

[![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![PyTorch](https://img.shields.io/badge/PyTorch-CUDA%20FP16-EE4C2C?style=for-the-badge&logo=pytorch&logoColor=white)](https://pytorch.org/)
[![YOLO11](https://img.shields.io/badge/Ultralytics-YOLO11-00FFFF?style=for-the-badge&logoColor=black)](https://docs.ultralytics.com/)
[![FastAPI](https://img.shields.io/badge/FastAPI-43%20REST%20%2B%20WS-009688?style=for-the-badge&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React](https://img.shields.io/badge/React%2019-Vite%208-61DAFB?style=for-the-badge&logo=react&logoColor=black)](https://react.dev/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-15-4169E1?style=for-the-badge&logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![Tests](https://img.shields.io/badge/Tests-66%2F66%20Passing-22C55E?style=for-the-badge&logo=pytest&logoColor=white)](#kiểm-thử-tự-động)

Hệ thống thị giác máy tính thời gian thực giám sát tuân thủ đồ bảo hộ (**10 lớp PPE**), ngữ cảnh công trường (**máy móc, té ngã, vùng cấm đa giác, giàn giáo, mô phỏng vật lý**), lưu vết **băng DVR 6 giây**, **bản đồ nhiệt rủi ro**, **trợ lý What-If (OSHA 1926 / QCVN 18:2021/BXD)** và **quản trị RBAC + Nhật ký Kiểm toán chuỗi băm SHA-256**.

[🎬 Xem Video Demo HD (720p MP4)](docs/assets/demo-short.mp4) •
[✨ Tính năng](#-tính-năng-nổi-bật) •
[🏗️ Kiến trúc](#-kiến-trúc-hệ-thống) •
[📊 Thực nghiệm](#-kết-quả-đánh-giá-thực-nghiệm) •
[🚀 Cài đặt](#-cài-đặt--khởi-chạy-nhanh)

</div>

---

## 🎬 Demo Hệ Thống

<div align="center">
  <a href="docs/assets/demo-short.mp4" title="Mở video demo HD 720p">
    <img src="docs/assets/demo-preview.gif" alt="AI Safety Monitor - 18s Live Product Demo" width="100%" />
  </a>
  <p>
    <sub>
      <strong>Highlight 18 giây (6 phân cảnh thực tế):</strong>
      Giám sát đa kênh 4 camera → Vẽ vùng cấm đa giác → Xem lại băng DVR 6 giây → Trợ lý What-If mô phỏng động năng → Bản đồ nhiệt rủi ro → Xác minh Audit Log SHA-256.
      <br />
      👉 <a href="docs/assets/demo-short.mp4"><strong>Xem / tải bản Video HD 720p (1.8 MB MP4)</strong></a>
    </sub>
  </p>
</div>

---

## ✨ Tính Năng Nổi Bật

| Phân hệ | Năng lực cốt lõi |
| :--- | :--- |
| **🎯 Nhận diện PPE & Công nhân (5 mô hình AI song song)** | Kết hợp **YOLO11s PPE** (10 lớp: `helmet`, `vest`, `boots`, `gloves`, `goggles` + 5 lớp thiếu) với kỹ thuật cắt phóng đại **WG-SAHI**, lọc màu **HSV** và **YOLO11s Person** chạy gọn trên 1 GPU (~503 MB VRAM). |
| **🚜 Ngữ cảnh & An toàn Nâng cao** | **YOLOv8s Machinery + CLIP ViT-B/32** (lọc báo nhầm xe rùa/ngoại cảnh), **YOLO11n-Pose** (17 khớp xương phát hiện té ngã & cúi gập lưng), dự báo thời gian va chạm **TTC**, phát hiện khói/lửa, dùng điện thoại và giàn giáo không dây đai. |
| **📹 Giám sát Đa kênh & Chống Bão Cảnh Báo** | Ma trận camera `1×1`, `2×2`, `3×2`, chế độ Tiêu điểm & Phóng to qua **WebSocket xác thực vé dùng một lần**; bộ theo dõi công nhân + bộ lọc ổn định 5 khung giúp **giảm 95,0% cảnh báo trùng lặp**. |
| **🗺️ Vùng Cấm Đa Giác (Geofencing Studio)** | Chấm trực tiếp đa giác tối thiểu 3 đỉnh trên khung nền `960×540` từng camera, thiết lập loại nguy cơ, mức độ và giới hạn quân số tối đa trong vùng. |
| **🎞️ Bằng chứng DVR 6 Giây & Báo Cáo** | Bộ đệm vòng **Ring Buffer** tự động lưu ảnh động WebP **6 giây** (`-3,0s` → `+3,0s`) kèm ảnh JPEG độ phân giải cao; xuất báo cáo **Excel 3 trang nhúng ảnh trực tiếp**, gói **ZIP** hoặc **CSV**, kèm trình tùy biến mẫu Excel & Telegram HTML. |
| **🔥 Bản Đồ Nhiệt & Trợ Lý What-If** | Phổ nhiệt không gian **Gaussian** phủ trên ảnh hiện trường, thống kê theo 3 ca trực, bảng điểm Camera Scorecard; mô phỏng động năng vật rơi (Joule) và dẫn chiếu **OSHA 1926** / **QCVN 18:2021/BXD** (hỗ trợ **Offline Expert** + **Google Gemini 2.5 Flash**). |
| **🔐 Bảo mật Doanh nghiệp (RBAC & Audit Log)** | Xác thực **JWT** + **HttpOnly Rotating Refresh Cookie**, băm mật khẩu **bcrypt 12 vòng**, khóa tạm khi nhập sai 5 lần, phân quyền 3 vai trò (`admin`, `safety_officer`, `viewer`) và **Nhật ký Kiểm toán liên kết chuỗi băm SHA-256** chống sửa ngầm. |

---

## 🖼️ Giao Diện Thực Tế

<table>
  <tr>
    <td width="50%">
      <img src="docs/assets/screen-live-matrix.jpg" alt="Live Multi-Camera AI Matrix" />
      <p align="center"><sub><strong>Giám sát đa kênh 2×2 thời gian thực</strong> — 4 luồng AI đồng thời (18–21 FPS/kênh) kèm Ngăn kéo Nhật ký & băng DVR 6s.</sub></p>
    </td>
    <td width="50%">
      <img src="docs/assets/screen-heatmap.jpg" alt="Spatial Risk Heatmap & Analytics" />
      <p align="center"><sub><strong>Bản đồ nhiệt không gian & Thống kê HSE</strong> — Điểm nóng Gaussian, 5 nhóm nguyên nhân gốc & Camera Scorecard.</sub></p>
    </td>
  </tr>
  <tr>
    <td width="50%">
      <img src="docs/assets/screen-geofencing.jpg" alt="Polygon Geofencing Studio" />
      <p align="center"><sub><strong>Trình vẽ vùng nguy hiểm đa giác</strong> — Chấm đỉnh trực quan trên nền camera 960×540 và đặt ngưỡng quá tải quân số.</sub></p>
    </td>
    <td width="50%">
      <img src="docs/assets/screen-whatif.jpg" alt="What-If Safety Auditor" />
      <p align="center"><sub><strong>Trợ lý kiểm toán kịch bản What-If</strong> — Tính động năng va đập (Joule), chuỗi nguyên nhân & khuyến nghị OSHA/QCVN.</sub></p>
    </td>
  </tr>
</table>

---

## 🏗️ Kiến Trúc Hệ Thống

```mermaid
flowchart LR
    Sources["🎥 Nguồn Video<br/>Webcam / RTSP / MP4"] --> Pipe

    subgraph Pipe["🧠 Chuỗi AI Đa Mô Hình (Single GPU ~503 MB VRAM)"]
        direction TB
        M1["YOLO11s PPE + WG-SAHI + HSV"]
        M2["YOLO11s Person + Tracker"]
        M3["YOLOv8s Machinery + CLIP ViT-B/32"]
        M4["YOLO11n-Pose (17 khớp xương)"]
    end

    Pipe --> Safety["⚙️ Nghiệp vụ An toàn<br/>WRI • Geofencing • TTC • Physics • Filter 5 khung"]
    Safety --> Media["🎞️ Bằng chứng<br/>JPEG Snapshot + DVR 6s WebP"]
    Safety --> Alert["📲 Cảnh báo Bất đồng bộ<br/>Telegram Bot • Webhook (Lọc SSRF)"]
    Safety --> Storage[("🗄️ Lưu trữ Lai<br/>PostgreSQL 15 + RAM Fallback")]

    Storage --> API["⚡ FastAPI Server<br/>43 REST APIs • 1 WebSocket • JWT/RBAC • SHA-256 Audit"]
    API <--> UI["🖥️ React 19 + Vite 8 Dashboard<br/>Live Matrix • Heatmap • What-If • Admin Center"]
```

---

## 📊 Kết Quả Đánh Giá Thực Nghiệm

Đo kiểm trực tiếp trên **NVIDIA GeForce RTX 2060 SUPER 8 GB VRAM**, bộ dữ liệu **5.140 ảnh PPE (21.585 nhãn, 10 lớp)** và đối chuẩn **5 video công trường thực tế (1.783 khung hình)**:

| Chỉ số đánh giá | Kết quả đạt được | Ghi chú đối chuẩn |
| :--- | :--- | :--- |
| **mAP@50 (3 lớp cốt lõi: `boots`, `vest`, `helmet`)** | **96,67%** | Đánh giá độc lập trên tập Test 517 ảnh (bản 150 epochs) |
| **F1-Score (5 lớp chính trên 517 ảnh Test)** | **78,41%** | Độ chính xác tổng thể `93,04%` |
| **Giảm bão cảnh báo trên 5 video thực tế** | **-95,0%** (`596` → `30`) | Nhờ theo dõi định danh công nhân + lọc ổn định 5 khung |
| **Giảm nhấp nháy nhãn nội bộ** | **-33,7%** (`205` → `136`) | Ổn định trạng thái PPE qua chuỗi khung liên tiếp |
| **Hiệu năng đa kênh thời gian thực** | **18–21 FPS / kênh** | 4 luồng WebSocket đồng thời (`26,6 FPS` ngoại tuyến) |
| **Bộ nhớ đồ họa GPU (PyTorch CUDA)** | **502,8 MB** ổn định | Toàn bộ 5 mô hình AI chạy song song (`545,1 MB` đỉnh) |
| **Kiểm thử tự động (`unittest` + `TestClient`)** | **66 / 66 Đạt** | Bao phủ AI logic, RBAC, SHA-256 Audit, Video & Templates |

---

## 🚀 Cài Đặt & Khởi Chạy Nhanh

### Yêu cầu hệ thống
- **Python 3.11+** (khuyến nghị Python 3.12) & **Node.js 18+**
- *(Tùy chọn)* **NVIDIA GPU (CUDA 12.x)** để chạy đa luồng mượt thời gian thực
- *(Tùy chọn)* **Docker Desktop** nếu muốn triển khai đồng bộ 3 container

### Cách 1: Chạy trực tiếp trên máy (Development)

```bash
# 1. Clone dự án
git clone https://github.com/DuyTrum/AI-Safety-Monitor.git
cd AI-Safety-Monitor

# 2. Tạo môi trường ảo & cài đặt Backend
python -m venv .venv
# Windows (PowerShell):
.\.venv\Scripts\Activate.ps1
# Linux / macOS:
# source .venv/bin/activate

pip install --upgrade pip
pip install -r requirements.txt

# 3. Cấu hình biến môi trường & khởi chạy PostgreSQL 15 qua Docker (tùy chọn — tự fallback RAM nếu chưa bật DB)
cp .env.example .env
docker-compose up -d db

# 4. Khởi chạy FastAPI Backend (http://localhost:8000 | Swagger: /docs)
python src/main.py
```

Mở một cửa sổ Terminal thứ hai để chạy giao diện Web:

```bash
cd frontend
npm install
npm run dev
# Truy cập: http://localhost:5173
```

### Cách 2: Chạy bằng Docker Compose (PostgreSQL + Backend + Frontend)

```bash
docker-compose up -d --build
```

- **Frontend Dashboard:** `http://localhost:3000`
- **Backend FastAPI & Docs:** `http://localhost:8000/docs`
- **PostgreSQL 15:** `localhost:5433`

### Tài khoản mặc định (khi `SEED_DEMO_USERS=true`)

| Vai trò | Tên đăng nhập | Mật khẩu mặc định | Quyền hạn chính |
| :--- | :--- | :--- | :--- |
| **Admin** | `admin` | `Admin@123` | Toàn quyền vận hành, quản lý tài khoản, Audit Log, cấu hình AI & vùng cấm |
| **HSE Officer** | `officer` | `Officer@123` | Giám sát live, xem DVR 6s, xử lý vi phạm, What-If, Heatmap, xuất báo cáo |
| **Viewer** | `viewer` | `Viewer@123` | Chế độ chỉ đọc (xem camera, nhật ký, phân tích, xuất báo cáo) |

> 🔒 **Lưu ý bảo mật:** Luôn đổi `JWT_SECRET_KEY`, mật khẩu mặc định và đặt `TELEGRAM_BOT_TOKEN` / `GEMINI_API_KEY` trong tệp `.env` (không commit khóa bí mật lên Git).

---

## 🧪 Kiểm Thử Tự Động

Chạy toàn bộ **66 ca kiểm thử tự động** (7 tệp kiểm thử bao phủ AI modules, worker association, physics/What-If, Auth/RBAC, SHA-256 Audit Log, Video Library & Templates):

```bash
python -m unittest discover -s tests -v
```

### Một số lệnh CLI hữu ích khác

```bash
# Chạy suy luận độc lập trên thư mục ảnh / video / webcam
python src/predict.py --source data/sample_images --save
python src/predict.py --source 0 --show

# Đánh giá mô hình trên tập Test
python src/validate.py --model weights/best.pt --data data/ppe_dataset/data.yaml --split test

# Huấn luyện lại YOLO11s
python src/train.py --model yolo11s.pt --data data/ppe_dataset/data.yaml --epochs 150 --batch 16 --device 0

# Chạy benchmark đối chuẩn 3 phương án (P1 vs P2 vs P3)
python scripts/run_full_comparison_benchmark.py
```

---

## 📁 Cấu Trúc Thư Mục

```text
AI-Safety-Monitor/
├── configs/                  # Cấu hình hệ thống (settings.json, zones.json, video_catalog.json)
├── docs/assets/              # Video demo ngắn (MP4/GIF) và ảnh giao diện tối ưu cho README
├── frontend/                 # Giao diện điều hành React 19 + Vite 8
│   └── src/
│       ├── components/       # CameraTile, AnalyticsView, ZoneEditorModal, AdminPanelView, ...
│       ├── context/          # AuthContext (JWT RAM + Refresh Cookie)
│       └── services/         # apiClient (auto-refresh & RBAC interceptor)
├── src/                      # Máy chủ Backend FastAPI & Chuỗi xử lý AI
│   ├── main.py               # Core FastAPI app, WebSocket multi-stream & AI pipeline
│   ├── auth/                 # Xác thực JWT, bcrypt-12, khóa chống dò mật khẩu & RBAC
│   ├── audit/                # Nhật ký Kiểm toán chỉ thêm mới & xác minh chuỗi băm SHA-256
│   ├── db/                   # Kết nối PostgreSQL 15 & cơ chế fallback RAM
│   ├── modules/              # WG-SAHI, Pose, Machinery+CLIP, Geofencing, WRI, Physics, What-If
│   ├── templates/            # Tùy biến mẫu báo cáo Excel & tin nhắn HTML Telegram
│   ├── videos/               # Quản lý thư viện video demo (tải lên tối đa 200 MB)
│   └── utils/                # Tracker, DVR 6s Ring-Buffer, Snapshot, Notifier, Reporter
├── tests/                    # Bộ 66 ca kiểm thử tự động (unittest + FastAPI TestClient)
├── scripts/                  # Script tải video mẫu, tạo ảnh đối chứng & benchmark
├── weights/                  # Trọng số mô hình đã huấn luyện (best.pt)
├── docker-compose.yml        # Triển khai 3 dịch vụ: db (PostgreSQL 15), backend, frontend
└── .env.example              # Mẫu biến môi trường (Auth, DB, Telegram, Gemini)
```

---

## 📜 Tác Giả & Giấy Phép

- **Đề tài:** Xây dựng hệ thống giám sát an toàn lao động thời gian thực ứng dụng Thị giác máy tính & AI (**AI Safety Monitor**)
- **Tác giả:** Dương Tuấn Duy — Khoa Công nghệ Thông tin
- Mọi ý kiến đóng góp qua Pull Request hoặc Issue đều được chào đón!
