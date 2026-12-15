# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Stack

React 19 + Vite (Frontend) · Python 3.11 + FastAPI + OpenCV + YOLO11 + PostgreSQL (Backend)

## Users

Kỹ sư An toàn Lao động (HSE Supervisors), Quản lý Công trường (Site Managers), và Nhân sự Điều hành Camera (CCTV Control Room Operators) tại các công trường xây dựng và nhà máy công nghiệp.
- **Bối cảnh vận hành chuẩn (Daylight High-Contrast Command UI):** Giao diện Sáng mặc định đồng nhất độ tương phản cao, chữ đậm, khung nhìn camera tràn viền 100% không chia tách rườm rà, dễ quan sát trên cả màn hình điều hành lớn lẫn laptop ngoài hiện trường.

## Product Purpose

Hệ thống giám sát an toàn lao động thời gian thực bằng AI (Computer Vision & Scene Graph Reasoning), tự động phát hiện vi phạm trang bị bảo hộ (PPE), té ngã, xâm nhập vùng nguy hiểm, mất an toàn trên giàn giáo, dự báo va chạm phương tiện (TTC) và mô phỏng vật lý tai nạn (What-If Safety Auditor) trên **nhiều nguồn luồng camera đồng thời**.

## Positioning

Kết hợp giám sát đa luồng tràn viền (`1x1`, `2x2`, `3x2`, `Tiêu điểm`) với phân tích ngữ nghĩa quan hệ thị giác (Scene Graph Relation Engine), chỉ số rủi ro công nhân động (WRI), mô phỏng động năng vật rơi/trượt ngã (Physics Simulator), trợ lý phân tích kịch bản tai nạn (What-If Auditor đối chiếu OSHA 1926 & QCVN 18:2021/BXD) và xuất báo cáo kèm ảnh bằng chứng trực tiếp.

## Operating Context

- Giám sát đồng thời nhiều khu vực thi công (Cổng chính, Giàn giáo, Hố móng, Bãi vật liệu, Xưởng cơ khí) qua Webcam, RTSP IP Camera, hoặc tệp Video thực tế trong không gian camera tràn viền 100% viewport.
- Ngăn kéo **Nhật Ký Vi Phạm** ở cạnh phải có thể ẩn/mở linh hoạt để mở rộng toàn bộ diện tích hiển thị camera, đồng thời vẫn báo số lượng sự cố chờ xử lý ngay trên nút bật/tắt ở thanh điều hướng.
- Phản ứng tức thì qua cảnh báo thị giác & thông báo kênh ngoài (Telegram / Webhook), chụp ảnh bằng chứng (Snapshot), và xuất báo cáo `.xlsx` nhúng ảnh từng dòng hoặc gói `.zip` (`CSV + images/`). Không sử dụng âm thanh còi báo động trình duyệt.

## Capabilities and Constraints

- Hỗ trợ đa nguồn stream hoạt động song song (Multi-Camera WebSocket `/api/ws/stream?source=...&camera_id=...`), cho phép thêm/xóa luồng, bật/tắt từng camera hoặc bật/tắt đồng loạt tất cả camera.
- Giao diện cố định chế độ **Daylight Field Light** sắc nét (đã loại bỏ chuyển đổi Tối/Sáng và âm thanh cảnh báo).
- Ngăn kéo `Nhật Ký Vi Phạm` ẩn/hiện tức thì (`localStorage` persistence) giúp không gian camera tràn viền tối đa kích thước khung hình, hiển thị đầy đủ không cắt xén đối tượng (`object-fit: contain`).
- Xuất báo cáo đa định dạng: Excel `.xlsx` nhúng ảnh thumbnail trực tiếp vào từng dòng vi phạm, `.zip` chứa bảng UTF-8 CSV + thư mục `images/`, và `.csv` thuần.
- Gắn nhãn nguồn Camera (`camera_id` / `camera_name`) vào từng bản ghi nhật ký vi phạm để truy vết khu vực xảy ra sự cố.

## Brand Commitments

- Tên hệ thống: **AI SAFETY MONITOR**
- Ngôn ngữ hiển thị: Tiếng Việt chuẩn kỹ thuật an toàn lao động (HSE).
- Hệ thống biểu tượng kiến trúc hai tông công nghiệp đồng bộ (`Icons.jsx`, nét `1.75px`, bo góc `24x24`) và biểu trưng lá chắn quang học mới (`favicon.svg`).
- Hệ thống tín hiệu màu an toàn chuẩn công nghiệp (ISO 3864 / ANSI Z535): Đỏ (`VI PHẠM`), Vàng Cam (`NGUY CƠ`), Xanh Dương (`CHÍNH / ĐIỀU HÀNH`), Xanh Lá (`ĐẠT / LIVE`).

## Evidence on Hand

- Bộ video thực tế công trường tại `data/videos/`.
- Trọng số mô hình YOLO11 (`weights/best.pt`, `yolo11n-pose.pt`, `yolo11s.pt`, `yolov8s-worldv2.pt`).
- Nhật ký ảnh chụp vi phạm tại `data/violations/` và tệp báo cáo nhúng ảnh tại `src/utils/reporter.py`.

## Product Principles

1. **Khung nhìn tràn viền tối ưu nhận diện:** Loại bỏ lề thừa và khung thẻ rườm rà; khi ẩn Nhật Ký, toàn bộ diện tích làm việc thuộc về lưới camera hiển thị đầy đủ hình ảnh (`object-fit: contain`).
2. **Đa luồng không rối loạn:** Tự động thích ứng bố cục (`1x1`, `2x2` / `2x1`, `3x2`, `Tiêu Điểm`) và làm nổi bật ngay ô camera có vi phạm bằng viền nội bộ `2px` màu Đỏ chuẩn ISO.
3. **Truy vết nguồn & bằng chứng trọn vẹn:** Mọi sự cố đều gắn mã `CAM-ID`, ảnh snapshot độ phân giải cao và được nhúng trực tiếp vào báo cáo xuất ra.
4. **Figma Design-Synced Token System:** Toàn bộ tokens màu sắc, chữ viết, khoảng cách và bộ icon vector được đồng bộ trực tiếp với file thiết kế Figma của dự án.
