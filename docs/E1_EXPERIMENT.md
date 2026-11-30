# Tài liệu Thí nghiệm E1 — Chứng cứ Thách thức (Challenge Evidence)

Tài liệu này mô tả chi tiết cách chạy, đầu vào, luồng xử lý, các metric được tính và toàn bộ đầu ra của **Thí nghiệm E1** cài đặt tại [`experiments/e1_diagnostic.py`](../experiments/e1_diagnostic.py).

---

## 1. Mục tiêu của E1

Theo hướng dẫn bài tập lớn (`docs/Computer_Vision 32.pdf`, trang 6–7) và `docs/TOPIC.md` (§10), thí nghiệm **E1** dùng các thuật toán **Baseline** như một công cụ chẩn đoán trên tập đánh giá độc lập **`eval`** nhằm chứng minh 3 điều:

1. **Thách thức bóng đổ `C` là có thật:** Khi cường độ bóng tăng từ `Tier 1 → Tier 2 → Tier 3`, độ chính xác của baseline tụt mạnh và sai số ước lượng `% diện tích hư hỏng` tăng vọt.
2. **Cơ chế hỏng quan sát được trực quan:** Trình bày **≥ 3 ảnh ngừng hoạt động tiêu biểu**, chỉ rõ lỗi báo nhầm mảng/mép bóng (**FP trong bóng**) và lỗi bỏ sót ổ gà chìm trong bóng (**FN**).
3. **Cô lập nguyên nhân:** Chứng minh sự suy giảm hiệu năng giữa các tầng là do **bóng đổ `C`**, không phải do yếu tố nhiễu khác (nền ngoài đường đã cắt theo `lane_mask`, tham số giữ cố định từ tập `dev`, đối chứng thêm trên tập con ổ gà tối rõ `darkness <= 0.9` và thí nghiệm phủ bóng nhân tạo có kiểm soát).

---

## 2. Cách chạy thí nghiệm

Chạy toàn bộ thí nghiệm E1 bằng 1 lệnh từ thư mục gốc dự án:

```powershell
# Chạy đầy đủ (bao gồm cả đối chứng bóng nhân tạo trên EVAL Tier 1)
.venv\Scripts\python.exe experiments\e1_diagnostic.py
```

### Tùy chọn dòng lệnh (CLI flags)

| Tham số | Mặc định | Ý nghĩa |
|---|---|---|
| `--output-dir` | `experiments/outputs/e1` | Thư mục lưu toàn bộ file CSV, Markdown và hình PNG xuất ra. |
| `--dark-thr` | `0.9` | Ngưỡng `darkness` để lọc tập con ảnh có ổ gà tối rõ hơn mặt đường. |
| `--no-synthetic` | `False` | Bỏ qua bước đối chứng bóng nhân tạo (chạy nhanh hơn, chỉ xuất kết quả bóng thật). |
| `--wang-mode` | `lane` | Chọn `lane` để chạy Wang trên `LANE`, hoặc `boxes` để chạy từng khung. |
| `--jakstys-mode` | `lane` | Chọn `lane` để xử lý quanh tâm hình chữ nhật bao `LANE`, hoặc `boxes` để chạy từng khung. |
| `--boxes-json` | `data/boxes.json` | Tệp box dùng chung cho Wang và Jakštys ở chế độ `boxes`. |

Ví dụ chạy nhanh không gồm bóng nhân tạo:
```powershell
.venv\Scripts\python.exe experiments\e1_diagnostic.py --no-synthetic
```

So sánh Wang và Jakštys trong cùng khung trên ảnh gốc có bóng thật.

```powershell
.venv\Scripts\python.exe experiments\e1_diagnostic.py --wang-mode boxes --jakstys-mode boxes --no-synthetic --output-dir experiments/outputs/e1_wang_jakstys_boxes
```

E1 lấy box theo `sample_id` và dùng lại cho ảnh gốc lẫn các mức bóng mô phỏng nếu bật đối chứng. Ảnh thiếu box vẫn được tính và thuật toán chạy ở chế độ `boxes` trả mask rỗng. Với box sinh từ nhãn, kết quả đo chất lượng phân vùng khi đã được cung cấp vị trí.

---

## 3. Đầu vào (Inputs)

### 3.1. Tập dữ liệu đánh giá (`eval`)
- Được nạp qua `RoadDataset(split="eval", only_potholes=True)` trong [`src/pothole_shadow/dataset.py`](../src/pothole_shadow/dataset.py) (script có lệnh `assert set(ds.df["split"]) == {"eval"}` để chống rò rỉ dữ liệu từ `dev`).
- **Quy mô:** **171 ảnh** có ổ gà thuộc 3 tuyến đường độc lập (`DF 251`: 45 ảnh, `ES 101`: 1 ảnh, `RS 386`: 125 ảnh).
- **Phân tầng theo mặt nạ bóng vẽ tay (`data/shadow_masks/*_SHADOW.png`):**
  - `tier_1` (không bóng / bóng < 5% mặt đường): **157 ảnh**
  - `tier_2` (bóng 5–30%, không chạm ổ gà): **10 ảnh**
  - `tier_3` (bóng > 30% hoặc bóng đè trực tiếp lên ổ gà): **4 ảnh**
- **Mỗi mẫu `RoadSample` cung cấp:**
  - `image_bgr`: ảnh RGB gốc (được chuyển sang `RGB` trước khi đưa vào baseline).
  - `lane_mask`: mặt nạ vùng mặt đường nhị phân (`0 / 255`).
  - `pothole_mask`: nhãn ổ gà ground-truth (`0 / 255`).
  - `shadow_mask`: mặt nạ bóng vẽ tay (`0 / 255`), tự động đồng bộ kích thước theo `lane_mask` bằng `cv2.INTER_NEAREST`.

### 3.2. Các thuật toán Baseline (tham số khóa cố định từ tập `dev`)
Lấy từ `BASELINES` trong [`src/pothole_shadow/baselines/baselines.py`](../src/pothole_shadow/baselines/baselines.py) (tham số đã chọn trên tập `dev` ở `notebooks/02_baselines_dev.ipynb`, **không chỉnh lại trên `eval`**):

| Mã | Hàm | Tham số khóa từ `dev` | Vai trò trong E1 |
|---|---|---|---|
| **B2** | `adaptive_local` | `block_size=75, offset=5` | **Baseline chính** (ổn nhất khi không bóng, tụt đơn điệu khi có bóng). |
| **B0** | `otsu_global` | mặc định (`TOPIC.md` §8) | Baseline tham chiếu "sách giáo khoa" (ngưỡng toàn cục). |
| **B3** | `relative_median` | `ratio=0.9` | Baseline ngưỡng toàn cục tương đối theo trung vị mặt đường. |
| **B1** | `otsu_bimodal` | `max_valley_ratio=0.85, max_dark_fraction=0.1` | Kiểm chứng hạn chế của kiểm tra 2 đỉnh (gần như luôn trả mask rỗng). |
| **B4** | `wang_baseline` | Chế độ `lane` dùng diện tích ellipse tối thiểu `600 px²` và MRF `beta=0.8`. Chế độ `boxes` dùng `250 px²`, median `9×9`, MRF `beta=0.2` và kernel co `7×7` ở bước tinh chỉnh, không giãn thêm mask đầu ra. | Wavelet và MRF, có tùy chọn xử lý trong khung cho trước. |
| **B5** | `jakstys_baseline` | Ngưỡng thích nghi Gaussian `31×31`, offset `3`; nối ứng viên bằng Dijkstra. | [Tìm đường bao theo tia từ tâm vùng xử lý](baseline_jakstys.md). |
| **B6** | `adaptive_threshold_v2` | Chiều rộng `640 px`, Gaussian `5×5`, ngưỡng cục bộ `75×75` với offset `5`, mở và đóng `7×7`. Giữ contour diện tích `300–1500 px²`, tỷ lệ cạnh dài/ngắn `≤ 4` và solidity `≥ 0.65`. | Lọc ứng viên theo hình dạng ở độ phân giải chuẩn. |

B0–B3 dùng hậu xử lý chung với kernel mở và đóng `7×7` và ngưỡng vùng `300 px`. Wang và Jakštys giữ các bước tinh chỉnh riêng và dùng hậu xử lý chung để giới hạn mask theo vùng xử lý.

---

## 4. Quy trình xử lý bên trong `e1_diagnostic.py`

1. **Đánh giá hàng loạt (`evaluate_methods` trong `runner.py`):**
   Chạy 7 baseline trên tập `eval`, đo thời gian chạy (ms) và gọi `evaluate(pred, gt, lane_mask, shadow_mask)` cho từng ảnh.
2. **Tổng hợp theo 3 tầng bóng (`summarize_by_group`):**
   - Nhóm theo `(method, tier)` trên **toàn bộ 171 ảnh `eval`**.
   - Nhóm theo `(method, tier)` trên **tập con 67 ảnh ổ gà tối rõ** (`darkness <= 0.9`, gồm 59 `tier_1`, 4 `tier_2`, 4 `tier_3`) để loại trừ ảnh hưởng của ổ gà sáng màu lộ đá dăm.
3. **Thống kê kiểm soát biến nhiễu (`compute_confounder_stats`):**
   Đo diện tích mặt đường trung vị, tỉ lệ diện tích ổ gà trên mặt đường và độ tối ổ gà giữa 3 tầng để xác nhận các yếu tố ngoài bóng không làm sai lệch so sánh.
4. **Chọn và trực quan hóa 4 ca thất bại tiêu biểu (`plot_failure_cases`):**
   Tự động chọn 2 ảnh `tier_2` có tỉ lệ báo nhầm trong bóng cao nhất và 2 ảnh `tier_3` có bóng đè ổ gà / sai số hư hỏng lớn nhất; vẽ lưới 4 cột so sánh trực tiếp `B0` và `B2` với bảng màu phân tách `TP / FP trong bóng / FP ngoài bóng / FN`.
5. **Đối chứng cô lập nguyên nhân bằng bóng nhân tạo (`run_controlled_shadow_check`):**
   Lấy 59 ảnh `eval tier_1` có ổ gà tối rõ, phủ mảng bóng nhân tạo chiếm 30% mặt đường (mô hình $I' = I \cdot L$) với hệ số sáng giảm dần $k \in \{1.0, 0.8, 0.6, 0.4\}$ rồi đo lại `B0`, `B2`, `B3`, `B4`, `B5` và `B6`.

---

## 5. Các Metric được tính ở đầu ra

Chi tiết công thức và quy ước xử lý ca biên xem tại [`docs/METRICS.md`](./METRICS.md).

### 5.1. Ở mức từng ảnh (`e1_per_image.csv`)
Mỗi dòng tương ứng 1 cặp `(ảnh, baseline)` gồm:
- **Thông tin ngữ cảnh:** `sample_id`, `state`, `route`, `split`, `tier`, `shadow_ratio_percent`, `shadow_overlaps_pothole`, `road_area`, `gt_area`, `darkness`, `is_dark_pothole`, `ms`.
- **Mức pixel:** `tp`, `fp`, `fn`, `tn`, `precision`, `recall`, `f1`, `iou`, `mcc`.
- **Mức đối tượng:** `n_pred`, `n_gt`, `n_match`, `obj_precision`, `obj_recall`.
- **Mức viền:** `boundary_precision`, `boundary_recall`, `boundary_f1`, `hd95`.
- **Ứng dụng & bóng đổ:** `damage_pred`, `damage_gt`, `damage_abs_err`, `fp_in_shadow`, `shadow_area`, `shadow_fp_rate`, `shadow_fp_road_pct`, `fp_in_shadow_share`.

### 5.2. Ở bảng tổng hợp theo tầng (`e1_summary_all_eval.csv`, `e1_summary_dark_potholes.csv`)
Gồm 14 cột chính (`REPORT_COLS`):
- `method`, `tier`, `n_images`
- `micro_precision`, `micro_recall`, `micro_f1`, `micro_iou`
- `micro_obj_precision`, `micro_obj_recall`
- `macro_damage_abs_err` (sai số tuyệt đối trung bình của `% hư hỏng`, đơn vị: điểm %)
- `micro_shadow_fp_road_pct` (`%` diện tích mặt đường bị báo nhầm trong bóng)
- `micro_fp_in_shadow_share` (tỉ trọng lỗi FP rơi trực tiếp vào vùng bóng)
- `micro_shadow_fp_rate` (tỉ lệ diện tích vùng bóng bị báo nhầm)
- `mean_ms` (thời gian chạy trung bình mỗi ảnh)

---

## 6. Toàn bộ tệp xuất ra (`experiments/outputs/e1/`)

Sau khi chạy xong, script tự động sinh **9 tệp** tại `experiments/outputs/e1/`:

| Tệp xuất ra | Loại | Nội dung & Cách dùng trong Báo cáo |
|---|---|---|
| `e1_per_image.csv` | Dữ liệu thô | Một dòng trên mỗi cặp ảnh và baseline, kèm mọi metric (kể cả `mcc`, `boundary_f1`, `hd95`). |
| `e1_summary_all_eval.csv` | Bảng tổng hợp | Bảng metric theo 3 tầng trên **toàn bộ 171 ảnh `eval`**. |
| `e1_summary_dark_potholes.csv` | Bảng tổng hợp | Bảng metric theo 3 tầng trên **67 ảnh ổ gà tối rõ** (`darkness <= 0.9`). |
| `e1_confounder_stats.csv` | Bảng kiểm chứng | So sánh đặc trưng nền/ổ gà giữa 3 tầng để lập luận cô lập nguyên nhân `C`. |
| `e1_controlled_shadow.csv` | Bảng đối chứng | Kết quả phủ bóng nhân tạo $k = 1.0 \to 0.4$ trên 59 ảnh `eval tier_1`. |
| `e1_summary.md` | Báo cáo Markdown | Gom sẵn 5 bảng trên ở định dạng Markdown để chép trực tiếp vào **Mục 4 Báo cáo**. |
| `fig1_e1_tier_trends.png` | Biểu đồ 2×2 | Đường cong suy giảm theo 3 tầng (`Micro-Precision`, `Micro-IoU`, `Sai số % hư hỏng`, `% mặt đường báo nhầm trong bóng`). |
| `fig2_e1_failure_cases.png` | Hình minh họa 4×4 | **4 ca thất bại tiêu biểu** (2 `tier_2` + 2 `tier_3`), so sánh `Ảnh gốc | Nhãn bóng | B0 Otsu | B2 Adaptive` với mã màu `TP / FP trong bóng / FP ngoài bóng / FN`. |
| `fig3_e1_controlled_shadow.png` | Biểu đồ 1×4 | Đường cong đối chứng cô lập bóng nhân tạo theo $k = 1.0 \to 0.4$. |

---

## 7. Tóm tắt kết quả chính quan sát được (Baseline chính `B2_adaptive_local`)

- **Trên toàn bộ 171 ảnh `eval`:**
  - `Micro-Precision` tụt từ **`0.083`** (`tier_1`) xuống **`0.043`** (`tier_2`) và **`0.042`** (`tier_3`).
  - `Micro-Obj-Recall` ở `tier_3` rơi về **`0.000`** (không phát hiện đúng ổ gà nào).
  - `Sai số % hư hỏng` tăng gần **8 lần**: từ **`2.54`** điểm % (`tier_1`) → **`9.40`** (`tier_2`) → **`19.88`** (`tier_3`).
  - `% Mặt đường báo nhầm trong bóng` vọt từ **`0.07%`** (`tier_1`) → **`8.05%`** (`tier_2`) → **`14.76%`** (`tier_3`), với **~78–79% tổng lỗi FP ở Tier 2–3 nằm trực tiếp bên trong vùng bóng**.
- **Trên tập con 67 ảnh ổ gà tối rõ (`darkness <= 0.9`):**
  - Xu hướng tụt sắc nét hơn nữa: `Micro-Precision` giảm **3 lần** (`0.125 → 0.105 → 0.042`), `Micro-IoU` giảm từ `0.092 → 0.037`.
- **Đối chứng bóng nhân tạo trên 59 ảnh `eval tier_1` (`k = 1.0 → 0.4`):**
  - Giữ cố định 100% ảnh gốc, chỉ giảm độ sáng vùng bóng 30% mặt đường: `Micro-Precision` của `B2` giảm **6 lần** (`0.125 → 0.021`), `Sai số % hư hỏng` tăng gần **10 lần** (`2.21 → 20.52` điểm %), `Shadow FP Rate` tăng từ `0.029 → 0.676` — khẳng định chắc chắn bóng đổ `C` là nguyên nhân trực tiếp làm sụp đổ baseline.
