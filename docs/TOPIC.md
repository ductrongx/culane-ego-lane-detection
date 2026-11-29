# Đề tài: Phát hiện và phân đoạn ổ gà dưới bóng đổ trên ảnh camera xe khảo sát mặt đường

> **Một câu tóm tắt:** Từ ảnh camera gắn trên xe khảo sát, hệ thống tự động tìm và tô chính xác các ổ gà để đo mức độ hư hỏng của mặt đường, giúp cơ quan bảo trì biết **đoạn nào cần sửa trước** — và làm được điều đó ngay cả khi mặt đường có **bóng cây đổ xuống**, thứ khiến các phương pháp thông thường nhầm bóng thành ổ gà.

---

## 1. Lĩnh vực

**Giao thông – Khảo sát và bảo trì mặt đường.**

### Bối cảnh thực tế
- Cơ quan quản lý đường (ví dụ Sở GTVT ở Việt Nam, DNIT ở Brazil) phải theo dõi tình trạng hàng nghìn km đường để lên kế hoạch sửa chữa.
- Cách làm phổ biến: cho **xe khảo sát gắn camera** chạy dọc tuyến, chụp liên tục hàng chục nghìn ảnh mặt đường.
- **Vấn đề:** sau khi chụp, nhân viên phải **ngồi xem từng ảnh bằng mắt** để tìm và ghi nhận ổ gà → rất chậm, tốn công, dễ sót, kết quả phụ thuộc vào người xem.

### So sánh để dễ hình dung
| Hệ thống | Phát hiện cái gì | Để làm gì |
|---|---|---|
| Xe tự lái | Làn đường | Giữ xe chạy đúng làn |
| **Đề tài này** | **Ổ gà** | **Cơ quan bảo trì biết chỗ nào cần đi vá, vá cái nào trước** |

### Ai dùng, dùng để làm gì
- **Người dùng:** cơ quan / đơn vị bảo trì đường bộ.
- **Hành động sau khi có kết quả:** cử đội sửa chữa đến đúng đoạn đường, theo đúng thứ tự ưu tiên, chuẩn bị đúng lượng vật liệu.

---

## 2. Bài toán

### 2.1. Bài toán lõi (phần được chấm điểm)
**Phân đoạn ảnh nhị phân (binary image segmentation) ổ gà bằng kỹ thuật xử lý ảnh truyền thống** (không dùng mô hình deep learning dựng sẵn).

| | Mô tả |
|---|---|
| **Đầu vào** | 1 ảnh RGB từ camera gắn trên xe + mặt nạ vùng mặt đường (LANE do bộ dữ liệu cung cấp hoặc nhóm gán nhãn theo cùng quy ước) |
| **Đầu ra** | 1 mặt nạ đen trắng cùng kích thước ảnh: pixel **trắng = ổ gà**, **đen = không phải ổ gà** |

### 2.2. Vì sao phải "tô pixel" mà không chỉ vẽ khung chữ nhật?
- Với kỹ thuật truyền thống, muốn vẽ khung quanh ổ gà thì **vẫn phải phân đoạn trước** (phân ngưỡng → tìm contour → `boundingRect`). Khung chữ nhật chỉ là bước thêm sau phân đoạn.
- Khung chữ nhật **phóng đại diện tích**, nhất là với ổ gà dài hoặc nằm chéo → tính sai mức hư hỏng.
- Tô pixel cho **hình dạng và diện tích chính xác** → tính đúng % mặt đường hư hỏng.
- Từ kết quả tô pixel vẫn suy ra được khung chữ nhật → **báo cáo được cả hai loại metric** (mức pixel và mức đối tượng).

### 2.3. Hệ thống hoàn chỉnh (bài toán lõi nằm ở bước ② ③)

```
Ảnh camera xe
   │
   ▼
① Tiền xử lý ─────────── cắt vùng mặt đường (mặt nạ LANE), cắt vùng gần xe
   │
   ▼
② Khử ảnh hưởng bóng ─── ★ PHẦN XỬ LÝ THÁCH THỨC C (chuẩn hóa chiếu sáng)
   │
   ▼
③ Tô ổ gà (phân đoạn) ── ★ phân đoạn dựa trên kết cấu bề mặt → mặt nạ đen trắng
   │
   ▼
④ Làm sạch ───────────── hình thái học (mở/đóng), bỏ vùng quá nhỏ
   │
   ▼
⑤ Tách từng ổ gà ─────── thành phần liên thông → ổ gà #1, #2, #3…
   │
   ▼
⑥ Đo từng ổ gà ───────── diện tích, khung bao, vị trí trong làn
   │
   ▼
⑦ Xếp mức độ ─────────── nhỏ / vừa / lớn theo diện tích
   │
   ▼
⑧ Tổng hợp theo tuyến ── gộp các ảnh cùng tuyến đường (mã bang + số tuyến trong tên file)
   │
   ▼
Báo cáo: "Tuyến 386 – bang RS: 12 ổ gà, 3,2% mặt đường hư hỏng → ưu tiên sửa cao"
```

### 2.4. Đầu ra cuối cùng cho người dùng
1. **Ảnh kết quả:** ổ gà được tô màu và đánh số.
2. **Bảng thống kê từng ảnh:** số ổ gà, diện tích từng ổ gà, % mặt đường hư hỏng, mức độ.
3. **Bảng xếp hạng tuyến đường:** tuyến nào hư hỏng nhiều nhất → cần sửa trước.

### 2.5. Phân vai các bước
| Bước | Vai trò trong bài | Mức đầu tư |
|---|---|---|
| **② ③** | **Trọng tâm:** xử lý thách thức C; dùng cho lý thuyết, E1–E4, dự đoán điểm gãy | **Cao nhất** |
| ① ④ | Bước phụ; vẫn phải giải thích lý do chọn tham số (E2) | Vừa |
| ⑤ ⑥ ⑦ ⑧ | **Phần ứng dụng:** tạo mục đích thực tế, demo khi thuyết trình | Thấp, làm gọn |

---

## 3. Chiều khó C: Ánh sáng – Bóng đổ

### 3.1. Thách thức là gì
Mặt đường có **bóng cây, cột điện, cầu, xe khác** đổ xuống. Trong bộ dữ liệu, nhiều tuyến đường có hàng cây hai bên nên bóng xuất hiện thường xuyên.

### 3.2. Hạn chế F – cách làm thông thường hỏng thế nào
Các phương pháp cổ điển dựa trên giả định: **"ổ gà là vùng tối hơn mặt đường"**. Bóng đổ cũng tối hơn mặt đường, nên:

| Lỗi | Biểu hiện quan sát được | Hậu quả |
|---|---|---|
| **Báo nhầm (FP)** | Cả mảng bóng cây bị tô thành ổ gà | Diện tích hư hỏng bị thổi phồng hàng chục, hàng trăm lần |
| **Bỏ sót (FN)** | Ổ gà nằm trong bóng bị giảm độ tương phản, khó tách | Ổ gà thật không được ghi nhận |

**Ví dụ đã chạy thử:** ảnh `baseline_demo.jpg` có bóng cây dày → baseline tô gần như toàn bộ vùng bóng → **Precision = 0,00; IoU = 0,00**.

### 3.3. Lỗi lan truyền trong hệ thống
Một lỗi tô nhầm bóng ở bước ③ làm sai **toàn bộ** các bước sau:
- ⑤ đếm **thừa** ổ gà
- ⑥ đo **sai** diện tích
- ⑦ xếp **sai** mức độ
- ⑧ xếp hạng **sai** tuyến đường → **cử đội đi vá đoạn đường đang lành, bỏ qua đoạn hư thật** → tốn tiền, vẫn nguy hiểm.

### 3.4. Đo cường độ C
Vùng bóng được **gán nhãn bằng tay** (vẽ polygon) trên các ảnh đã lọc. Từ đó tính:
- **Tỉ lệ diện tích bóng** = diện tích bóng trên mặt đường / diện tích mặt đường (%).
- **Độ tương phản bóng** = độ sáng trung bình trong bóng / độ sáng trung bình ngoài bóng.

### 3.5. Phân tầng tập đánh giá
| Tầng | Tiêu chí (sẽ hiệu chỉnh sau khi xem dữ liệu) | Dùng cho |
|---|---|---|
| Nhẹ | Không có bóng hoặc bóng < 5% mặt đường | E1, so sánh |
| Trung bình | Bóng 5–30%, không chạm ổ gà | E1, so sánh |
| Nặng | Bóng > 30% hoặc bóng đè lên / chạm ổ gà | E1, so sánh |
| Cực nặng | Bóng nhân tạo có kiểm soát trên ảnh thật: nhân vùng hình bóng với hệ số k = 0,8 → 0,6 → 0,4 → 0,2 | E4 (tìm điểm gãy) |

---

## 4. Giả định thu hẹp

Mục đích: **cố định các chiều khó khác**, để khi kết quả thay đổi giữa các tầng thì nguyên nhân **chỉ có thể là bóng đổ**.

| Giả định | Chiều khó bị loại bỏ | Vì sao chấp nhận được |
|---|---|---|
| Chỉ xét vùng mặt đường (mặt nạ LANE do bộ dữ liệu cung cấp hoặc nhóm gán nhãn) | Nền lộn xộn (cỏ, lề, xe, trời) | Hệ thống thực tế chỉ quan tâm mặt đường |
| Chỉ xét vùng gần xe (cắt ROI cố định) | Góc nhìn & tỷ lệ (ổ gà ở xa rất nhỏ) | Xe chạy liên tục, vùng xa sẽ thành vùng gần ở khung hình sau |
| Chỉ ảnh ban ngày, mặt đường khô | Ánh sáng ban đêm, vũng nước | Xe khảo sát thường chạy ban ngày, trời khô |
| Chỉ mặt đường nhựa (asphalt) | Biến thiên vật liệu | Toàn bộ dataset là đường nhựa |

---

## 5. Mục tiêu tối ưu

| Mức | Mục tiêu |
|---|---|
| **Chính** | Giữ **độ chính xác phân đoạn ổn định khi bóng tăng**: đường cong chỉ số theo tầng của phương pháp đề xuất phải **tụt chậm hơn** baseline |
| **Cụ thể** | **Giảm báo nhầm do bóng (tăng precision)** mà không làm giảm đáng kể recall, vì báo nhầm làm sai lệch trực tiếp % hư hỏng |
| **Ứng dụng** | Ước lượng đúng **% diện tích hư hỏng** và **số lượng ổ gà** của mỗi ảnh / mỗi tuyến |

> Lưu ý: đề **không chấm con số tuyệt đối**. Thứ cần chứng minh là **xu hướng theo tầng**: khi bóng tăng, baseline tụt mạnh còn phương pháp đề xuất tụt chậm hơn (hoặc giữ vững đến một ngưỡng).

---

## 6. Metric đo lường

Tất cả metric tính **trong vùng mặt đường** và **báo cáo theo từng tầng** (không chỉ trung bình toàn tập).

### 6.1. Mức pixel (đo chất lượng tô)
| Metric | Công thức | Ý nghĩa |
|---|---|---|
| **Precision** | TP / (TP + FP) | Trong những gì đã tô, bao nhiêu % là ổ gà thật. **Metric nhạy nhất với lỗi do bóng** |
| **Recall** | TP / (TP + FN) | Trong ổ gà thật, bao nhiêu % được tô |
| **F1** | 2·P·R / (P + R) | Cân bằng precision và recall |
| **IoU** | TP / (TP + FP + FN) | Độ trùng khớp giữa vùng tô và nhãn thật |

### 6.2. Mức đối tượng (đếm từng ổ gà – dễ trình bày khi thuyết trình)
| Metric | Cách tính | Ý nghĩa |
|---|---|---|
| **Precision đối tượng** | Số vùng dự đoán khớp ổ gà thật (IoU khung ≥ 0,5) / tổng số vùng dự đoán | "Báo 10 ổ gà thì đúng mấy cái" |
| **Recall đối tượng** | Số ổ gà thật được phát hiện / tổng số ổ gà thật | "Có 10 ổ gà thì tìm được mấy cái" |

### 6.3. Metric gắn với thách thức C và ứng dụng
| Metric | Cách tính | Ý nghĩa |
|---|---|---|
| **Tỉ lệ báo nhầm trong bóng** | Số pixel FP nằm trong vùng bóng / diện tích vùng bóng | **Đo trực tiếp lỗi do bóng gây ra** |
| **Sai số % hư hỏng** | \|% hư hỏng dự đoán − % hư hỏng thật\| | Ảnh hưởng thực tế đến quyết định bảo trì |
| Thời gian xử lý | ms / ảnh | Tham khảo (xe khảo sát chụp hàng chục nghìn ảnh) |

---

## 7. Dữ liệu

| Mục | Nội dung |
|---|---|
| **Bộ chính** | *Cracks and Potholes in Road Images* – B. T. Passos, M. J. Cassaniga, A. M. R. Fernandes, K. B. Medeiros, E. Comunello, Mendeley Data, 2020. DOI: 10.17632/t576ydh9v8.4 |
| **Nguồn ảnh** | Camera độ phân giải cao gắn trên xe khảo sát của DNIT (Cục Hạ tầng Giao thông Brazil), đường cao tốc tại các bang Espírito Santo, Rio Grande do Sul và Đặc khu Liên bang, 2014–2017 |
| **Quy mô** | 2235 ảnh (1024×640); **564 ảnh có ổ gà** |
| **Nhãn có sẵn** | Mỗi ảnh có 3 mặt nạ: LANE (mặt đường), CRACK (vết nứt), POTHOLE (ổ gà) |
| **Nhãn nhóm tự gán thêm** | Vùng bóng đổ (polygon) để đo cường độ C và phân tầng |
| **Bộ bổ sung** (nếu thiếu ảnh có bóng) | IRD Dashcam và ảnh ứng viên HRP4K. [Script thu thập](../scripts/02_collect_additional_shadow_samples.py) lưu ảnh và mask LANE/POTHOLE tại `data/additional_shadow_samples/`. Gán đủ mask LANE, POTHOLE và SHADOW cho ảnh HRP4K trước khi nhập vào eval và phân tầng. |
| **Tách tập** | Dev (chọn tham số) / Eval (đánh giá) **tách theo tuyến đường hoặc theo bang**, không chia ngẫu nhiên từng ảnh (tránh 2 khung hình gần giống nhau rơi vào cả 2 tập) |
| **Cần kiểm tra** | Giấy phép sử dụng của dataset |

---

## 8. Baseline

### Thuật toán: Ngưỡng Otsu toàn cục + hình thái học
1. Chuyển ảnh xám, lọc Gaussian 5×5 (giảm nhiễu hạt nhựa đường).
2. Chỉ lấy pixel trong vùng mặt đường (mặt nạ LANE).
3. **Ngưỡng Otsu:** tự chọn ngưỡng t tách histogram thành 2 nhóm sáng/tối rõ nhất; pixel **tối hơn t → ổ gà**.
4. Hình thái học (kernel elip 7×7): **mở** để xóa đốm nhỏ, **đóng** để lấp lỗ.
5. Loại thành phần liên thông < 300 pixel.

### Giả định ngầm và vì sao nó gãy
- Giả định: **"ổ gà là vùng tối nhất trên mặt đường"**.
- Bóng đổ cũng là vùng tối → bị tô nhầm.
- Otsu **luôn chia đôi** histogram kể cả khi không có ổ gà nổi bật → vết nứt, mảng vá cũng bị tô.

### Kết quả chạy thử ban đầu (3 ảnh minh họa)
| Ảnh | Điều kiện | Precision | Recall | IoU |
|---|---|---|---|---|
| A – `1081894_DF_080_...` | Không có bóng | 0,40 | 0,96 | 0,40 |
| B – `994534_RS_386_...` | Bóng cây dày đặc | **0,00** | 0,57 | **0,00** |
| C – `941595_RS_290_...` | Ổ gà nằm trong bóng | 0,31 | 0,72 | 0,28 |

---

## 9. Hướng phương pháp đề xuất P (sơ bộ)

### 9.1. Cơ chế
Mô hình tạo ảnh: **Ảnh = Phản xạ bề mặt × Chiếu sáng**
- **Bóng đổ** chỉ thay đổi **chiếu sáng** → biến thiên chậm, trơn trong vùng bóng; **kết cấu bề mặt bên dưới không đổi**.
- **Ổ gà** thay đổi **bề mặt** → kết cấu thô ráp, cạnh vỡ, khác hẳn mặt nhựa xung quanh.

→ Nếu **triệt tiêu thành phần chiếu sáng** rồi **phân đoạn dựa trên kết cấu** thay vì độ tối, bóng sẽ "biến mất" còn ổ gà vẫn nổi bật.

### 9.2. Kỹ thuật
| Bước | Kỹ thuật | Chương |
|---|---|---|
| Khử chiếu sáng | Lấy log (phép nhân → phép cộng) + lọc thông cao / lọc đồng hình (homomorphic filtering), hoặc chuẩn hóa độ tương phản cục bộ | Ch.2 |
| Đặc trưng kết cấu | Độ lệch chuẩn cục bộ, năng lượng gradient trên ảnh đã chuẩn hóa | Ch.2–3 |
| Phân đoạn | Phân ngưỡng / phân cụm (k-means, Mean-Shift) / region growing trên đặc trưng kết cấu | Ch.4 |

→ Kết hợp 2 kỹ thuật bù khuyết điểm cho nhau, kèm lập luận cơ chế → **Mức 2** trên thang tính mới. Thêm dự đoán định lượng điểm gãy + kiểm chứng → **Mức 3**.

### 9.3. Dự đoán điểm gãy (viết trước khi thí nghiệm)
| # | Tình huống | Vì sao P gãy | Đo bằng |
|---|---|---|---|
| 1 | **Mép bóng sắc** | Chiếu sáng thay đổi đột ngột, vi phạm giả định "chiếu sáng biến thiên chậm" → dải báo nhầm dọc mép bóng, bề rộng tỉ lệ với kích thước bộ lọc | Số pixel FP gần mép bóng |
| 2 | **Bóng lá lốm đốm có kích thước cỡ ổ gà** | Chiếu sáng và ổ gà cùng thang tần số → bộ lọc không tách được | Tỉ số kích thước đốm bóng / kích thước ổ gà |
| 3 | **Bóng quá đậm** | Pixel gần mức đen, kết cấu bị nhiễu cảm biến lấn át | Độ sáng trung bình trong bóng (E4) |

---

## 10. Bốn thí nghiệm bắt buộc

| Mã | Nội dung trong đề tài này |
|---|---|
| **E1** – Chứng cứ thách thức | Chạy baseline trên 3 tầng bóng; chứng minh precision tụt khi bóng tăng; ≥ 3 ảnh thất bại tiêu biểu (như ảnh B, C) |
| **E2** – Khảo sát tham số | Kích thước bộ lọc chiếu sáng (σ), kích thước cửa sổ kết cấu, ngưỡng phân đoạn – mỗi tham số ≥ 3 giá trị, kèm ảnh trung gian từng bước |
| **E3** – Ablation | Gỡ bước ② (khử chiếu sáng), giữ nguyên phần còn lại → kết quả phải tụt về gần baseline ở tầng có bóng |
| **E4** – Điểm gãy | Thêm bóng nhân tạo đậm dần (k = 0,8 → 0,2) trên ảnh thật đến khi P gãy; đối chiếu với dự đoán ở 9.3 |

---

## 11. Vấn đề còn mở và việc cần làm tiếp

### ⚠️ Vấn đề
Chạy thử baseline trên toàn bộ 564 ảnh có ổ gà (chia tầng bóng tự động, còn thô):

| Tầng | Số ảnh | Precision | IoU |
|---|---|---|---|
| Ít / không bóng | 525 | 0,04 | 0,03 |
| Bóng vừa | 21 | 0,12 | 0,04 |
| Bóng nhiều | 18 | 0,04 | 0,03 |

→ Baseline **hỏng cả ở tầng không có bóng**, do Otsu luôn chia đôi histogram và nhiều ổ gà trong dataset không tối hơn mặt đường (có ổ gà lộ đá dăm còn **sáng hơn**). Như vậy **chưa chứng minh được bóng là nguyên nhân** – điều E1 bắt buộc.

### Việc cần làm
1. **Chọn baseline hợp lý hơn** để chạy tạm ổn khi không có bóng (ví dụ chỉ phân ngưỡng khi histogram thật sự có 2 đỉnh, hoặc kết hợp độ tối với kết cấu).
2. **Lọc dữ liệu đúng phạm vi:** giữ loại ổ gà tối, lõm rõ ràng; ghi rõ tiêu chí lọc trong báo cáo.
3. **Gán nhãn bóng bằng tay** để phân tầng chính xác.
4. Chạy lại bảng trên → phải thấy **tầng không bóng ổn, tụt dần theo tầng bóng**.
5. **Trình bày Tuyên bố thách thức với giảng viên sớm** để xác nhận hướng đi.

### Phương án dự phòng
Nếu sau bước 1–4 vẫn không ra xu hướng theo tầng: đổi **C = Góc nhìn & tỷ lệ** (ổ gà càng xa camera càng nhỏ, méo). Cường độ C đo trực tiếp từ mặt nạ có sẵn (vị trí dòng, diện tích pixel) → không cần gán nhãn thêm. P: biến đổi phối cảnh (homography) sang góc nhìn từ trên xuống rồi phân đoạn. **Lĩnh vực, bài toán, dữ liệu, mục đích giữ nguyên.**
