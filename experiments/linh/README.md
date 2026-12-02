# Linh lane experiments

Nhánh này đo **một thách thức duy nhất**: độ cong của làn ego làm pipeline
khớp đường thẳng (B0) sụp ở đoạn xa. Phương pháp đề xuất là **Linh adaptive
curvature selector**: chọn giữa mô hình parabol P và hyperbola RANSAC bằng
bằng chứng ảnh, không dùng nhãn khi dự đoán.

Không train, không checkpoint. Toàn bộ là xử lý ảnh cổ điển.

## Đọc kết quả trong 30 giây

**EVAL 400 ảnh (báo cáo cuối, tham số khóa trên DEV):**

| Phương pháp | Acc@5 | MAE (chặn 50) | Endpoint (chặn 50) | Missing |
|---|---:|---:|---:|---:|
| B0 · đường thẳng | 49.81% | 17.54 | 33.16 | 0.88% |
| B1 · parabol riêng mỗi biên | 43.00% | 20.28 | 40.82 | 5.88% |
| P · parabol shared-bend | 60.29% | 11.57 | 25.77 | 0.00% |
| Hà · hyperbola RANSAC | 59.17% | 13.45 | 27.23 | 0.12% |
| Hạo v0.2 | 56.41% | 12.40 | 26.78 | 0.00% |
| **Linh selector** | **62.38%** | **10.95** | **23.93** | **0.00%** |

- Linh hơn B0 **+12.57 điểm**, hơn P **+2.09 điểm**, hơn hyperbola **+3.21 điểm**.
- Theo tầng: gần thẳng **68.96%**, cong nhẹ **68.08%**, cong rõ **50.03%**.
- Tập sạch 357 ảnh (`brightness > 90`, visibility pass): Linh **63.36%**, B0 51.09%, P 61.12%.
- Bản trước khi khóa tham số E2 đạt 61.91%; bản khóa mới **+0.47 điểm** toàn tập
  nhưng **−2.48 điểm ở tầng cong rõ**. Đây là trade-off thật, phân tích ở mục 9.

## 1. Tuyên bố thách thức (A/B/C)

### A. Bối cảnh, dữ liệu, thách thức

- **Tác vụ:** từ một ảnh camera 640×360, dự đoán vị trí ngang `x` của **hai biên
  làn ego** tại 22 hàng `y = 215, 220, …, 320`. Đây là bài toán hỗ trợ giữ làn /
  cảnh báo lệch làn.
- **Dữ liệu:** CULane thật, 600 ảnh DEV + 400 ảnh EVAL, tách theo clip. Chi tiết
  nguồn, giấy phép, nhãn ở mục 2 và `datasets_2.1/README.md`.
- **Thách thức C:** **độ cong của làn ego**, đo bằng `sagitta_px` — độ vồng của
  đường giữa làn so với dây cung, trong hệ 640×360. Ba tầng:
  `near_straight < 1.5 px`, `mild_curve 1.5–3.5 px`, `clear_curve ≥ 3.5 px`.
- **Hạn chế F:** B0 khớp **một đường thẳng cho mỗi biên**. Trên đường cong, đường
  thẳng khớp theo đoạn gần camera sẽ lệch dần ở đoạn xa. B0 tụt từ 52.87% (gần
  thẳng) xuống **38.89%** (cong rõ); endpoint trung bình 38.88 px ở cong rõ.
- **Giả định thu hẹp:** camera cố định, đường phẳng cục bộ, chỉ có hai biên làn ego,
  ảnh ban ngày; bỏ qua theo dõi thời gian (single frame). Các chiều khó khác được
  giữ gần như cố định bằng cách so sánh trong cùng bộ ảnh, cùng clip và các tầng
  brightness/paint support (mục 6).

### B. Lý thuyết của giải pháp

- **Kỹ thuật P:** với mỗi ảnh, tính hai candidate:
  1. **P** — parabol `x = a·t² + b·t + c` cho từng biên, `t ∈ [-1,1]` trên 22 hàng;
     hai biên dùng chung độ cong, có prior bề rộng/tâm làn và hiệu chỉnh đuôi dưới
     nắp ca-pô (hàng > 270).
  2. **Hyperbola RANSAC** — mô hình camera lỗ kim `x = k/(y−h) + b(y−h) + c`
     (Kluge), độ cong `k` chung cho hai biên, neo độ dốc theo Hough, cửa sổ trượt
     trên mặt đường.
- **Selector:** B1 (parabol riêng mỗi biên, chỉ dùng tín hiệu ridge) cho một ước
  lượng độ cong **không dùng nhãn**. Nếu độ vồng B1 > 6.0 px **hoặc** P và
  hyperbola lệch nhau > 80 px ở đầu xa, chọn P; ngược lại chọn hyperbola.
  Sau đó nếu candidate P vi phạm prior bề rộng/tâm làn mạnh hơn hyperbola, đổi
  sang hyperbola (geometry margin 0). Cuối cùng co phần ngoại suy dưới nắp ca-pô
  với hệ số 0.95 quanh hàng 270.
- **Cơ chế:** đường thẳng là trường hợp riêng của cả parabol và hyperbola. Thêm
  bậc hai (P) hoặc `1/(y−h)` (hyperbola) tạo đúng bậc tự do mà C phá vỡ, nên sai
  số không còn tăng tuyến tính theo khoảng cách. Selector chỉ dùng các đại lượng
  ảnh (độ vồng B1, bất đồng đầu xa, prior hình học), nên không rò rỉ nhãn.
- **Dự đoán điểm gãy (viết trước E4):** gate chuyển sang P khi B1 sagitta > 6 px;
  P bị chặn độ cong ở `bend_limit = 8 px`; hyperbola có `k_max = 25 px`. Vì vậy
  dự đoán **điểm gãy đầu tiên của selector là +8 px** sagitta thêm vào, và vùng
  còn dùng được kéo dài tối đa đến ~25 px nếu fallback hyperbola hoạt động.

### C. Tiêu chí kiểm chứng

- **Thước đo chính:** `Acc@5` — tỷ lệ 44 điểm (22 hàng × 2 biên) có sai lệch ngang
  ≤ 5 px. Kèm `MAE cap 50`, `endpoint cap 50` (sai số lớn nhất trong 4 đầu mút,
  chặn 50), `missing` (tỷ lệ điểm không dự đoán được).
- **Baseline:** B0 (đường thẳng mỗi biên, robust fit) là baseline chính; B1, P,
  hyperbola Hà và Hạo v0.2 là các mốc phụ.
- **Báo cáo:** mọi bảng đều theo tầng C; tham số chọn trên DEV, EVAL chỉ đọc một
  lần ở `final_eval.py`.

## 2. Dữ liệu

Chi tiết đầy đủ: [`datasets_2.1/README.md`](../../datasets_2.1/README.md).

| Mục | Giá trị |
|---|---|
| Nguồn | CULane (CUHK/SenseTime), <https://xingangpan.github.io/projects/CULane.html> |
| Giấy phép | phi thương mại, phải trích dẫn, **không phân phối lại ảnh gốc** |
| Trích dẫn | X. Pan et al., “Spatial As Deep: Spatial CNN for Traffic Scene Understanding,” AAAI 2018 |
| Ảnh gốc | 1640×590; nhãn `*.lines.txt` |
| DEV | 600 ảnh: 150 gần thẳng / 200 cong nhẹ / 250 cong rõ |
| EVAL | 400 ảnh: 134 / 133 / 133; 188 clip |
| Tập sạch | 882 ảnh (DEV 525, EVAL 357), `visibility_status=auto_pass_needs_review`, brightness > 90 |
| TuSimple | 252 frame từ mirror HuggingFace Apache-2.0; **chưa dùng để so sánh** vì detector tune cho CULane |

**Cường độ C.** Với 22 điểm nhãn `x̄(y)` của đường giữa hai biên, fit
`x̄ = a·t² + b·t + c`, `t = linspace(-1,1,22)`. Định nghĩa `sagitta_px = |a|`.
Ngưỡng tầng đúng bằng ngưỡng bộ gốc: 1.5 px và 3.5 px.

**Nhãn tham chiếu.** Đọc `*.lines.txt`, scale `(640/1640, 360/590)`, nội suy `x`
tại 22 hàng 215..320, chọn biên trái/phải gần tâm ảnh, loại mẫu có bề rộng làn
không hợp lệ. Nhãn chỉ dùng để chấm điểm; detector không đọc nhãn.

**Vì sao phân tầng.** Một con số trung bình che mất hiện tượng: B0 gần như nhau ở
gần thẳng và cong nhẹ nhưng sụp ở cong rõ. Toàn bộ E1–E4 vì vậy báo cáo theo tầng.

## 3. Phương pháp và tham số khóa

Pipeline một ảnh:

```
ảnh 640×360
  ├─ B0: ridge points → robust line mỗi biên
  ├─ B1: ridge points → robust parabol riêng mỗi biên  → sagitta ước lượng
  ├─ P : ridge points → joint search shared-bend + prior + Huber refine
  ├─ HA: top-hat + màu sơn → tâm vạch → Hough neo → hyperbola RANSAC
  └─ Linh: gate(sagitta B1, lệch đầu xa) + geometry tie-break + hood-tail shrink
```

Tham số được E2 chọn trên DEV và ghi trong
`outputs/e2/selected_params.json`:

| Thành phần | Tham số | Giá trị khóa |
|---|---|---:|
| Selector | `curve_threshold` | 6.0 px |
| Selector | `far_disagreement` | 80 px |
| Selector | `tail_alpha` / `tail_anchor` | 0.95 / 270 |
| Selector | `geometry_margin` | 0.0 |
| P | `bend_limit` | 8 px |
| Hyperbola | `inlier_px` / `min_points` | 4.0 / 12 |

Các giá trị này cũng là default trong `src/linh_/method.py`, nên demo và
experiment dùng cùng một cấu hình.

**Mức “mới” (Mục 5.1):** Mức 2–3. Nhóm không phát minh mô hình parabol/hyperbola;
đóng góp là **ghép hai mô hình có cơ chế bù nhau** và **gate ảnh-only** dựa trên
độ vồng B1 + bất đồng đầu xa + prior hình học, kèm dự đoán định lượng điểm gãy
được kiểm chứng ở E4.

## 4. Cài đặt và chạy lại

Yêu cầu: Python ≥ 3.11, `opencv-python`, `numpy`, `pandas`, `matplotlib`, `scipy`.

```bash
.venv/bin/python -m pip install -r requirements.txt
```

Dữ liệu: repo dùng `data_2/` (ảnh gốc CULane) và `datasets_2.1/` (manifest sạch).
Nếu chưa có ảnh gốc, xem `data_2/README.md` để tải CULane.

Chạy đủ chuỗi (tham số chỉ chọn trên DEV):

```bash
# 1) E2: quét tham số trên DEV, khóa selected_params.json
.venv/bin/python experiments/linh/e2_parameters.py \
  --output-dir experiments/linh/outputs/e2

# 2) E1: chứng cứ baseline hỏng theo tầng
.venv/bin/python experiments/linh/e1_diagnostic.py \
  --params experiments/linh/outputs/e2/selected_params.json \
  --output-dir experiments/linh/outputs/e1

# 3) E3: ablation trên EVAL
.venv/bin/python experiments/linh/e3_ablation.py \
  --params experiments/linh/outputs/e2/selected_params.json \
  --output-dir experiments/linh/outputs/e3

# 4) E4: điểm gãy trên EVAL + quét cong có kiểm soát
.venv/bin/python experiments/linh/e4_breakpoint.py \
  --params experiments/linh/outputs/e2/selected_params.json \
  --output-dir experiments/linh/outputs/e4

# 5) Bảng EVAL cuối (400 ảnh + tập sạch 357)
.venv/bin/python experiments/linh/final_eval.py \
  --params experiments/linh/outputs/e2/selected_params.json \
  --output-dir experiments/linh/outputs/final_eval
```

Chạy nhanh để kiểm tra code (mỗi tầng vài ảnh):

```bash
.venv/bin/python experiments/linh/e1_diagnostic.py --limit 30 --output-dir /tmp/linh_e1
```

## 5. E1 — Chứng cứ thách thức

Chạy B0/B1/P/Linh trên EVAL 400 ảnh, báo cáo theo tầng:

| Tầng | PP | Ảnh | Clip | Acc@5 | MAE | Endpoint |
|---|---|---:|---:|---:|---:|---:|
| gần thẳng | B0 | 134 | 134 | 52.87% | 15.61 | 30.27 |
| gần thẳng | B1 | 134 | 134 | 42.50% | 19.43 | 41.77 |
| gần thẳng | P | 134 | 134 | 63.38% | 8.78 | 22.40 |
| gần thẳng | Linh | 134 | 134 | 68.96% | 7.60 | 18.46 |
| cong nhẹ | B0 | 133 | 88 | 57.66% | 15.79 | 30.36 |
| cong nhẹ | B1 | 133 | 88 | 48.46% | 18.71 | 38.45 |
| cong nhẹ | P | 133 | 88 | 64.30% | 10.96 | 24.10 |
| cong nhẹ | Linh | 133 | 88 | 68.08% | 9.45 | 20.92 |
| cong rõ | B0 | 133 | 49 | **38.89%** | 21.24 | 38.88 |
| cong rõ | B1 | 133 | 49 | 38.04% | 22.70 | 42.23 |
| cong rõ | P | 133 | 49 | **53.16%** | 15.00 | 30.83 |
| cong rõ | Linh | 133 | 49 | 50.03% | 15.81 | 32.46 |

Theo bin cong mịn (B0 / Linh, số ảnh):

| sagitta (px) | 0–1 | 1–2 | 2–3.5 | 3.5–5 | 5–8 | 8–12 | 12–20 |
|---|---:|---:|---:|---:|---:|---:|---:|
| n | 129 | 73 | 65 | 54 | 43 | 19 | 16 |
| B0 | 52.98% | 56.35% | 58.53% | 44.02% | 34.25% | 33.13% | 40.34% |
| Linh | 69.01% | 67.50% | 68.71% | 52.19% | 47.41% | 46.17% | 54.97% |

B0 sụp rõ từ bin `3.5–5 px`; đây là biên của tầng cong rõ, không phải một mức
trung bình bị kéo bởi vài ảnh.

**Giữ các chiều khó khác gần như cố định.** Ba tầng có brightness trung bình
104.7 / 107.2 / 110.9 và paint support 0.420 / 0.427 / 0.434 — gần như nhau.
Trong 9 ô brightness × paint, clear thấp hơn near ở 6 ô, bằng ở 2 ô, và ô còn lại
chỉ có 3 ảnh. Vì vậy không thể quy toàn bộ mức tụt cho ánh sáng hay paint.

Hồi quy OLS trên Acc@5 của B0 (chuẩn hóa từng biến):

| Biến | Hệ số Acc@5 | Hệ số endpoint |
|---|---:|---:|
| sagitta | **−0.083** | **+5.43 px** |
| brightness | +0.049 | −3.78 px |
| min_paint | +0.118 | −7.34 px |
| R² | 0.180 | 0.205 |

Paint support là biến mạnh nhất, nhưng nó là **khả năng nhìn thấy vạch**, không
phải độ cong; trong cùng mức paint, B0 vẫn tụt khi sang tầng cong. Kết luận E1:
C là nguyên nhân chính của kiểu hỏng “đường thẳng lệch dần ở đầu xa”.

Ba ảnh hỏng tiêu biểu (đều cong rõ, paint ≥ 0.50, brightness ≥ 98):

| Ảnh | sagitta | B0 Acc@5 | Linh Acc@5 |
|---|---:|---:|---:|
| `driver_100_30frame/05251423_0415.MP4/00180.jpg` | 5.20 | 0.0% | 43.2% |
| `driver_100_30frame/05251309_0397.MP4/04680.jpg` | 5.48 | 4.5% | 52.3% |
| `driver_100_30frame/05251721_0470.MP4/05010.jpg` | 4.74 | 6.8% | 50.0% |

Xem `outputs/e1/failure_cases.png`, `failure_curve.png`,
`outputs/e1/covariates.csv`, `matched_summary.csv`, `evidence.json`.

## 6. E2 — Khảo sát tham số (DEV)

Mỗi tham số quét ≥ 3 giá trị trên **toàn bộ 600 ảnh DEV**, các tham số khác giữ
mặc định. Xếp hạng bằng trung bình Acc@5 của ba tầng (tier-balanced) để không bị
tầng cong rõ (250 ảnh) lấn át. Chỉ rời default nếu hơn ≥ 0.05 điểm.

| Tham số | Default | Chọn | Delta tier-balanced |
|---|---:|---:|---:|
| selector `curve_threshold` | 3.5 | **6.0** | +0.54 pp |
| selector `far_disagreement` | 80 | 80 | 0.00 |
| selector `tail_alpha` | 0.95 | 0.95 | 0.00 |
| selector `geometry_margin` | 2.0 | **0.0** | +1.30 pp |
| P `bend_limit` | 16 | **8** | +0.06 pp |
| hyperbola `inlier_px` | 3.0 | **4.0** | +0.09 pp |
| hyperbola `min_points` | 12 | 12 | 0.00 |

Ghép các giá trị đã chọn: DEV tier-balanced **55.09%** so với default **53.41%**
(+1.69 pp). Đây là cấu hình được khóa và dùng cho E1/E3/E4/final.

Diễn giải theo lý thuyết:

- `curve_threshold` tăng 3.5 → 6.0 làm gate ít chọn P hơn ở vùng cong nhẹ. Trên
  DEV, hyperbola ổn định hơn P ở các frame cong vừa; đổi lại tầng cong rõ mất một
  phần lợi thế của P (thấy rõ ở final: clear 50.03% so với P 53.16%).
- `geometry_margin = 0` cho phép prior bề rộng/tâm làn đổi sang hyperbola sớm hơn;
  đây là mức tăng lớn nhất trên DEV (+1.30 pp).
- `bend_limit = 8` và `inlier_px = 4` chỉ hơn rất nhẹ; E4 cho thấy `bend_limit`
  trực tiếp quyết định điểm gãy +8 px.

Xem `outputs/e2/ranking.csv`, `sweep_summary.csv`, `selected_params.json`,
`pipeline_steps.png` (5 bước pipeline) và `sweep_examples_*.png` (ảnh song song
theo giá trị tham số: curve threshold, bend limit, inlier).

## 7. E3 — Ablation trên EVAL

Cùng 400 ảnh, cùng candidate P/hyperbola; chỉ đổi thành phần selector:

| Cấu hình | Acc@5 | MAE | Endpoint | Ý nghĩa |
|---|---:|---:|---:|---|
| B0 | 49.81% | 17.54 | 33.16 | baseline |
| P only (`force=p`) | 60.94% | 11.44 | 25.12 | bỏ nhánh hyperbola |
| Hyperbola only (`force=hyperbola`) | 59.17% | 13.45 | 27.23 | bỏ nhánh P/gate |
| `no_far_gate` | 61.68% | 12.02 | 25.00 | bỏ điều kiện lệch đầu xa |
| `no_geometry` | 61.48% | 11.29 | 24.94 | bỏ prior hình học |
| `no_tail_shrink` | 62.41% | 10.99 | 24.11 | bỏ co đuôi ca-pô |
| **Linh đầy đủ** | **62.38%** | **10.95** | **23.93** | |

Theo tầng:

| Tầng | B0 | P only | Hyperbola only | Linh | no_far | no_geometry | no_tail |
|---|---:|---:|---:|---:|---:|---:|---:|
| gần thẳng | 52.87 | 63.60 | 64.35 | **68.96** | 67.25 | 65.30 | 69.40 |
| cong nhẹ | 57.66 | 65.98 | 66.70 | **68.08** | 68.73 | 67.04 | 67.75 |
| cong rõ | 38.89 | **53.21** | 46.43 | 50.03 | 49.03 | 52.08 | 50.03 |

Kết luận E3:

- Bỏ **gate** (dùng cố định một nhánh) làm mất **1.4–3.2 điểm** toàn tập; gate là
  thành phần xử lý C, không phải trang trí.
- Lợi ích của gate tập trung ở **gần thẳng + cong nhẹ**; ở cong rõ, P-only vẫn
  tốt hơn selector 3.18 điểm. Đây là mặt yếu đã biết, không giấu.
- Bỏ `geometry_margin` mất 0.90 điểm toàn tập, chủ yếu ở gần thẳng (−3.66 pp), nên
  prior hình học có đóng góp thật.
- Bỏ `tail_shrink` **không tệ hơn** (62.41% so với 62.38%) với cấu hình mới; co đuôi
  ca-pô không còn là thành phần “chịu lực”. Báo cáo trung thực: với `geometry_margin=0`,
  phần lớn frame đã lấy hyperbola (đã có hood correction riêng), nên tail shrink
  của selector gần như không đổi kết quả.

Xem `outputs/e3/summary.csv`, `delta_from_linh_pp.csv`, `ablation.png`,
`branch_example.png`.

## 8. E4 — Điểm gãy

### Dự đoán (viết trước khi chạy)

Gate chuyển sang P khi B1 sagitta > 6 px; P bị chặn ở **8 px**; hyperbola có
`k_max = 25 px`. Dự đoán: selector gãy đầu tiên ở **+8 px** sagitta thêm vào,
và chỉ có thể dùng đến ~25 px nếu fallback hyperbola thực sự được chọn.

### Quét cong có kiểm soát

16 frame gần thẳng khác clip, mỗi frame được warp thêm `level·(t²−1)` px vào ảnh
và nhãn, nên C là biến duy nhất thay đổi:

| Thêm (px) | B0 | P | Hyperbola | Linh |
|---:|---:|---:|---:|---:|
| 0 | 98.4% | 94.5% | 93.6% | 95.9% |
| 4 | 80.1% | 87.2% | 78.7% | 84.1% |
| **8** | 64.8% | 77.8% | 58.7% | **72.6%** |
| 12 | 57.8% | 72.0% | 55.5% | 68.6% |
| 16 | 52.4% | 70.6% | 51.0% | 67.6% |
| 20 | 47.7% | 67.9% | 46.2% | 64.3% |
| 24 | 46.2% | 59.7% | 43.5% | 59.1% |
| 32 | 41.1% | 48.9% | 28.1% | 49.0% |

Ngưỡng “ngừng hoạt động” đặt trước: Acc@5 < 75% ở **hai mức liên tiếp**.

| Phương pháp | Điểm gãy quan sát |
|---|---:|
| B0 | +8 px |
| B1 | +4 px |
| P | +12 px |
| Hyperbola | +8 px |
| **Linh** | **+8 px** |

**Đối chiếu dự đoán:** dự đoán +8 px, quan sát +8 px → **khớp**. Cơ chế đúng là
`bend_limit = 8 px`: tại +8 px, P bắt đầu bão hòa và selector mất lợi thế; tại
+12 px trở đi nó vẫn tốt hơn B0 nhưng dưới ngưỡng 75%. Hyperbola không cứu được
vì gate/geometry vẫn chọn P ở vùng này.

### Dữ liệu thật, bin mịn

| sagitta (px) | n | clip | B0 | P | Hyperbola | Linh |
|---|---:|---:|---:|---:|---:|---:|
| 0–1 | 129 | 129 | 52.98 | 63.04 | 63.76 | **69.01** |
| 1–2 | 73 | 57 | 56.35 | 62.73 | 68.93 | 67.50 |
| 2–3.5 | 65 | 54 | 58.53 | 66.68 | 65.17 | **68.71** |
| 3.5–5 | 54 | 30 | 44.02 | **56.10** | 51.01 | 52.19 |
| 5–8 | 43 | 25 | 34.25 | **48.78** | 41.01 | 47.41 |
| 8–12 | 19 | 10 | 33.13 | **47.98** | 40.19 | 46.17 |
| 12–20 | 16 | 8 | 40.34 | **62.07** | 53.30 | 55.04 |

Ở dữ liệu thật, P thắng ở cong rõ; selector thắng ở gần thẳng/cong nhẹ. Đây là
lý do trade-off toàn tập nghiêng về selector nhưng không thắng mọi tầng.

Xem `outputs/e4/breakpoint.json`, `curvature_sweep.png`,
`controlled_summary.csv`, `controlled_example.png`.

## 9. Kết quả EVAL cuối

### Toàn tập 400 ảnh

| Phương pháp | Acc@5 | Trái | Phải | MAE | Endpoint | Missing |
|---|---:|---:|---:|---:|---:|---:|
| B0 | 49.81% | 51.53% | 48.09% | 17.54 | 33.16 | 0.88% |
| B1 | 43.00% | 45.65% | 40.35% | 20.28 | 40.82 | 5.88% |
| P | 60.29% | 64.39% | 56.19% | 11.57 | 25.77 | 0.00% |
| Hà Hough | 57.10% | 54.36% | 59.83% | 13.88 | 27.90 | 2.88% |
| Hà hyperbola | 59.17% | 56.97% | 61.38% | 13.45 | 27.23 | 0.12% |
| Hạo v0.2 | 56.41% | 59.78% | 53.05% | 12.40 | 26.78 | 0.00% |
| **Linh** | **62.38%** | 63.61% | 61.14% | **10.95** | **23.93** | **0.00%** |

### Theo tầng

| Tầng | B0 | P | Hà hyperbola | Linh |
|---|---:|---:|---:|---:|
| gần thẳng (134) | 52.87% | 63.38% | 64.35% | **68.96%** |
| cong nhẹ (133) | 57.66% | 64.30% | 66.70% | **68.08%** |
| cong rõ (133) | 38.89% | **53.16%** | 46.43% | 50.03% |

### Tập sạch 357 ảnh

| Phương pháp | Acc@5 | MAE | Endpoint | Missing |
|---|---:|---:|---:|---:|
| B0 | 51.09% | 16.78 | 32.51 | 0.98% |
| P | 61.12% | 11.15 | 25.57 | 0.00% |
| Hà hyperbola | 59.81% | 13.02 | 26.79 | 0.14% |
| **Linh** | **63.36%** | **10.47** | **23.58** | **0.00%** |

Tập sạch theo tầng: gần thẳng Linh 68.99%, cong nhẹ 67.81%, cong rõ 52.45%.

So với bản trước khi khóa E2 (61.91% toàn tập, 62.92% sạch): bản khóa tăng nhẹ
toàn tập nhờ gần thẳng (+3.90 pp) và cong nhẹ (≈0), nhưng **giảm 2.48 pp ở cong rõ**
do `curve_threshold` 6.0 và `geometry_margin` 0 chọn hyperbola nhiều hơn. Đây là
đánh đổi có ý thức từ DEV; không tinh chỉnh lại trên EVAL.

Ảnh ví dụ: `outputs/final_eval/comparison.png` (sinh cục bộ, **không commit**;
xem mục 11). Bảng đầy đủ:
`outputs/final_eval/summary.csv`, `by_tier.csv`, `clean_summary.csv`,
`clean_by_tier.csv`, `final_summary.json`.

## 10. Phân tích thất bại và giới hạn

1. **Cong rõ vẫn là điểm yếu.** Linh 50.03% < P 53.16% ở tầng cong rõ. Nguyên nhân
   trực tiếp: gate 6.0 px chọn P ít hơn, trong khi P xử lý cong rõ tốt hơn hẳn
   hyperbola (53.16% so với 46.43%). Nếu mục tiêu ưu tiên cong rõ, hạ
   `curve_threshold` về ~3.5 sẽ tốt hơn nhưng mất điểm gần thẳng/cong nhẹ.
2. **Tail shrink không còn “chịu lực”.** E3 cho thấy bỏ nó không giảm Acc@5
   (62.41% so với 62.38%), dù endpoint hơi tăng. Với `geometry_margin=0`, phần lớn
   frame đã dùng hyperbola (có hood correction riêng), nên hệ số 0.95 hầu như
   không đổi kết quả. Đây là thành phần nên bỏ hoặc gộp vào hyperbola.
3. **Điểm gãy +8 px đến sớm hơn vùng cong thật.** Dữ liệu EVAL có sagitta tới
   ~26.6 px; selector chỉ còn tốt hơn B0 (không còn đạt 75%) sau +8 px. Dự đoán
   đúng, nhưng cho thấy `bend_limit=8` là trần thực tế; muốn mở rộng phải tăng
   `bend_limit` hoặc để hyperbola đảm nhận vùng >8 px.
4. **Không dùng temporal tracking.** Mỗi frame độc lập; video chỉ để demo. Sai số
   có thể giảm nếu dùng smooth/tracking, nhưng nằm ngoài phạm vi bài.
5. **TuSimple chưa so sánh được.** Detector tune cho CULane 1640×590; trên
   TuSimple 1280×720 guide/prior sai. Chỉ dùng gallery kiểm tra nhãn.
6. **Acc@5 tuyệt đối thấp** vì dung sai 5 px trên 22 hàng rất chặt và nhãn CULane
   có nhiễu; so sánh tương đối giữa các phương pháp trên cùng dữ liệu mới là phần
   có ý nghĩa.

## 11. Bản đồ artifact

| Thí nghiệm | Tệp chính |
|---|---|
| E1 | `outputs/e1/{summary.csv,covariates.csv,matched_summary.csv,evidence.json,failure_cases.png,failure_curve.png}` |
| E2 | `outputs/e2/{ranking.csv,sweep_summary.csv,selection_log.csv,selected_params.json,pipeline_steps.png,sweep_examples_*.png}` |
| E3 | `outputs/e3/{summary.csv,delta_from_linh_pp.csv,ablation.png,branch_example.png}` |
| E4 | `outputs/e4/{real_summary.csv,controlled_summary.csv,breakpoint.json,curvature_sweep.png,controlled_example.png}` |
| Final | `outputs/final_eval/{summary.csv,by_tier.csv,clean_summary.csv,clean_by_tier.csv,final_summary.json,comparison.png}` |
| Code | `e1_diagnostic.py`, `e2_parameters.py`, `e3_ablation.py`, `e4_breakpoint.py`, `final_eval.py`, `shared.py` |
| Method | `src/linh_/method.py`, `src/linh_/demo_plugin.py` |
| Data | `datasets_2.1/README.md`, `data_2/manifest.csv` |

**Ảnh và video không commit.** Các tệp `.png`, `.jpg`, `.mp4` dưới `outputs/`
được sinh lại bằng các lệnh ở mục 4; Git chỉ giữ CSV/JSON/Markdown. Ảnh gốc
CULane tải theo hướng dẫn `data_2/README.md` (giấy phép cấm phân phối lại);
TuSimple tải từ [Hugging Face `dotblue/TuSimple`](https://huggingface.co/datasets/dotblue/TuSimple).

`experiments/linh/full/` và `clean90/` là kết quả **trước khi khóa tham số E2**
(giữ để đối chiếu lịch sử). Kết quả dùng để báo cáo là `outputs/final_eval/`.

## 12. Đối chiếu yêu cầu đề

| Yêu cầu | Nơi đáp ứng |
|---|---|
| Tuyên bố A/B/C | mục 1 |
| Nguồn gốc, quy mô, cách đo C, phân tầng, nhãn | mục 2, `datasets_2.1/README.md` |
| Baseline + phương pháp đề xuất | mục 3, `src/linh_/` |
| E1 chứng cứ thách thức | mục 5, `outputs/e1/` |
| E2 khảo sát tham số + ảnh trung gian | mục 6, `outputs/e2/` |
| E3 ablation | mục 7, `outputs/e3/` |
| E4 điểm gãy | mục 8, `outputs/e4/` |
| So sánh định lượng theo tầng | mục 9 |
| Phân tích thất bại trung thực | mục 10 |
| Tái lập | mục 4, `selected_params.json` |

## Ghi chú kỹ thuật

- Không dùng metric TuSimple `LaneEval.bench` làm metric chính: metric đó không
  one-to-one và không phân biệt trái/phải.
- Mọi phương pháp dùng cùng 22 hàng, cùng ảnh, cùng split; tham số không retune
  trên EVAL.
- `Acc@5` trên 44 điểm; `MAE/endpoint` chặn tại 50 px trước khi lấy trung bình.
