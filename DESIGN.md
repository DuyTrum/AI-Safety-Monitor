---
name: AI Safety Monitor
description: Hệ thống giám sát an toàn lao động đa luồng thời gian thực tràn viền ở chế độ Daylight Light chuẩn Figma với ngăn kéo Nhật Ký ẩn/hiện và xuất báo cáo kèm ảnh bằng chứng.
colors:
  command-cobalt: "#2563eb"
  command-cobalt-deep: "#1d4ed8"
  alabaster-canvas: "#f4f6f9"
  daylight-surface: "#ffffff"
  daylight-muted: "#e2e8f0"
  daylight-ink: "#0f172a"
  camera-stage: "#0f141e"
  compliance-emerald: "#059669"
  hazard-amber: "#d97706"
  violation-crimson: "#e11d48"
typography:
  headline:
    fontFamily: "Be Vietnam Pro, -apple-system, BlinkMacSystemFont, Segoe UI, Roboto, sans-serif"
    fontSize: "0.875rem"
    fontWeight: 800
    lineHeight: 1.15
    letterSpacing: "-0.02em"
  title:
    fontFamily: "Be Vietnam Pro, -apple-system, BlinkMacSystemFont, Segoe UI, Roboto, sans-serif"
    fontSize: "0.75rem"
    fontWeight: 700
    lineHeight: 1.35
    letterSpacing: "0.01em"
  body:
    fontFamily: "Be Vietnam Pro, -apple-system, BlinkMacSystemFont, Segoe UI, Roboto, sans-serif"
    fontSize: "0.75rem"
    fontWeight: 500
    lineHeight: 1.45
    letterSpacing: "normal"
  label:
    fontFamily: "JetBrains Mono, ui-monospace, SFMono-Regular, Menlo, Consolas, monospace"
    fontSize: "0.6875rem"
    fontWeight: 700
    lineHeight: 1.2
    letterSpacing: "0.03em"
rounded:
  xs: "4px"
  sm: "6px"
  md: "10px"
spacing:
  xs: "4px"
  sm: "8px"
  md: "12px"
  lg: "16px"
components:
  button-primary:
    backgroundColor: "{colors.command-cobalt}"
    textColor: "{colors.daylight-surface}"
    rounded: "{rounded.sm}"
    padding: "0 11px"
    height: "28px"
  button-primary-hover:
    backgroundColor: "{colors.command-cobalt-deep}"
  button-danger:
    backgroundColor: "{colors.violation-crimson}"
    textColor: "{colors.daylight-surface}"
    rounded: "{rounded.sm}"
    padding: "0 11px"
    height: "28px"
  card-workspace:
    backgroundColor: "{colors.daylight-surface}"
    textColor: "{colors.daylight-ink}"
    rounded: "0px"
    padding: "0px"
---

# Design System: AI Safety Monitor

## Overview

**Creative North Star: "Daylight Edge-to-Edge HSE Command Matrix"**

AI Safety Monitor được thiết kế theo triết lý **Edge-to-Edge Daylight Monitoring**: sử dụng duy nhất bảng màu Sáng độ tương phản cao (`#f4f6f9` / `#ffffff`) mặc định giúp mọi thông số an toàn sắc nét dưới ánh sáng công trường lẫn màn hình văn phòng, kết hợp ma trận camera tràn viền 100% khung nhìn (`height: 100vh`) không lãng phí diện tích.

Hệ thống loại bỏ hoàn toàn nút chuyển Tối/Sáng và tính năng âm thanh cảnh báo gây nhiễu, thay bằng **Ngăn kéo Nhật Ký Vi Phạm ẩn/hiện tức thì (`Nhật Ký`)** giúp người vận hành phóng tối đa diện tích camera khi cần tập trung, cùng quy trình xuất báo cáo đính kèm trực tiếp ảnh bằng chứng (`.xlsx` nhúng ảnh & `.zip`).

**Key Characteristics:**
- **Daylight-Only High Contrast System:** Bảng màu sáng thống nhất (`#f4f6f9`, `#ffffff`, `#0f172a`) kết hợp nền sân khấu camera `#0f141e` giúp hình ảnh AI & bounding box tách bạch rõ ràng.
- **Full-Viewport Edge-to-Edge Camera Matrix:** Lưới camera lấp đầy 100% không gian khả dụng (`border-radius: 0`, đường phân tách `--grid-seam: 2px`), giữ nguyên tỷ lệ khung hình không cắt xén đối tượng (`object-fit: contain`).
- **Collapsible Incident Log Drawer (`368px`):** Đóng/mở mượt mà ngay từ thanh điều hướng; tự động hiển thị huy hiệu số vi phạm chờ xử lý ngay trên nút `Nhật Ký` khi đang thu gọn.
- **Architectural Duotone HSE Iconography:** Bộ 30+ biểu tượng `24x24` nét `1.75px` chuyên ngành an toàn công nghiệp (`Icons.jsx`) và huy hiệu lá chắn quang học (`favicon.svg`).

## Colors

Bảng màu Daylight trung tính kết hợp tín hiệu an toàn công nghiệp chuẩn ISO 3864.

### Primary & Surface
- **Command Cobalt** (`#2563eb` / hover `#1d4ed8`): Màu hành động chính cho nút điều khiển luồng, nút bật `Nhật Ký` đang mở, và bố cục đang chọn.
- **Daylight Surface** (`#ffffff`) & **Alabaster Canvas** (`#f4f6f9`): Nền thanh điều hướng, thanh kiểm tra PPE, ngăn kéo nhật ký và nền chung.
- **Daylight Ink** (`#0f172a`), **Muted Body** (`#334155`), **Secondary** (`#64748b`): Hệ thống phân cấp chữ độ tương phản cao.
- **Camera Stage** (`#0f141e`): Nền khung hình video không gây chói quanh viền khung `object-fit: contain`.

### Safety Signals
- **Compliance Emerald** (`#059669`): Trạng thái `LIVE`, chỉ số tuân thủ cao, quy định PPE đang bật.
- **Hazard Amber** (`#d97706`): Cảnh báo nguy cơ tiềm ẩn (`NGUY CƠ`) từ suy luận quan hệ ngữ cảnh.
- **Violation Crimson** (`#e11d48`): Vi phạm trực tiếp (`VI PHẠM`), viền nội bộ `2px` quanh ô camera vi phạm, và huy hiệu cảnh báo trên nút `Nhật Ký`.

## Typography

- **UI Font:** `Be Vietnam Pro` (`500`, `600`, `700`, `800`).
- **Telemetry Mono Font:** `JetBrains Mono` (`500`, `600`, `700`) cho mọi đại lượng biến thiên (`FPS`, `CAM-01`, `HH:MM:SS`, tỷ lệ %).

## Layout & Shapes

- **Fixed Viewport Command Shell (`100vh`, `overflow: hidden`):**
  - `Navbar` (`48px`): Thương hiệu + `IconSafetyLogo`, trạng thái `LIVE`, 4 chỉ số telemetry gộp (`Tuân thủ`, `Công nhân`, `Vi phạm`, `Tốc độ`), đồng hồ realtime, `Báo Cáo`, `Cài Đặt`, nút `Nhật Ký`.
  - `PPE Strip` (`40px`): 4 nút bố cục (`1x1`, `2x2`, `3x2`, `Tiêu điểm`), 5 nút bật/tắt kiểm tra PPE với icon chuyên dụng, nút `Mẫu 4 Kênh`, `Thêm Kênh`, `Phát Tất Cả / Dừng Tất Cả`.
  - `Main Stage`: Lưới camera co giãn toàn chiều ngang/dọc + `368px` drawer `Nhật Ký Vi Phạm` có thể thu gọn hoàn toàn (`max-width: 0`) để giải phóng 100% bề rộng màn hình.

## Evidence Export Workflow

- Hỗ trợ 3 định dạng từ Backend (`GET /api/reports/export`):
  1. `excel` (`.xlsx`): Nhúng ảnh snapshot thumbnail JPEG (tối đa `140x86px`) trực tiếp vào từng hàng sheet **Chi Tiết Vi Phạm**.
  2. `zip` (`.zip`): Gói dữ liệu UTF-8 `.csv` đi kèm thư mục `images/` chứa đầy đủ ảnh chụp gốc.
  3. `csv` (`.csv`): Dữ liệu bảng thuần UTF-8 BOM.
