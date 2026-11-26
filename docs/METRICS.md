# Tài liệu Hệ thống Thước đo (Metrics) của Dự án

Tài liệu này mô tả đầy đủ các thước đo định lượng đang được cài đặt trong [`src/pothole_shadow/evaluation/metrics.py`](../src/pothole_shadow/evaluation/metrics.py) và [`src/pothole_shadow/evaluation/runner.py`](../src/pothole_shadow/evaluation/runner.py), quy ước xử lý ca biên, cách tổng hợp `micro` / `macro`, và vai trò của từng metric trong 4 thí nghiệm **E1–E4**.

---

## 1. Quy ước chung khi tính metric

1. **Chỉ tính trong vùng mặt đường (`lane_mask`):**
   Mọi metric đều giới hạn trên các pixel thuộc `lane_mask > 0`. Các pixel ngoài mặt đường (lề đường, cỏ cây, xe cộ, bầu trời) bị bỏ qua để cố định chiều khó *nền lộn xộn* theo giả định thu hẹp (`TOPIC.md` §4). Nếu `lane_mask=None`, toàn bộ ảnh được coi là mặt đường.
2. **Định dạng đầu vào:**
   `pred`, `gt`, `lane_mask`, `shadow_mask` đều là mặt nạ 2-D cùng kích thước `(H, W)` (chấp nhận kiểu `bool`, `0/1`, hoặc `0/255`; mọi giá trị `> 0` được coi là `True`). Nếu lệch kích thước, hàm `_prep()` ném `ValueError` để tránh sai lệch âm thầm.
3. **Xử lý ca biên (mặt nạ rỗng & chia cho 0):**
   - `pred` rỗng và `gt` rỗng (dự đoán đúng là không có ổ gà): `precision = recall = f1 = iou = mcc = obj_precision = obj_recall = boundary_f1 = 1.0`, `hd95 = 0.0`.
   - `gt` rỗng nhưng `pred` có tô nhầm: `precision = 0.0`, `iou = 0.0`, `recall = NaN` (không có ổ gà thật để tính tỉ lệ tìm được).
   - `pred` rỗng nhưng `gt` có ổ gà: `recall = 0.0`, `iou = 0.0`, `precision = NaN` (không báo ổ gà nào để tính độ chính xác).
   - Các trường hợp mẫu số bằng 0 khác (ví dụ ảnh không có bóng nên `shadow_area = 0`): trả `NaN`, **không gán bừa `0` hay `1`** để tránh làm méo trung bình.
4. **Cách tổng hợp nhiều ảnh (`aggregate`):**
   - **`micro_*`**: Cộng dồn tổng `TP`, `FP`, `FN` (hoặc tổng số đối tượng khớp / tổng pixel FP trong bóng) trên toàn bộ các ảnh trong tầng rồi mới chia. Phản ánh đúng sai số tổng thể theo diện tích trên cả tuyến/tầng.
   - **`macro_*`**: Tính trung bình cộng metric của từng ảnh (dùng `np.nanmean`, tự động bỏ qua `NaN`). Mỗi ảnh có trọng số ngang nhau bất kể ổ gà to hay nhỏ.

---

## 2. Danh sách đầy đủ các Metric trong dự án

### 2.1. Nhóm Metric chính — Mức pixel (`TOPIC.md` §6.1)

Với các pixel hợp lệ trong `lane_mask`:
- `TP = |pred ∧ gt|` (ổ gà tô đúng)
- `FP = |pred ∧ ¬gt|` (mặt đường lành / bóng đổ bị tô nhầm thành ổ gà)
- `FN = |¬pred ∧ gt|` (ổ gà thật bị bỏ sót)
- `TN = |¬pred ∧ ¬gt|` (mặt đường lành bỏ qua đúng)

| Metric | Tên hàm / Key | Công thức | Ý nghĩa trong bài toán |
|---|---|---|---|
| **Precision** | `pixel_metrics` / `precision` | $\frac{TP}{TP + FP}$ | Trong các pixel đã tô là ổ gà, bao nhiêu % là ổ gà thật. **Metric nhạy nhất với lỗi báo nhầm do bóng đổ (FP).** |
| **Recall** | `pixel_metrics` / `recall` | $\frac{TP}{TP + FN}$ | Trong toàn bộ pixel ổ gà thật, phát hiện được bao nhiêu %. Phản ánh lỗi **bỏ sót (FN)** khi ổ gà chìm trong bóng. |
| **F1-score** | `pixel_metrics` / `f1` | $\frac{2TP}{2TP + FP + FN}$ | Trung bình điều hòa cân bằng giữa Precision và Recall. |
| **IoU** | `iou` / `iou` | $\frac{TP}{TP + FP + FN}$ | Độ trùng khớp (Jaccard) giữa vùng dự đoán và nhãn thật. Metric tổng quát chuẩn cho bài toán phân đoạn. |
| **Dice** *(bí danh)* | `dice` | $\frac{2TP}{2TP + FP + FN}$ | Trùng hoàn toàn công thức với `F1` mức pixel; cung cấp sẵn để đối chiếu với bài báo phân đoạn, **không in trùng cả hai cột `F1` và `Dice` trong cùng bảng báo cáo**. |

---

### 2.2. Nhóm Metric chính — Mức đối tượng (`TOPIC.md` §6.2)

Mỗi thành phần liên thông (8-lân cận, diện tích $\ge \text{min\_area}$) trên mặt nạ sau khi cắt theo `lane_mask` được xem là **1 ổ gà**. Các cặp `(pred_i, gt_j)` được ghép 1-1 tham lam theo IoU giảm dần; cặp có $\text{IoU} \ge \text{iou\_thr}$ (mặc định `0.5`) được tính là khớp (`n_match`). Hỗ trợ 2 chế độ: `match="box"` (IoU khung bao, đúng `TOPIC.md` §6.2) và `match="mask"` (IoU theo pixel của từng vùng, chặt hơn).

| Metric | Tên hàm / Key | Công thức | Ý nghĩa trong bài toán |
|---|---|---|---|
| **Object Precision** | `object_metrics` / `obj_precision` | $\frac{n_{\text{match}}}{n_{\text{pred}}}$ | *"Hệ thống báo 10 ổ gà thì đúng bao nhiêu cái"* — rất trực quan khi thuyết trình. |
| **Object Recall** | `object_metrics` / `obj_recall` | $\frac{n_{\text{match}}}{n_{\text{gt}}}$ | *"Trên đường có 10 ổ gà thật thì tìm trúng bao nhiêu cái."* |

---

### 2.3. Nhóm Metric gắn trực tiếp với thách thức Bóng (C) & Ứng dụng (`TOPIC.md` §6.3)

| Metric | Nguồn | Công thức | Ý nghĩa trong bài toán |
|---|---|---|---|
| **Shadow FP Rate** | `metrics.py` (`shadow_fp_rate`) | $\frac{\|pred \wedge \neg gt \wedge shadow \wedge lane\|}{\|shadow \wedge lane\|}$ | Tỉ lệ diện tích vùng bóng bị báo nhầm thành ổ gà. Đo trực tiếp mức độ thuật toán bị bóng đánh lừa (hữu ích ở Tier 2, Tier 3 và E4). |
| **% Mặt đường báo nhầm trong bóng** | `runner.py` (`shadow_fp_road_pct`) | $100 \cdot \frac{FP_{\text{in\_shadow}}}{\|lane\|}$ | Bổ trợ cho `shadow_fp_rate` khi so sánh qua 3 tầng: ở Tier 1 (gần như không có bóng) chỉ số này $\approx 0\%$, còn ở Tier 2–3 tăng vọt, tránh nhiễu mẫu số nhỏ ở Tier 1. |
| **Tỉ trọng FP trong bóng** | `runner.py` (`fp_in_shadow_share`) | $\frac{FP_{\text{in\_shadow}}}{FP}$ | Cho biết trong toàn bộ lỗi báo nhầm của thuật toán, bao nhiêu % nằm trực tiếp trong vùng bóng. |
| **% Diện tích hư hỏng** | `metrics.py` (`damage_percent`) | $100 \cdot \frac{\|mask \wedge lane\|}{\|lane\|}$ | Tỉ lệ phần trăm mặt đường bị hư hỏng trên ảnh (dùng cho bước xếp hạng bảo trì). |
| **Sai số % hư hỏng** | `metrics.py` (`damage_error`, `damage_abs_err`) | $\|\text{damage\_pred} - \text{damage\_gt}\|$ (điểm %) | Đo hậu quả thực tế: bóng bị tô nhầm làm sai lệch trực tiếp ước lượng mức độ hư hỏng của tuyến đường. |
| **Thời gian xử lý** | `runner.py` (`ms`, `mean_ms`) | mili-giây / ảnh | Tham khảo tính khả thi thời gian thực cho xe khảo sát chụp liên tục. |

---

### 2.4. Nhóm Metric bổ sung chuyên sâu (`metrics.py`)

| Metric | Tên hàm / Key | Công thức / Cơ chế | Vì sao có trong dự án |
|---|---|---|---|
| **MCC** *(Matthews Correlation Coefficient)* | `mcc` / `mcc` | $\frac{TP \cdot TN - FP \cdot FN}{\sqrt{(TP+FP)(TP+FN)(TN+FP)(TN+FN)}} \in [-1, 1]$ | Ổ gà chỉ chiếm `< 1–3%` mặt đường nên `TN` áp đảo (khiến Accuracy vô nghĩa). MCC sử dụng cả 4 ô confusion matrix, đối xứng và công bằng với dữ liệu mất cân bằng nặng. |
| **Boundary F1** | `boundary_f1` / `boundary_f1` | $P_b, R_b$ tính trên viền trong 1 px với dung sai khoảng cách Euclid `tol = 2.0` px | IoU nhạy theo diện tích, còn ổ gà thật thường có viền mờ/răng cưa; Boundary F1 đánh giá độ bám sát hình dạng viền của thuật toán. |
| **Hausdorff 95% (HD95)** | `hausdorff(..., percentile=95)` / `hd95` | Phân vị 95% khoảng cách Euclid hai chiều giữa viền `pred` và viền `gt` (đơn vị: pixel) | **Rất nhạy với lỗi mảng bóng tô nhầm nằm xa ổ gà thật** — lỗi mà IoU đôi khi giảm ít nhưng HD95 tăng vọt hàng trăm pixel. |

---

## 3. Ma trận sử dụng Metric theo từng Thí nghiệm (E1–E4)

Để bảng báo cáo mạch lạc và không bị loãng, toàn bộ metric đều được `runner.py` tự động tính và lưu vào file `*_per_image.csv`, nhưng khi trình bày lên bảng/biểu đồ chính của từng thí nghiệm sẽ tập trung như sau:

| Thí nghiệm | Metric trình bày trên Bảng & Biểu đồ chính | Metric bổ sung (Phụ lục / Phân tích sâu) |
|---|---|---|
| **E1 — Chứng cứ thách thức** *(trên EVAL, 3 tầng)* | `micro_precision`, `micro_iou`, `micro_recall`, `micro_obj_recall`, `macro_damage_abs_err`, `micro_shadow_fp_road_pct`, `micro_fp_in_shadow_share` | `micro_shadow_fp_rate` (Tier 2–3), `macro_mcc`, `macro_hd95`, `mean_ms` |
| **E2 — Khảo sát tham số P** *(chỉ trên DEV)* | `micro_iou`, `micro_precision`, `micro_recall`, `macro_damage_abs_err` + ảnh trung gian từng bước | `macro_boundary_f1`, `mean_ms` |
| **E3 — So sánh P vs Baseline & Ablation** *(trên EVAL, 3 tầng)* | `micro_precision`, `micro_recall`, `micro_f1`, `micro_iou`, `micro_obj_precision`, `micro_obj_recall`, `macro_damage_abs_err`, `micro_shadow_fp_road_pct` | `macro_mcc`, `macro_boundary_f1`, `macro_hd95`, `mean_ms` (chứng minh P giảm đốm bóng xa ổ gà và bám viền tốt hơn) |
| **E4 — Kiểm tra điểm gãy** *(bóng nhân tạo $k = 1.0 \to 0.2$ trên EVAL Tier 1)* | Đường cong theo $k$: `micro_precision`, `micro_iou`, `macro_damage_abs_err`, `micro_shadow_fp_rate` | `micro_obj_recall`, `macro_hd95` |

---

## 4. Hàm hỗ trợ nội bộ (không báo cáo thành cột riêng)

Các hàm sau trong `metrics.py` và `runner.py` là các khối xây dựng (building blocks) phục vụ tính toán ở trên:
- `confusion`, `scores_from_counts`, `components`, `box_iou`: hàm tính trung gian bên trong `evaluate()`.
- `pothole_darkness`: đo độ tối tương đối của ổ gà (`median(ổ gà) / median(mặt đường lành)`), dùng để phân tích biến thiên nội lớp (lọc tập con ổ gà tối rõ `darkness <= 0.9`).
- `ensure_mask_shape`: kiểm tra an toàn và đồng bộ kích thước `shadow_mask` bằng `cv2.INTER_NEAREST`.
