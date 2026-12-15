# Kịch bản Thuyết trình (Slide-by-Slide) & Danh sách Hình ảnh Cần Bổ sung

**Đề tài:** AI SAFETY MONITOR — AI-Powered Workplace Safety Monitoring and Violation Management System  
**File trình chiếu:** [BaoCao_ThuyetTrinh_TotNghiep_AISafetyMonitor.pptx](file:///i:/AI-Safety-Monitor/reports/BaoCao_ThuyetTrinh_TotNghiep_AISafetyMonitor.pptx)  
**Bản xem trước PDF:** [BaoCao_ThuyetTrinh_TotNghiep_AISafetyMonitor.pdf](file:///i:/AI-Safety-Monitor/reports/BaoCao_ThuyetTrinh_TotNghiep_AISafetyMonitor.pdf)  
**Nguồn kiểm chứng:** [BaoCao_NghienCuu_DoiSanh_ToanDien_AISafetyMonitor.md](file:///i:/AI-Safety-Monitor/reports/BaoCao_NghienCuu_DoiSanh_ToanDien_AISafetyMonitor.md)  
**Ngày lập & xác minh:** 15/11/2026  

---

## Phần A — Kịch bản Thuyết trình Từng Slide (Dự kiến ~15–18 phút)

### Slide 01 — Cover: AI SAFETY MONITOR
- **Thời lượng dự kiến:** 45 giây
- **Thông điệp trọng tâm:** Đặt đúng khung đánh giá khách quan của đồ án tốt nghiệp.
- **Lời trình bày gợi ý:**  
  "Kính thưa Quý thầy cô trong Hội đồng, hôm nay tôi xin trình bày đề tài tốt nghiệp **AI Safety Monitor — Hệ thống Giám sát An toàn Lao động và Quản lý Vi phạm bằng Trí tuệ Nhân tạo**.  
  Thông điệp xuyên suốt mà nhóm/tác giả muốn nhấn mạnh ngay từ đầu là: đồ án **không chỉ dừng lại ở việc huấn luyện một mô hình AI nhận diện đồ bảo hộ PPE rời rạc**, mà hướng đến việc thiết kế và kiểm chứng một **hệ thống phần mềm giám sát – lưu vết – hậu kiểm – xuất báo cáo đầu–cuối** cho kỹ sư an toàn lao động. Chúng tôi trình bày hoàn toàn khách quan dựa trên mã nguồn và thực nghiệm nội bộ ngày 15/11/2026, không cường điệu hóa thành sản phẩm dẫn đầu thị trường."

### Slide 02 — Research Background: Thực trạng An toàn & Điểm nghẽn CCTV Thủ công
- **Thời lượng dự kiến:** 50 giây
- **Lời trình bày gợi ý:**  
  "Trong xây dựng, bốn nhóm tai nạn gây tử vong hàng đầu theo thống kê OSHA Fatal Four gồm ngã từ trên cao **36,5%**, va đập vật rơi hoặc phương tiện **15,4%**, kẹt nghiền cơ giới **7,3%** và điện giật **7,2%**. Tại Việt Nam, quy chuẩn **QCVN 18:2021/BXD** đặt ra yêu cầu giám sát chặt chẽ công trường.  
  Tuy nhiên, quan sát trên khung hình CCTV góc cao thực tế bên phải (`42926-434300944.mp4`), công nhân ở xa có kích thước rất nhỏ giữa kết cấu giàn giáo thép. Giám sát thủ công gặp ba điểm nghẽn: khó bao quát thời gian thực các góc khuất và sàn mái; quá tải nhận thức khi theo dõi hàng chục màn hình camera; và thiếu hoàn toàn dữ liệu vi phạm có cấu trúc để hậu kiểm hay truy xuất trách nhiệm."

### Slide 03 — Research Objectives: 5 Mục tiêu Cốt lõi
- **Thời lượng dự kiến:** 50 giây
- **Lời trình bày gợi ý:**  
  "Từ thực trạng đó, đề tài xây dựng 5 khối mục tiêu gắn kết thành một chu trình khép kín:  
  Thứ nhất là **AI-based PPE Detection** dùng mô hình nhẹ YOLO11s kết hợp cắt RoI thích nghi WG-SAHI và kiểm chứng màu HSV.  
  Thứ hai là **Real-time Safety Monitoring** hỗ trợ luồng RTSP, Webcam, Video qua WebSocket với cơ chế tách nhịp xử lý AI.  
  Thứ ba là **Hazard & Violation Identification** gắn định danh Track ID, lọc nhấp nháy 5 khung hình, bổ sung vùng cấm, máy móc cơ giới, tư thế ngã và khoảng cách va chạm TTC.  
  Thứ tư là **Centralized Violation Management** lưu PostgreSQL có dự phòng RAM, cảnh báo Telegram/Webhook chống SSRF và quy trình duyệt 4 trạng thái.  
  Và thứ năm là **Evidence-based Safety Analytics** xuất báo cáo Excel 3 sheet nhúng trực tiếp ảnh minh chứng cùng phân tích What-If theo OSHA 1926 và QCVN 18:2021/BXD."

### Slide 04 — Existing Market Solutions: Giải pháp Thương mại Hiện có
- **Thời lượng dự kiến:** 60 giây
- **Lời trình bày gợi ý:**  
  "Khi khảo sát thị trường quốc tế từ nguồn chính thức, chúng tôi phân tích bốn hệ thống tiêu biểu và hai hệ thống tham chiếu quy mô lớn.  
  - **Ailytics** (Singapore) nổi bật ở năng lực tái tạo độ sâu 3D một camera không cần LiDAR, triển khai tại 15 quốc gia và đạt ISO 27001.  
  - **TrueLook** (Hoa Kỳ) công bố kiến trúc chuẩn hóa trên Amazon SageMaker AI dùng YOLO11 với 3 pha huấn luyện đạt 80–90% mAP theo chuẩn OSHA.  
  - **VISion PPE** (Anh) gắn liền với tháp camera không dây và cổng sinh trắc học kiểm tra thẻ CSCS.  
  - **NeoBram** tập trung triển khai cục bộ và hàng đợi rà soát sự kiện chống mỏi cảnh báo.  
  Ngoài ra có **viAct 4S** (>500 công trường) và **Intenseye** (12+ PPE, đánh giá công thái học). Mọi thuộc tính chưa được hãng công bố công khai đều giữ nguyên nhãn **UNKNOWN**, không tự ý suy diễn thành NO."

### Slide 05 — Scientific Research & Related Works (2024–2026)
- **Thời lượng dự kiến:** 60 giây
- **Lời trình bày gợi ý:**  
  "Về nghiên cứu học thuật giai đoạn 2024–2026, tổng quan PRISMA 2020 của **Barlybayev et al. (2026)** khẳng định toàn ngành đang tồn tại khoảng cách **Lab-to-Field Gap**.  
  Các nghiên cứu như **Do & Pham (2026)** (SmartSafety ghép mũ–mặt), **Vo et al. (2025)** (19.456 ảnh đạt 89% mAP cho 1 lớp mũ), hay **Wang (2025)** và **Wang et al. (2026)** (YOLOv10 + Swin Transformer / ODConv / 4-scale head cho 5 lớp non-PPE) đã đạt tiến bộ rất tốt về thuật toán phát hiện trên ảnh tĩnh, nhưng hầu như chưa xây dựng Backend, Database hay vòng quy trình xử lý vi phạm.  
  Công trình gần với hệ thống tích hợp nhất là khung AIoT **Sentry** của **Hossam et al. (2026)** kết hợp ESP32, Flask, Firebase và Flutter, nhưng mới kiểm thử trên tập ảnh rất nhỏ 106 ảnh và chưa có cơ chế lọc Hysteresis hay quy trình hậu kiểm HSE."

### Slide 06 — Research Gap: Từ AI Model đến Hệ thống
- **Thời lượng dự kiến:** 50 giây
- **Lời trình bày gợi ý:**  
  "Slide này minh họa khoảng trống cốt lõi mà đề tài giải quyết. Phần lớn nghiên cứu AI dừng ở **Bước 1: AI Detection**. Nhưng ngoài công trường, từ việc phát hiện một khung hình có lỗi đến một quyết định xử lý an toàn là chuỗi **7 bước liên thông**: AI Detection → Safety Rule Engine → Violation Event (Track ID & Hysteresis) → PostgreSQL Database → Alert → Human Review → Analytics.  
  Nếu thiếu Track ID và lọc thời gian, một công nhân đứng 30 giây sẽ gây bão hàng trăm cảnh báo lặp. Nếu thiếu Database và màn hình rà soát báo giả, kỹ sư HSE không thể lọc nhiễu hay xuất biên bản đối chứng."

### Slide 07 — Proposed System Overview: Tổng quan Hệ thống Đề xuất
- **Thời lượng dự kiến:** 50 giây
- **Lời trình bày gợi ý:**  
  "AI Safety Monitor được xây dựng như một nền tảng Edge-First Web Platform gồm khoảng **8.100 dòng Python** và **3.200 dòng React 19**, vượt qua **43/43 Unit tests trong 0,896 giây**. Hệ thống hướng tới Ban chỉ huy và kỹ sư HSE công trường vừa & nhỏ tại Việt Nam, phù hợp chạy LAN cho 1–4 camera trên mỗi node GPU.  
  Ở bên phải, chúng tôi giữ nguyên khung đánh dấu `[INSERT ACTUAL PROJECT SCREENSHOT]` cho giao diện Daylight Command Matrix (`frontend/src/App.jsx`), thay vì sử dụng ảnh Dark Mode v1 cũ hay ảnh mockup giả lập, nhằm giữ tuyệt đối tính minh bạch học thuật."

### Slide 08 — System Architecture: Kiến trúc & Kiểm toán Sai lệch
- **Thời lượng dự kiến:** 75 giây
- **Lời trình bày gợi ý:**  
  "Kiến trúc thực tế chạy 9 mắt xích từ đầu vào RTSP/MP4 qua OpenCV Frame Grabber tách nhịp AI (`Cached HUD < 1ms`), đi qua tầng suy luận đa mô hình, Tracker 5 khung hình hysteresis, đóng gói sự kiện có Cooldown chống trùng, ghi PostgreSQL 15 (tự chuyển RAM nếu DB gián đoạn), phục vụ qua 18 HTTP API và WebSocket của FastAPI tới React 19.  
  Ở phần dưới slide, tôi báo cáo thẳng **3 sai lệch giữa tài liệu thiết kế ban đầu và mã nguồn chạy thật**: thứ nhất, DDL trong `src/main.py:278-308` hiện tạo 1 bảng `violations` (9 cột) chứ chưa tạo đủ 7 bảng như ERD; thứ hai, `YOLOWorld` bị tắt cứng ở `main.py:109` và `relsgg` chạy chế độ fallback hình học; thứ ba, khoảng cách vẫn dùng tỷ lệ cứng `0,015 px/m` và API chưa có xác thực RBAC."

### Slide 09 — AI Computer Vision Pipeline
- **Thời lượng dự kiến:** 65 giây
- **Lời trình bày gợi ý:**  
  "Thay vì làm nặng mạng nơ-ron gốc khiến giảm tốc độ, pipeline thị giác giữ mô hình cơ sở **YOLO11s (`6,57 ms/ảnh`)** và giải bài toán góc cao theo hướng kỹ thuật hệ thống: cứ mỗi 5 chu kỳ AI, **WG-SAHI** gom cụm người kích thước `32–320 px` thành tối đa 4 ô crop phóng đại `2,1×`, kết hợp **kiểm chứng màu HSV** theo vùng giải phẫu đầu (`>= 0,28`) và thân (`>= 0,24`).  
  Sau đó `RobustViolationTracker` gắn Track ID và dùng bộ đệm `deque(maxlen=5)` lọc nhấp nháy trước khi kết hợp khung xương Pose 17 khớp, máy móc lọc bởi `CLIP ViT-B/32` và tính `TTC`. Hai ảnh phía dưới là kết quả đầu ra thật ngày 15/11/2026 trên góc cao (`#573 thiếu áo`) và tương tác máy xúc (`TTC 1.8S`)."

### Slide 10 — System Interface & Key Features
- **Thời lượng dự kiến:** 60 giây
- **Lời trình bày gợi ý:**  
  "Về mặt giao diện người dùng và nghiệp vụ phần mềm: 3 luồng màn hình gồm **Live Monitoring (1x1–3x2)**, **Violation Drawer 368px (hậu kiểm 4 trạng thái)** và **Export/What-If Modals (Excel 3 sheet nhúng ảnh 140×86px)** đã hoàn chỉnh cả Frontend, Backend và Database.  
  Tuy nhiên bảng kiểm toán bên phải nêu rõ những phần mới hoàn thiện một phần hoặc đang là Prototype: biểu đồ WRI và công cụ vẽ Zone Polygon đa giác mới có API chứ chưa có UI vẽ; mô-đun rơi dụng cụ/giàn giáo còn trạng thái Prototype kèm lỗi truyền tham số tại `src/main.py:1194-1207`; và chức năng đăng nhập/phân quyền RBAC vẫn ở trạng thái Planned."

### Slide 11 — Experimental Results & Error Diagnosis
- **Thời lượng dự kiến:** 80 giây
- **Lời trình bày gợi ý:**  
  "Toàn bộ kết quả thực nghiệm trên slide được đo nội bộ trên GPU **NVIDIA RTX 2060 SUPER**.  
  Ở biểu đồ bên trái trên **517 ảnh Roboflow Test**, 3 lớp PPE cốt lõi (`boots`, `vest`, `helmet`) đạt rất cao ở mức **96,67% mAP@50**. Tuy nhiên, các lớp thiếu hoặc chi tiết nhỏ sụt giảm mạnh — như `no-boots` chỉ đạt **14,2%** (95% bị nhầm thành `boots`), `no-helmet` **35,0%** (55% lọt nền), kéo trung bình 10 lớp xuống **54,43%**.  
  Trên **5 video (1.783 khung hình)**, chuỗi xử lý đầy đủ đạt **26,6 FPS** (`37,5 ms`), bắt công nhân trên góc cao `42926.mp4` được **4.569 lượt** — gấp **101,5 lần** so với bản tái lập Pose+Track (45 lượt) — và giảm **94,97%** bão cảnh báo so với Raw YOLO (từ 596 xuống 30). *(Lưu ý: giá trị Raw YOLO trên `42926.mp4` được chuẩn hóa đúng là **142 lượt PPE** theo file `benchmark_comparison_results.json` thay vì con số 190 gõ nhầm ở một đoạn tóm tắt trong báo cáo).*  
  Cuối cùng, ảnh góc dưới phải ghi nhận ca báo động giả thật (`#86` cúi người bị nhận nhầm `FALLEN`, cần trục xa gán `[MAY XUC]`), và nhấn mạnh đây là số đo phòng lab nội bộ, không đồng nhất với hiệu năng công trường 24/7."

### Slide 12 — Commercial System Comparison
- **Thời lượng dự kiến:** 55 giây
- **Lời trình bày gợi ý:**  
  "Khi đặt cạnh 4 giải pháp thương mại, ma trận tuân thủ nghiêm ngặt quy tắc **không biến `UNKNOWN` thành `NO`**. Rõ ràng các hệ thống thương mại vượt trội về độ chín thực địa đa quốc gia, đo sâu 3D một camera như Ailytics hay độ tin cậy các lớp găng tay, giày bảo hộ.  
  Điểm tạo khác biệt ngách của AI Safety Monitor là **tiềm năng triển khai nội bộ mạng LAN On-premise (100% chủ quyền dữ liệu)** so với các giải pháp Cloud-native như TrueLook, và **bản địa hóa tiếng Việt tích hợp trực tiếp chuẩn QCVN 18:2021/BXD**."

### Slide 13 — Scientific Research Comparison
- **Thời lượng dự kiến:** 55 giây
- **Lời trình bày gợi ý:**  
  "Đối chiếu với các nghiên cứu khoa học 2025–2026 không xoay quanh so sánh đơn thuần mô hình YOLO, mà đánh giá mức độ phần mềm vận hành: 4 trong 5 nghiên cứu tiêu biểu không có Backend/Database/Reporting; còn Sentry của Hossam et al. (2026) dù có Flask/Firebase/Flutter nhưng thiếu chống trùng lặp cảnh báo theo Hysteresis và luồng duyệt trạng thái HSE. Do đó, lợi thế đã kiểm chứng của đồ án là tính đầu–cuối phần mềm và khả năng bắt mục tiêu góc cao, trong khi khoảng trống đã xác định là chất lượng dataset 5 lớp non-PPE kém hơn Wang (2025/2026)."

### Slide 14 — Strengths & Limitations
- **Thời lượng dự kiến:** 50 giây
- **Lời trình bày gợi ý:**  
  "Tổng hợp cân bằng 6 ưu điểm và 6 hạn chế có căn cứ: Hệ thống mạnh ở luồng phần mềm khép kín (43/43 Unit tests), tiềm năng chạy LAN không gửi video ra ngoài, tiếng Việt gắn QCVN 18:2021, xuất Excel nhúng ảnh và lọc bão cảnh báo. Song song đó, hệ thống còn mất cân bằng lớp phụ, báo giả khi công nhân cúi người, mới kiểm thử 1 GPU trên video tĩnh, thiếu Auth/RBAC, một số mô-đun hazard chưa hoàn chỉnh và chưa trải qua thử nghiệm thực địa dài ngày."

### Slide 15 — Technical Feasibility Assessment
- **Thời lượng dự kiến:** 50 giây
- **Lời trình bày gợi ý:**  
  "Đánh giá 5 chiều khả thi giúp trả lời dứt khoát: **hệ thống có tính khả thi kỹ thuật ở quy mô Prototype và thí điểm nội bộ 1–4 camera trên 1 GPU**, đáp ứng khoảng 70% luồng nghiệp vụ cốt lõi cho kiểm soát mũ và áo tại điểm cố định như cổng công trường hay kho bãi. Tuy nhiên, vì thiếu RBAC, thiếu hiệu chỉnh tọa độ 3D, chưa tối ưu TensorRT đa luồng lớn và chưa có pilot công trường 30–60 ngày, **hệ thống chưa đủ bằng chứng để khẳng định sẵn sàng thương mại hóa quy mô lớn**."

### Slide 16 — Development Roadmap (3 Phases)
- **Thời lượng dự kiến:** 45 giây
- **Lời trình bày gợi ý:**  
  "Lộ trình khắc phục chia làm 3 bước thực tế:  
  - **Ngắn hạn:** Bổ sung dữ liệu lớp yếu, vá lỗi `detect_tool_drop_hazards` ở `src/main.py:1194-1207`, thêm xác nhận chuỗi thời gian tránh báo nhầm `FALLEN` khi cúi người, và bổ sung JWT/RBAC.  
  - **Trung hạn:** Hoàn thiện giao diện vẽ Zone Editor, biểu đồ WRI, nhận diện ngã theo chuỗi khung xương LSTM và cơ chế nén/xóa ảnh cũ.  
  - **Dài hạn:** Chuyển sang TensorRT/FP16 tách GPU worker, hiệu chỉnh Homography đo mét thực và chạy Pilot 30–60 ngày tại công trường Việt Nam."

### Slide 17 — Conclusion: 4 Câu hỏi Trọng tâm
- **Thời lượng dự kiến:** 45 giây
- **Lời trình bày gợi ý:**  
  "Khép lại phần trình bày bằng 4 câu trả lời trực diện: hệ thống **khả thi ở quy mô prototype 1–4 camera**; **có giá trị ứng dụng rõ rệt** tại điểm kiểm soát mũ/áo cần ảnh đối chứng QCVN 18:2021; **tạo khác biệt** ở chuỗi phần mềm đầu–cuối và WG-SAHI + On-premise; và **cần hoàn thiện dữ liệu lớp phụ, RBAC, Homography, TensorRT cùng Pilot thực địa** trước khi thương mại hóa. Đúng với tinh thần: *From AI Detection to Integrated Workplace Safety Management*."

### Slide 18 — References & Q&A
- **Thời lượng dự kiến:** 15 giây + Phần hỏi đáp Hội đồng
- **Lời trình bày gợi ý:**  
  "Trên đây là toàn bộ tài liệu khoa học có DOI xác thực, nguồn sản phẩm thương mại và quy chuẩn an toàn tham chiếu trong đề tài. Em xin trân trọng cảm ơn Quý thầy cô đã lắng nghe và rất mong nhận được ý kiến góp ý, câu hỏi phản biện từ Hội đồng."

---

## Phần B — Danh sách Hình ảnh Còn Thiếu Cần Chụp / Bổ sung Trước Bảo vệ

| STT | Slide áp dụng | Nội dung hình cần chèn | Nguồn lấy / Cách tạo chuẩn | Mức độ ưu tiên |
| :-: | :-: | :--- | :--- | :--- |
| **1** | **Slide 07 & Slide 10 (Card 1)** | Ảnh chụp toàn màn hình Giao diện **Daylight Command Matrix** đang chạy thực tế (Navbar Telemetry + Grid 2x2 hoặc Tiêu điểm có HUD + Toolbar bật/tắt 5 quy định PPE) | Khởi chạy Docker / `uvicorn src.main:app` + `npm run dev` tại `i:\AI-Safety-Monitor`, mở trình duyệt thật và chụp màn hình (tuyệt đối không dùng ảnh Dark Mode v1 cũ hay mockup). | **BẮT BUỘC** (Ưu tiên số 1) |
| **2** | **Slide 10 (Card 2)** | Ảnh chụp **Violation Management Drawer (368px)** đang mở ở cạnh phải với bộ lọc Camera/Mức độ và 4 nút hậu kiểm (`Pending`, `Reminded`, `Penalized`, `False Positive`) | Chụp trực tiếp trên ứng dụng web khi đã phát sinh dữ liệu vi phạm từ video mẫu (`real_ppe_site_02.mp4` hoặc `42926-434300944.mp4`). | **BẮT BUỘC** |
| **3** | **Slide 10 (Card 3)** | Ảnh chụp **Export Report Modal** (chọn định dạng Excel 3 sheet / ZIP / CSV) hoặc **What-If Auditor Modal** chuẩn QCVN 18:2021/BXD, kèm 1 ảnh chụp 1 trang file Excel thật có nhúng thumbnail 140×86px | Mở modal trên web app + mở file `.xlsx` xuất ra từ API `/api/reports/export` để chụp đối chứng đầu ra thật. | **CAO** |
| **4** | **Slide 04** *(Tùy chọn)* | Ảnh chụp sản phẩm thật / sơ đồ kiến trúc chính thức của **Ailytics** (`ppe-walkway-view2.jpg`) và **TrueLook AWS** (`ml-19468-truelook-safety-arch.png`) | Chỉ sử dụng khi tải trực tiếp từ các URL chính thức đã liệt kê ở Mục 2 và Mục 9 của báo cáo nghiên cứu, có ghi rõ dòng trích nguồn dưới ảnh. **Không tự vẽ lại hoặc chụp cắt sai ngữ cảnh.** | *Tùy chọn (Khuyến nghị nếu muốn trực quan thêm ở Slide 04)* |
| **5** | **Slide 08** *(Tùy chọn)* | Ảnh chụp biểu đồ kiến trúc hoặc màn hình `docker ps` / Swagger `/docs` 18 APIs đang chạy | Chụp terminal hoặc trình duyệt local `/docs` khi hệ thống chạy (bổ sung minh chứng phần backend nếu Hội đồng hỏi kỹ thuật). | *Tham khảo Q&A* |

---

## Phần C — Lưu ý Kỹ thuật Về Font chữ & Đính chính Dữ liệu

1. **Font chữ hiển thị trên Windows/PowerPoint:** Bộ đề bài đề xuất `Inter` và `JetBrains Mono`, tuy nhiên môi trường Windows cục bộ hiện chưa cài hai font này. Bộ slide đã được cấu hình chuẩn hóa tối đa 2 họ font cài sẵn hệ thống là **`Segoe UI`** (Tiêu đề & Nội dung, hỗ trợ chuẩn bảng mã Unicode dấu tiếng Việt) và **`Consolas`** (Nhãn kỹ thuật, thông số mô hình & mã lỗi) để đảm bảo không vỡ dấu tiếng Việt và căn lề ổn định khi trình chiếu. Nếu máy trình chiếu có cài sẵn `Inter` và `JetBrains Mono`, người dùng có thể cập nhật hai hằng số `FONT_MAIN` / `FONT_MONO` và build lại.
2. **Đính chính số liệu đồng nhất (`142` vs `190`):** Ở một đoạn tóm tắt trong báo cáo markdown có ghi nhầm Pipeline 1 bắt `190` lượt PPE trên `42926-434300944.mp4`. Đối chiếu trực tiếp với `reports/benchmark_comparison_results.json` (`"p1_ppe_dets": 142`), `scripts/generate_real_evidence_images.py` và ảnh `evidence_01_high_angle_cctv_comparison.jpg`, giá trị thực tế là **`142` lượt PPE**. Toàn bộ bộ slide và kịch bản đã dùng giá trị chính xác **`142`**.
