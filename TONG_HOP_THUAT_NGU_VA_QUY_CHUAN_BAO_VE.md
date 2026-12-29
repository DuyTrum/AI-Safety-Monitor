# Cẩm Nang Giải Thích Thuật Ngữ Chuyên Ngành & Tiêu Chuẩn/Quy Chuẩn Bảo Vệ Đồ Án

> **Tài liệu tra cứu nhanh phục vụ thuyết trình & hỏi đáp Hội đồng**
> - **Đề tài:** AI Safety Monitor — Hệ thống Giám sát và Cảnh báo An toàn Lao động tại Công trường Xây dựng bằng Thị giác Máy tính
> - **Sinh viên:** Dương Tuấn Duy (`2224802010787` · `D22CNTT03`)
> - **Bám sát 100% nội dung Slide:** `report_output/05_DuongTuanDuy_2224802010787.pptx` và mã nguồn thực tế trong `src/`.

---

## 0. Bản Đồ Tra Cứu Nhanh Theo Từng Slide (1 → 10)

| Slide | Các từ chuyên môn & quy chuẩn xuất hiện trên Slide | Xem chi tiết tại |
| :--- | :--- | :--- |
| **Slide 1** | `PPE`, `mAP@50`, `Unit Tests` | Mục 1.5, Mục 3.1, Mục 4.7 |
| **Slide 2** | `4 nhóm rủi ro OSHA`, `QCVN 18:2021`, `PPE 10 lớp`, `DVR 6s`, `HSE`, `640px / 8–15 px` | Mục 1.1, Mục 1.2, Mục 1.5, Mục 4.2 |
| **Slide 3** | `YOLO11`, `CUDA`, `Màu HSV`, `CLIP`, `FastAPI / REST API / WebSocket`, `Heatmap`, `Dự phòng RAM`, `Docker Compose` | Mục 2.7, Mục 2.8, Mục 4.3, Mục 4.4 |
| **Slide 4** | `Tách nhịp Stride 1/3`, `HUD đệm`, `WG-SAHI`, `IoU`, `HSV + YCrCb`, `TTC`, `WRI`, `FMEA`, `JWT + RBAC`, `Audit Log SHA-256`, `VLM` | Mục 2, Mục 4 |
| **Slide 5** | `WG-SAHI`, `HSV`, `CLIP lọc báo nhầm`, `YOLO11n-Pose`, `TTC & WRI`, `Track ID`, `Hysteresis 5 khung`, `Cooldown 15 giây`, `VRAM` | **Mục 2.1 → 2.9**, Mục 3.3 |
| **Slide 6** | `mAP@50`, `mAP@50-95`, `Lệch lớp 36:1`, `Batch = 16`, `Epochs` | Mục 3.1, Mục 3.2, Mục 3.3 |
| **Slide 7** | `GT (Ground Truth)`, `F1-Score`, `Bão cảnh báo (-95%)`, `Nhấp nháy (-33,7%)`, `FPS ngoại tuyến vs LIVE WebSocket` | Mục 3.2, Mục 3.3 |
| **Slide 8** | `Viền đỏ ISO`, `DVR 6s (WebP 3s trước/sau)`, `Webhook` | Mục 1.3, Mục 4.2 |
| **Slide 9** | `Bản đồ nhiệt (Gaussian Heatmap)`, `Vùng cấm đa giác (Geofencing)`, `What-If (OSHA/QCVN)`, `RBAC & Audit Log` | Mục 1.1, Mục 1.2, Mục 4.4, Mục 4.5 |
| **Slide 10** | `SSRF`, `TensorRT`, `Docker GPU vs CPU`, `Alembic` | Mục 4.6 |

---

## 1. Tổng Hợp Toàn Bộ Tiêu Chuẩn & Quy Chuẩn Trong Bài (Cần Nhớ Khi Thuyết Trình)

Khi Hội đồng hỏi *"Em dựa vào quy định hay tiêu chuẩn an toàn nào để thiết kế luật cảnh báo?"*, bạn trả lời gọn bằng **2 trụ cột pháp lý chính (`OSHA` quốc tế + `QCVN 18:2021/BXD` Việt Nam)** và **1 chuẩn hiển thị giao diện (`ISO 3864`)** dưới đây:

### 1.1. `OSHA` & "4 nhóm rủi ro OSHA" (Slide 2 & Slide 9)
* **Tên đầy đủ:** *Occupational Safety and Health Administration* — **Cơ quan Quản lý An toàn và Sức khỏe Nghề nghiệp Hoa Kỳ** (bộ tiêu chuẩn an toàn xây dựng nổi tiếng nhất thế giới là **OSHA 29 CFR Part 1926**).
* **"4 nhóm rủi ro OSHA" (*OSHA Construction Focus Four / Fatal Four*) là gì?**
  Theo thống kê dịch tễ tai nạn xây dựng của OSHA/BLS, **60–65% tổng số ca tử vong trên công trường** bắt nguồn từ đúng **4 nhóm tai nạn chí mạng** sau:
  1. **Ngã cao (*Falls* — ~36,5%):** Ngã từ giàn giáo, mép sàn, mái cao không có lan can hoặc dây đai an toàn.
  2. **Bị vật rơi / xe đâm va (*Struck-by Object* — ~15,4%):** Bị dụng cụ, gạch đá rơi trúng đầu hoặc bị xe cơ giới công trường va quẹt.
  3. **Kẹp / Đè nén (*Caught-in / Between* — ~7,3%):** Bị kẹp vào điểm mù giữa xe xúc/xe nâng với tường, hoặc sạt lở hố móng vùi lấp.
  4. **Điện giật (*Electrocution* — ~7,2%):** Chạm dây điện trần, rò điện máy thi công hoặc cháy nổ tia lửa hàn.
* **Các điều khoản `OSHA 1926` cụ thể được trích dẫn tự động trong module `What-If` (`src/modules/whatif_auditor.py`):**
  * `OSHA 1926.100`: Trang bị bảo vệ đầu (Mũ bảo hộ công nghiệp).
  * `OSHA 1926.451(h)`: Bảo vệ chống vật rơi từ giàn giáo.
  * `OSHA 1926.501(b)(1)`: Bảo vệ chống rơi ngã khi làm việc trên cao.
  * `OSHA 1926.600 & 1926.601`: An toàn phương tiện & máy móc cơ giới thi công (điểm mù, cắt ngang đầu xe).
  * `OSHA 1926.651`: An toàn đào đất, hào rãnh và hố móng sâu.
  * `OSHA 1926.50`: Quy định sơ cấp cứu y tế khẩn cấp trong "thời gian vàng" khi công nhân té ngã bất động.
  * `OSHA 1926.150`: Phòng cháy chữa cháy công trường.
* **Câu nói ngắn gọn khi thuyết trình:**
  > *"Đề tài tập trung vào nhóm rủi ro gây ra hơn 60% tai nạn tử vong theo thống kê OSHA Focus Four — đặc biệt là ngã cao, vật rơi trúng đầu và va chạm xe cơ giới."*

---

### 1.2. Chuẩn `QCVN 18:2021/BXD` (Slide 2 & Slide 9)
* **Tên đầy đủ:** **Quy chuẩn kỹ thuật quốc gia về An toàn trong thi công xây dựng**, do **Bộ Xây dựng Việt Nam** ban hành năm 2021 (văn bản pháp lý **bắt buộc áp dụng** tại mọi công trường xây dựng ở Việt Nam).
* **Các mục cụ thể được ánh xạ trực tiếp vào hệ thống:**
  * **Mục 2.1 (Phương tiện bảo vệ cá nhân):** Bắt buộc đội mũ bảo hộ cài quai, mặc áo phản quang, đi giày/ủng bảo hộ đúng khu vực thi công.
  * **Mục 2.2 (Làm việc trên cao `>= 2,0m`):** Tại Việt Nam, làm việc từ độ cao **2 mét trở lên** bắt buộc phải có lan can bảo vệ hoặc đeo dây đai an toàn móc vào điểm neo độc lập (đây là mốc `height_m >= 2.0` trong hàm tính rủi ro của code).
  * **Mục 2.6.4 (Giàn giáo & Chống vật rơi):** Bắt buộc có ván chắn chân giàn giáo (cao tối thiểu `150 mm`) và lưới hứng vật rơi.
  * **Mục 1.4:** Tổ chức sơ cấp cứu y tế tại hiện trường.
  * **Mục 2.17:** Phòng chống cháy nổ khi hàn cắt, sinh lửa.
* **Câu nói ngắn gọn khi thuyết trình:**
  > *"Mọi kịch bản cảnh báo và khuyến nghị xử lý trong hệ thống đều được đối chiếu song song giữa chuẩn quốc tế OSHA 1926 và Quy chuẩn Quốc gia QCVN 18:2021 của Bộ Xây dựng Việt Nam."*

---

### 1.3. Chuẩn `ISO` & `TCVN` xuất hiện trên Slide 8 và trong Code
* **`ISO 3864` ("Viền đỏ ISO" ở Slide 8 & `DESIGN.md`):**
  * Là **Tiêu chuẩn Quốc tế về Màu sắc và Tín hiệu An toàn Công nghiệp**.
  * Áp dụng trên giao diện Web để người trực camera nhận biết trạng thái trong **chưa tới 0,5 giây** mà không cần đọc chữ:
    * **Xanh lá (`#059669`):** An toàn / Đang tuân thủ tốt.
    * **Vàng cam (`#d97706`):** Cảnh báo sớm nguy cơ tiềm ẩn (sắp bước vào vùng cấm, đứng gần máy móc).
    * **Đỏ (`#e11d48`):** Vi phạm trực tiếp — lập tức bật **viền đỏ chuẩn ISO** bao quanh ô camera có sự cố.
* **`EN ISO 20471`:** Tiêu chuẩn quốc tế về trang phục bảo hộ có độ hiển thị/phản quang cao (áo phản quang công trường).
* **`TCVN 6407`:** Tiêu chuẩn Việt Nam về mũ an toàn công nghiệp (kiểm định khả năng hấp thụ xung lực va đập; xương sọ người nứt ở ngưỡng động năng khoảng `~50 Joules`).

---

### 1.4. Các thuật ngữ Quản trị An toàn viết tắt khác (`PPE`, `HSE`, `FMEA`)
* **`PPE` (*Personal Protective Equipment*):** **Trang bị bảo hộ cá nhân**. Trong bài gồm 5 món đồ bảo hộ tạo thành **10 lớp nhận diện** (5 lớp *có mang*: `helmet`, `vest`, `boots`, `gloves`, `goggles` và 5 lớp *thiếu*: `no-helmet`, `no-vest`, `no-boots`, `no-gloves`, `no-goggles`).
* **`HSE` (*Health, Safety, and Environment*):** Bộ phận / Kỹ sư chuyên trách **Sức khỏe – An toàn – Môi trường** tại công trường (đối tượng người dùng chính của phần mềm này).
* **`FMEA` (*Failure Mode and Effects Analysis* — Slide 4):** Phương pháp **Phân tích dạng sai lỗi và hậu quả**. Trong module **What-If**, hệ thống dùng hàm xác suất **Logit FMEA** kết hợp vật lý (`E = m·g·h` tính ra Joule) để trả lời: *"Nếu lỗi vi phạm này không xử lý ngay thì xác suất xảy ra tai nạn là bao nhiêu %, va đập mạnh cỡ nào và phải làm gì lập tức?"*.

---

## 2. Giải Thích Ngắn Gọn, Dễ Hiểu Các Thuật Ngữ Lõi AI (Slide 4 & Slide 5)

### 2.1. `WG-SAHI` (*Worker-Guided Adaptive Slicing*) — Cắt & phóng đại vùng ảnh theo vị trí công nhân
* **Vấn đề:** Video CCTV công trường quay góc cao `1080p`/`2K`, khi đưa vào YOLO thường bị thu nhỏ về `640px` khiến chiếc mũ bảo hộ trên đầu công nhân chỉ còn **8–15 pixel** → YOLO thuần bỏ sót hoàn toàn (`0 người` ở Frame #120).
* **SAHI gốc (*Slicing Aided Hyper Inference*) làm gì và tại sao yếu?** SAHI truyền thống cắt đều toàn bộ khung hình thành **6–12 ô lưới chồng lấn** ở mọi khung hình → phải chạy AI trên cả bầu trời, bãi đất trống nên cực kỳ nặng, làm tụt FPS thê thảm.
* **`WG-SAHI` của bạn cải tiến thế nào?** (Gồm **2 cải tiến kỹ thuật** rất rõ để trả lời phản biện):
  1. **Chỉ cắt có định hướng theo công nhân:** Dùng model phát hiện người để tìm vị trí công nhân trước → gom cụm các công nhân đứng xa và **chỉ cắt phóng đại đúng vùng ảnh gốc quanh cụm công nhân đó** (kích thước khoảng `2,1×` chiều cao người, giới hạn tối đa **2–4 mảnh/lần cắt**), hoặc cắt nửa thân trên với người đứng gần đang cúi người.
  2. **Cập nhật theo chu kỳ có bộ nhớ đệm:** Chỉ chạy cắt lát **5 chu kỳ AI một lần**, gộp kết quả bằng `NMS` rồi lưu đệm cho **4 chu kỳ xen giữa**.
* **Câu chốt dễ hiểu 10 giây:**
  > *"Thay vì cắt nát cả bức ảnh ra soi như SAHI gốc rất tốn GPU, WG-SAHI nhìn thấy công nhân ở đâu mới dùng 'kính lúp' cắt phóng đại đúng cụm công nhân ở đó và lưu đệm 5 chu kỳ, nên bắt được cả mũ nhỏ ở góc cao mà chỉ tốn 545 MB VRAM."*

---

### 2.2. `TTC` (*Time-To-Collision*) — Thời gian dự kiến đến khi va chạm
* **Hiểu nôm na:** Là con số đếm ngược xem **"Còn mấy giây nữa thì xe cơ giới và công nhân đụng nhau nếu cả hai giữ nguyên hướng và tốc độ hiện tại?"**.
* **Cách tính trong hệ thống (`src/modules/relation_engine.py`):**
  * Từ lịch sử di chuyển của từng `Track ID`, hệ thống tính vector vận tốc của người và xe cơ giới, suy ra vận tốc áp sát (*Closing Speed*).
  * Công thức: **`TTC = Khoảng cách hiện tại / Tốc độ áp sát`**.
  * **Ngưỡng cảnh báo:** Khi **`TTC <= 3,5 giây`**, hệ thống lập tức phát cảnh báo nguy cấp *"Sắp va chạm xe cơ giới"* để dừng xe trước khi tai nạn xảy ra. (Tương tự, quỹ đạo người đi hướng vào vùng cấm cũng được dự báo trước `1,5 – 3,0 giây`).

---

### 2.3. `WRI` (*Dynamic Worker Risk Index*) — Chỉ số Rủi ro Động của Công nhân
* **Hiểu nôm na:** Là **"thang điểm nguy hiểm thời gian thực từ 0 đến 100"** chấm riêng cho từng công nhân đang xuất hiện trên màn hình (thay vì chỉ báo rời rạc có mũ hay không mũ).
* **Công thức tổng hợp 5 nhóm trọng số (`src/modules/risk_predictor.py`):**
  * `20%` Thiếu trang bị bảo hộ PPE (`no-helmet`, `no-vest`...)
  * `25%` Tư thế nguy hiểm / Té ngã (từ khớp xương Pose)
  * `25%` Rủi ro độ cao & giàn giáo
  * `15%` Đang xâm nhập vùng cấm
  * `15%` Quỹ đạo di chuyển sắp đi vào vùng nguy hiểm (+ cộng hưởng nếu đứng trong điểm mù xe cơ giới / dưới tải cẩu).
  * *(Luật khẩn cấp: Nếu phát hiện **té ngã nằm bất động** hoặc **trên giàn giáo cao không dây đai**, điểm WRI tự động kéo thẳng lên `>= 90` điểm).*
* **3 cấp màu phân loại:**
  * `0 – 34 điểm`: **An toàn (Xanh)** — Tiếp tục quan sát.
  * `35 – 69 điểm`: **Cảnh giác (Vàng)** — Nhắc nhở kiểm tra.
  * `70 – 100 điểm`: **Nguy cấp (Đỏ)** — Can thiệp dừng thi công ngay.

---

### 2.4. `Track ID` (Định danh theo dõi đối tượng — *Multi-Object Tracking*)
* **Hiểu nôm na:** Video có 25–30 khung hình mỗi giây. Nếu không có `Track ID`, AI sẽ tưởng anh công nhân không đội mũ ở giây thứ 1 và giây thứ 2 là... hàng chục người khác nhau và bắn hàng chục cảnh báo trùng lặp!
* **Cách hoạt động (`src/utils/tracker.py`):** Bộ `RobustViolationTracker` so khớp vị trí hộp giữa các khung liên tiếp bằng độ chồng lấp **`IoU > 0,2`** và khoảng cách tâm **`<= 120 pixel`** để cấp cho mỗi công nhân một mã số cố định (ví dụ `#1`, `#2`) suốt thời gian họ ở trong khung hình.

---

### 2.5. `Hysteresis` / `Hysteresis 5 khung` (*Temporal Hysteresis*) — Bộ lọc trễ ổn định đa khung
* **Hiểu nôm na ("Hysteresis" nghĩa là gì?):** Trong kỹ thuật điều khiển, *Hysteresis* là **cơ chế tạo độ trễ/quán tính để trạng thái không bị bật-tắt nhấp nháy liên tục** khi tín hiệu chập chờn quanh ngưỡng.
* **Tại sao cần trong bài?** Khi công nhân quay nghiêng đầu hoặc bị thanh giàn giáo che khuất chiếc mũ trong `1–2 khung hình` (chỉ ~0,1 giây), YOLO đơn lẻ sẽ nhảy nhãn loạn xạ: *Có mũ → Thiếu mũ → Có mũ* (gọi là hiện tượng **nhấp nháy nhãn / flicker**).
* **Cách chạy trong code (`src/modules/worker_association.py`):**
  * Với mỗi `Track ID`, hệ thống lưu hàng đợi lịch sử **5 khung hình gần nhất** (`deque(maxlen=5)`).
  * Điểm có PPE mang dấu dương (`+`), thiếu PPE mang dấu âm (`-`). Hệ thống lấy trung bình và đếm phiếu bầu trên cả 5 khung: phải thiếu PPE ổn định vượt ngưỡng qua nhiều khung mới chốt là vi phạm.
* **Hiệu quả thực nghiệm (Slide 7):** Giảm **33,7% số lần nhấp nháy đảo nhãn** (từ `205` lần xuống `136` lần).

---

### 2.6. `Cooldown 15 giây` — Khóa giãn cách chống bão cảnh báo
* **Hiểu nôm na:** Sau khi hệ thống đã chốt anh `Công nhân #1` thiếu mũ, chụp ảnh bằng chứng và gửi Telegram rồi, nó sẽ kích hoạt thời gian **"nghỉ khóa" 15 giây** (`snapshot_cooldown = 15s`) đối với đúng lỗi đó của `#1` để không bắn tin nhắn dồn dập.
* **Hiệu quả kết hợp (`Track ID` + `Hysteresis 5 khung` + `Cooldown 15s`):** Giảm **95,0% bão cảnh báo** trên 5 video thực tế (từ `596` cảnh báo spam của Raw YOLO xuống chỉ còn `30` cảnh báo thực chất).

---

### 2.7. Xác thực màu `HSV` & `YCrCb`
* **`HSV` (*Hue – Saturation – Value*: Tông màu – Độ bão hòa – Độ sáng):** Khác với màu `RGB` rất dễ sai lệch khi trời nắng gắt hoặc vào bóng râm, không gian màu `HSV` tách riêng tông màu thực sự ra khỏi cường độ sáng. Hệ thống dùng `HSV` soi vào vùng ngực/đầu công nhân để kiểm chứng màu vàng chanh / cam dạ quang của áo bảo hộ, giúp bác bỏ các pha AI báo nhầm "thiếu áo".
* **`YCrCb`:** Không gian màu tách độ chói (`Y`) và sắc độ đỏ/xanh (`Cr`, `Cb`), phối hợp với `HSV` để phát hiện vùng tâm nhiệt của **ngọn lửa / tia lửa hàn**.

---

### 2.8. `CLIP` (`CLIP ViT-B/32`) — Màng lọc ngữ nghĩa chống báo nhầm máy móc
* **Hiểu nôm na:** Mô hình của OpenAI có khả năng đối chiếu **bức ảnh với câu mô tả văn bản**.
* **Ứng dụng trong bài:** Ngoài công trường có rất nhiều **xe rùa đẩy tay, đống cát, bạt nhựa** mà YOLO dễ nhìn nhầm thành xe cơ giới hạng nặng. Khi `YOLOv8s` phát hiện một ứng viên máy móc, hệ thống cắt vùng ảnh đó đưa qua `CLIP ViT-B/32` chấm điểm ngữ nghĩa offline; nếu khớp với xe rùa/vật tĩnh thì loại bỏ ngay, không báo nhầm nguy cơ va chạm xe cơ giới.

---

### 2.9. `YOLO11n-Pose`, `IoU` và `NMS`
* **`YOLO11n-Pose`:** Mô hình siêu nhẹ nhận diện **17 khớp xương cơ thể người** (đầu, vai, khuỷu, cổ tay, hông, gối, mắt cá...). Dùng để tính góc nghiêng cột sống (phát hiện **té ngã**, **cúi gập lưng**) và khoảng cách cổ tay lên tai (phát hiện **nghe điện thoại trong vùng nguy hiểm**).
* **`IoU` (*Intersection over Union*):** Độ chồng khít giữa 2 khung chữ nhật = `Diện tích phần giao / Diện tích phần hợp` (từ `0.0` đến `1.0`).
* **`NMS` (*Non-Maximum Suppression*):** Thuật toán loại bỏ các khung chữ nhật bị vẽ trùng lắp lên cùng một vật thể, chỉ giữ lại khung chuẩn nhất.

---

## 3. Giải Thích Các Chỉ Số Huấn Luyện & Thực Nghiệm (Slide 6 & Slide 7)

### 3.1. `AP@50`, `mAP@50` (`96,67%` vs `54,43%`) và `mAP@50-95` (`33,8%`)
* **`AP@50` (*Average Precision at IoU 0.50*):** Độ chính xác trung bình của **từng lớp riêng lẻ**, tính là nhận diện đúng vị trí khi khung AI vẽ trùng với khung nhãn gốc từ **50% trở lên** (ví dụ: Ủng `98,1%`, Áo `96,0%`, Mũ `95,9%`).
* **`mAP@50` (*mean Average Precision*):** Trung bình cộng `AP@50` của **nhiều lớp**:
  * **3 lớp PPE cốt lõi (`boots`, `vest`, `helmet`) đạt `96,67%`:** Vì dữ liệu dồi dào, hình khối và màu sắc rõ ràng.
  * **Toàn bộ 10 lớp đạt `54,43%`:** Vì kéo trung bình bởi các lớp nhỏ/hiếm như `no-gloves` (`8,4%`), `no-boots` (`14,2%`), `no-helmet` (`35,0%`).
* **`mAP@50-95` (`33,8%`):** Chỉ số khắt khe hơn — đo trung bình ở 10 ngưỡng trùng khít từ `50%` lên tới `95%` (lệch khung một chút cũng bị trừ điểm).

### 3.2. `GT`, `Precision`, `Recall`, `F1-Score` và `Lệch lớp 36:1`
* **`GT` (*Ground Truth*):** Nhãn chuẩn do con người gán thủ công để làm đáp án chấm điểm AI. (517 ảnh Test có GT đầy đủ; còn 5 video thực tế 1.783 khung chưa gán GT từng khung nên dùng để đo độ nhạy góc cao và tỷ lệ chống spam cảnh báo).
* **`Precision` (Độ chuẩn xác):** AI báo 100 ca thì đúng thật bao nhiêu ca *(càng cao càng ít báo giả)*.
* **`Recall` (Độ nhạy / Độ phủ):** Thực tế có 100 ca vi phạm thì AI bắt được bao nhiêu ca *(càng cao càng ít bỏ sót)*.
* **`F1-Score` (`78,41%` trên 517 ảnh):** Trung bình điều hòa cân bằng giữa `Precision` và `Recall` trên 5 lớp chính (`helmet`, `vest`, `boots`, `no-helmet`, `no-vest`).
* **`Lệch lớp 36:1` (*Class Imbalance*):** Trong 5.140 ảnh (21.585 nhãn), số lượng nhãn lớp phổ biến nhiều gấp **36 lần** lớp hiếm nhất — giải thích trung thực vì sao lớp hiếm có AP thấp.

### 3.3. `Batch = 16`, `FPS` (`26,6` vs `18–21`) và `VRAM` (`545,1 MB`)
* **`Batch = 16` (`6,57 ms`):** Đưa cùng lúc 16 ảnh vào GPU xử lý song song một lượt thì trung bình mỗi ảnh chỉ tốn `6,57 mili-giây`.
* **Phân biệt 2 con số `FPS` (*Frames Per Second* — Số khung hình/giây):**
  * **`26,6 FPS` (Ngoại tuyến / Offline):** Tốc độ khi bắt AI suy luận liên tiếp mọi khung hình trên 1 video mà không truyền qua mạng Web.
  * **`18–21 FPS/kênh` (Trực tiếp 4 camera WebSocket):** Tốc độ hiển thị mượt trên trình duyệt khi mở đồng thời 4 luồng camera nhờ cơ chế `Stride 1/3`.
* **`VRAM` (`545,1 MB`):** Dung lượng bộ nhớ card màn hình GPU sử dụng ở mức đỉnh khi nạp cả 5 mô hình AI cùng lúc (rất nhẹ, card phổ thông 4 GB – 8 GB chạy dư dả).

---

## 4. Giải Thích Các Thuật Ngữ Kiến Trúc Web, Bảo Mật & Hạ Tầng (Slide 4, 8, 9, 10)

### 4.1. `Tách nhịp Stride 1/3` & `HUD đệm (< 1 ms)` (Slide 4)
* **`HUD` (*Heads-Up Display*):** Lớp thông tin đồ họa vẽ đè lên khung hình camera (hộp khung người xanh/đỏ, mã `#ID`, thanh rủi ro `WRI`, đường viền vùng cấm).
* **`Stride 1/3`:** Thay vì bắt GPU chạy 5 mô hình AI ở cả 30 khung hình/giây cho mỗi camera (4 camera = 120 lần/giây gây nghẽn GPU), hệ thống **chỉ chạy AI ở khung thứ 1**, còn **khung thứ 2 và thứ 3** lấy tọa độ khung vừa lưu trong bộ đệm vẽ đè lên ảnh mới (chỉ tốn **dưới 1 mili-giây**). Mắt người xem vẫn thấy video trôi mượt `18–21 FPS/kênh` mà tải GPU giảm đi 3 lần.

### 4.2. `DVR 6s` & `Ring Buffer` (Slide 2, 4, 8)
* **`DVR` (*Digital Video Recorder*):** Cơ chế ghi băng bằng chứng sự cố tự động.
* **`Ring Buffer` (Bộ đệm vòng trên RAM):** Mỗi kênh camera luôn giữ cuốn chiếu các khung hình của **3 giây gần nhất** trong RAM (khung mới vào thì khung cũ quá 3 giây tự đẩy ra). Ngay khi phát hiện vi phạm tại giây `t = 0`, hệ thống lấy sẵn **3 giây trước đó (`-3s`)** ghép với **3 giây ghi tiếp theo (`+3s`)** xuất thành tệp ảnh động **WebP dài 6 giây**, giúp cán bộ HSE xem trọn vẹn ngữ cảnh trước và sau vi phạm để hậu kiểm báo giả.

### 4.3. `Lưu trữ lai (Hybrid Persistence: PostgreSQL 15 + Dự phòng RAM)` (Slide 3, 4)
* Hệ thống ưu tiên lưu dữ liệu bền vững vào hệ quản trị CSDL **PostgreSQL 15** (gồm **4 bảng**: `violations`, `users`, `refresh_tokens`, `audit_logs` và **11 chỉ mục `index`** tăng tốc tìm kiếm).
* **Dự phòng RAM (*In-Memory Fallback*):** Nếu kết nối PostgreSQL bị đứt hoặc chạy trên máy chưa bật DB, tầng `DatabaseManager` tự động chuyển sang bộ nhớ RAM nội bộ (giữ tối đa 1.000 vi phạm gần nhất) mà **không làm sập luồng giám sát camera**.

### 4.4. `Gaussian Heatmap` & `Vùng cấm Đa giác (Geofencing)` (Slide 4, 9)
* **`Gaussian Heatmap` (Bản đồ nhiệt không gian):** Chấm tọa độ mọi điểm xảy ra vi phạm lên mặt bằng khung hình camera và làm mượt bằng hàm phân phối chuẩn hình chuông (*Gaussian*), hiển thị thành vùng màu từ Xanh → Vàng → Đỏ rực để nhận diện ngay **"điểm đen" hay tái diễn vi phạm nhất**.
* **`Geofencing` (`pointPolygonTest`):** Hàng rào địa lý ảo. Người quản lý chấm từ 3 đỉnh trở lên để khoanh vùng đa giác bất kỳ (hố móng, vùng cẩu quay) và đặt giới hạn số người tối đa (`max_workers`). Backend dùng hàm hình học `cv2.pointPolygonTest` để biết chính xác chân công nhân vừa bước vào vùng cấm.

### 4.5. `JWT`, `RBAC 3 vai trò`, `Audit Log chuỗi băm SHA-256` và `VLM` (Slide 4, 9)
* **`JWT` (*JSON Web Token*):** Chuẩn mã thông báo xác thực có chữ ký số cấp sau khi đăng nhập (đi kèm `HttpOnly Refresh Cookie` chống đánh cắp phiên qua JavaScript).
* **`RBAC` (*Role-Based Access Control*):** Phân quyền chặt theo **3 vai trò**:
  1. `Admin`: Toàn quyền cấu hình AI, vẽ vùng cấm, quản lý người dùng, xem Audit Log.
  2. `Safety Officer` (Cán bộ HSE): Giám sát, duyệt xử lý vi phạm, xem DVR 6s, chạy What-If, xuất báo cáo.
  3. `Viewer` (Quản lý chỉ xem): Chỉ xem trực tiếp và xem thống kê, không thể chỉnh sửa hay xóa dữ liệu.
* **`Audit Log chuỗi băm SHA-256` (*Tamper-Evident Hash Chain*):** Nhật ký kiểm toán chỉ cho phép ghi nối tiếp (*append-only*). Mỗi bản ghi mới đều băm mật mã `SHA-256` gộp cả mã băm của bản ghi liền trước (`prev_hash` → `entry_hash`, nguyên lý tương tự chuỗi khối Blockchain). Nếu bất kỳ ai can thiệp sửa/xóa trực tiếp một dòng trong CSDL, nút **"Xác minh chuỗi băm"** sẽ phát hiện đứt gãy ngay tại dòng bị sửa.
* **`VLM` (*Vision-Language Model* — `Gemini 2.5 Flash`):** Mô hình AI đa phương thức nhìn được ảnh hiện trường và sinh phân tích tiếng Việt chuyên sâu cho tính năng **What-If**; khi mất mạng hoặc không cấu hình khóa API, hệ thống tự chuyển về **Offline Expert** (hệ chuyên gia nội bộ) nên luôn hoạt động 100%.

### 4.6. Ba thuật ngữ ở Slide 10 (Phần Hạn chế & Hướng phát triển — Rất dễ được hỏi!)
* **`SSRF` (*Server-Side Request Forgery*):** Lỗ hổng giả mạo yêu cầu phía máy chủ — xảy ra nếu người dùng nhập địa chỉ IP mạng nội bộ (như `http://127.0.0.1` hay `192.168.x.x`) vào ô URL Webhook hoặc luồng camera để dò quét mạng nội bộ của server. Cần siết danh sách trắng (*allowlist*) và chặn dải IP nội bộ khi lên môi trường thực tế (*production*).
* **`TensorRT`:** Bộ biên dịch tăng tốc suy luận AI chuyên dụng của **NVIDIA** (tối ưu hóa đồ thị mạng nơ-ron sang `FP16`/`INT8` trực tiếp cho nhân Tensor trên GPU NVIDIA), giúp tăng tốc gấp 2–4 lần so với PyTorch thuần để mở rộng từ **4 camera lên 16–32 camera/máy chủ**.
* **`Alembic`:** Công cụ quản lý phiên bản lược đồ cơ sở dữ liệu (*Database Schema Migration*) chuẩn công nghiệp cho Python/PostgreSQL, giúp nâng cấp thêm/sửa cột bảng an toàn qua từng phiên bản phần mềm mà không mất dữ liệu cũ.

### 4.7. `Unit Tests` (`61/61` trên Slide — `66/66` bản mới nhất)
* **Hiểu nôm na:** Là bộ kịch bản kiểm thử tự động bằng mã Python (`unittest` + `FastAPI TestClient`) tự chạy kiểm tra từng mô-đun (gắn PPE vào người, tính động năng vật lý, phân quyền RBAC, phát hiện sửa trộm chuỗi băm SHA-256...) đảm bảo toàn bộ logic phần mềm chạy đúng chuẩn 100% trước khi đóng gói.
