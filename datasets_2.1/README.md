# Bộ dữ liệu sạch cho thí nghiệm làn xe (v2.1)

Thư mục này chứa **manifest, ảnh thu nhỏ và gallery** của hai bộ dữ liệu làn xe.
Ảnh gốc không nằm ở đây: manifest trỏ về `../../data_2/...` (CULane) và
`../../data/hao_lane_detection/tusimple/...` (TuSimple).

## Đọc nhanh cấu trúc

```
datasets_2.1/
├── README.md                     # tệp này
├── culane_clean/
│   ├── manifest.csv              # 882 dòng: DEV 525 + EVAL 357
│   ├── grid_all.jpg              # 882 frame trong một ảnh
│   ├── grid_eval.jpg             # 357 frame EVAL
│   ├── thumbs/                   # sinh tự động, KHÔNG commit
│   ├── compare/                  # sinh tự động, KHÔNG commit
│   ├── gallery.html              # sinh tự động, KHÔNG commit
│   ├── gallery_results.html      # sinh tự động, KHÔNG commit
│   └── compare.html              # sinh tự động, KHÔNG commit
└── tusimple_clean/
    ├── manifest.csv              # 252 frame hợp lệ
    ├── grid.jpg                  # sinh tự động, KHÔNG commit
    └── gallery.html              # sinh tự động, KHÔNG commit
```

`manifest.csv` là nguồn sự thật duy nhất và là phần **được commit**. Các thư mục
`thumbs/`, `compare/` và các tệp `*.html`, `grid*.jpg`, `preview.png` là **sản
phẩm sinh tự động, không đưa lên Git**; dựng lại bằng lệnh ở cuối tệp.

**Ảnh gốc không nằm trong Git.** CULane cấm phân phối lại ảnh; TuSimple lấy từ
mirror Hugging Face. Repo chỉ giữ manifest trỏ tới ảnh đã tải trên máy.

## Ý nghĩa từng cột trong manifest

| Cột | Ý nghĩa |
|---|---|
| `split` | `dev` (chọn tham số) hoặc `eval` (báo cáo cuối). Hai tập tách theo clip. |
| `tier` | Tầng độ cong: `near_straight`, `mild_curve`, `clear_curve`. |
| `image` | Đường dẫn ảnh, **tương đối so với thư mục chứa manifest**. |
| `label` | Đường dẫn nhãn gốc CULane `*.lines.txt`, tương đối như trên. |
| `source_image` | Đường dẫn ảnh trong bộ gốc, dùng để truy vết. |
| `clip` | Tên clip/video; mọi phép chia tập đều tách theo clip để tránh rò rỉ. |
| `source_category` | Danh mục gốc của CULane (`train`, `val`, `normal`, `curve`). |
| `sagitta_px` | Cường độ cong C: độ vồng đường giữa làn trong hệ 640×360 (px). |
| `left_paint`, `right_paint` | Tỷ lệ hàng có bằng chứng sơn trắng/vàng gần biên trái/phải. |
| `visibility_status` | `auto_pass_needs_review` (đạt sàng lọc) hoặc `weak_support_needs_review`. |
| `ego_x_640` | Nhãn tham chiếu: `[[x_left 22 điểm], [x_right 22 điểm]]` tại các hàng 215, 220, …, 320. |

Ví dụ một dòng (rút gọn):

```csv
split,tier,image,label,clip,sagitta_px,ego_x_640
eval,mild_curve,../../data_2/eval/images/driver_100_30frame/.../00180.jpg,...,driver_100_30frame/05251423_0415.MP4,2.41,"[[...22 số...],[...22 số...]]"
```

## 1. CULane clean

### Nguồn và giấy phép

- Bộ gốc: **CULane** của CUHK/SenseTime, <https://xingangpan.github.io/projects/CULane.html>.
- Giấy phép: dùng phi thương mại, phải trích dẫn, **không được phân phối lại ảnh gốc**.
- Trích dẫn: X. Pan, J. Shi, P. Luo, X. Wang and X. Tang, "Spatial As Deep: Spatial CNN for
  Traffic Scene Understanding," *AAAI*, 2018.
- Ảnh gốc: 1640×590; nhãn `*.lines.txt` là tọa độ tâm vạch.

### Quy mô

| Tập | Gần thẳng | Cong nhẹ | Cong rõ | Tổng | Số clip |
|---|---:|---:|---:|---:|---:|
| DEV | 121 | 178 | 226 | 525 | — |
| EVAL | 123 | 121 | 113 | 357 | — |

Bản đầy đủ trước khi lọc sáng (`data_2/manifest.csv`): DEV 600, EVAL 400
(150/200/250 và 134/133/133). Bộ sạch giữ các ảnh có
`visibility_status == auto_pass_needs_review` và độ sáng xám trung bình `> 90`.

### Cách C xuất hiện và cách đo

C là **độ cong của làn ego**. Với 22 điểm nhãn tại các hàng `y = 215..320`
trong hệ 640×360, gọi `x̄(y)` là trung bình hai biên. Fit bậc hai
`x̄(y) = a·t² + b·t + c` với `t = linspace(-1, 1, 22)`. Cường độ:

```
sagitta_px = |a|
```

Đây là độ lệch của đường giữa so với dây cung nối hai đầu, tính bằng pixel.
Phân tầng dùng đúng ngưỡng của bộ gốc:

| Tầng | Điều kiện | Ý nghĩa |
|---|---|---|
| `near_straight` | `sagitta_px < 1.5` | gần thẳng |
| `mild_curve` | `1.5 ≤ sagitta_px < 3.5` | cong nhẹ |
| `clear_curve` | `sagitta_px ≥ 3.5` | cong rõ |

### Nhãn tham chiếu

1. Đọc từng vạch trong `*.lines.txt` (cặp `x y` gốc 1640×590).
2. Nhân với `(640/1640, 360/590)` để đưa về hệ 640×360.
3. Nội suy tuyến tính `x` tại 22 hàng `215..320`; loại vạch không phủ đủ dải hàng.
4. Chọn **biên trái** là vạch có `x` tại hàng cuối nhỏ hơn 320, **biên phải** là vạch
   có `x` lớn hơn 320; ưu tiên vạch gần tâm nhất.
5. Loại mẫu nếu bề rộng làn nhỏ hơn 20 px hoặc bề rộng tại hàng cuối ngoài `[65, 520]`.
6. Nhãn cuối `ego_x_640` là 22 giá trị `x` cho mỗi biên. Không dùng nhãn để tính
   đầu vào của detector; nhãn chỉ dùng để chấm điểm.

## 2. TuSimple clean

- Nguồn ảnh: mirror HuggingFace [`dotblue/TuSimple`](https://huggingface.co/datasets/dotblue/TuSimple), giấy phép Apache-2.0.
- Chỉ commit `manifest.csv` và README; ảnh/frame tải từ Hugging Face, không đưa lên remote.
- 252 frame hợp lệ: 250 `near_straight`, 2 `mild_curve`.
- Ảnh 1280×720, nhãn `h_samples` 240..710.
- **Chưa dùng để so sánh detector**: các detector trong repo đang tune cho CULane
  1640×590; trên TuSimple cần retune `_guide_grids` và prior bề rộng/tâm làn.

## Dựng lại

Từ thư mục gốc repo:

```bash
# 1) Lọc CULane sáng, sinh datasets_2.1/culane_clean/manifest.csv
.venv/bin/python scripts/linh/make_clean_culane.py \
  --output datasets_2.1/culane_clean --min-brightness 90

# 2) Gallery ảnh gốc
.venv/bin/python scripts/linh/make_gallery.py \
  --manifest datasets_2.1/culane_clean/manifest.csv \
  --out datasets_2.1/culane_clean \
  --title "CULane clean · 882 frames"

# 3) Grid toàn bộ / EVAL
.venv/bin/python scripts/linh/make_grid.py \
  --manifest datasets_2.1/culane_clean/manifest.csv \
  --out datasets_2.1/culane_clean/grid_all.jpg --cols 28 --width 128 --height 72
.venv/bin/python scripts/linh/make_grid.py \
  --manifest datasets_2.1/culane_clean/manifest.csv --split eval \
  --out datasets_2.1/culane_clean/grid_eval.jpg

# 4) HTML so sánh B0 vs Linh
.venv/bin/python scripts/linh/make_compare_html.py \
  --manifest datasets_2.1/culane_clean/manifest.csv \
  --out datasets_2.1/culane_clean

# 5) Gallery kết quả từng frame
.venv/bin/python scripts/linh/make_result_gallery.py \
  --manifest datasets_2.1/culane_clean/manifest.csv --split eval \
  --out datasets_2.1/culane_clean --title "CULane clean EVAL · B0 vs Linh"
```

TuSimple:

```bash
.venv/bin/python scripts/linh/make_tusimple_clean.py
.venv/bin/python scripts/linh/make_gallery.py \
  --manifest datasets_2.1/tusimple_clean/manifest.csv \
  --out datasets_2.1/tusimple_clean --title "TuSimple clean · 252 frames"
```
