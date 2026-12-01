# Hà — Hai biên làn xe trên đường cong: Hough vs hyperbol RANSAC

Phiên bản riêng theo quy ước nhóm: code `src/ha/`, thí nghiệm `experiments/ha/`, kết quả `experiments/outputs/ha/`
(bộ `data_2`) và `experiments/outputs/ha_clear/` (bộ `data_ha`). Thước đo dùng chung với bản của Đức:
**Acc@5** = tỉ lệ 44 điểm (2 biên × 22 hàng 215–320, ảnh 640×360) có sai số ngang ≤ 5 px.

## Tóm tắt kết quả cuối cùng (01/12/2026)

### Phương pháp (bản cuối)
| Bước | Baseline B (`src/ha/baseline.py`) | P (`src/ha/proposed.py`) |
|---|---|---|
| 1. Điểm vạch | ROI hàng 200–272 → top-hat trắng 1×21 ∧ màu sơn trắng/vàng → **tâm vạch** mỗi hàng (dùng chung, `common.py`) | như B |
| 2. Tìm cặp vạch | Hough trên điểm tâm vạch, mỗi bên chọn đường gần tâm ảnh nhất; nếu cặp Hough thiếu biên hoặc bề rộng làn vô lý thì thay bằng cặp RANSAC (dùng chung) | như B |
| 3. Gom điểm mỗi biên | — | **cửa sổ trượt** ±3 px trên mặt đường, bắt đầu từ đoạn có nhiều điểm nhất, trượt lên/xuống theo vạch cong |
| 4. Mô hình | đường thẳng x = m·y + q | **hyperbol Kluge** x = k/(y−h) + b(y−h) + c, độ cong k **chung hai biên**, khớp RANSAC, neo nhẹ độ dốc Hough |
| 5. Vùng nắp ca-pô (hàng > 270) | kéo dài đường thẳng | kéo dài mô hình + hiệu chỉnh α = 0.95 học trên DEV |

Mọi tham số khoá trên DEV (E2); EVAL chỉ dùng để báo cáo.

### Dữ liệu
| Bộ | Tiêu chí | DEV | EVAL (gần thẳng / cong nhẹ / cong rõ) |
|---|---|---|---|
| `data_2` (của Đức) | ≥ 22% điểm nhãn trùng vạch sơn nhìn thấy | 600 | 400 (134 / 133 / 133) |
| `data_ha` (vạch rõ) | ≥ 50% | 600 | 150 (50 / 50 / 50) |

Tầng chia theo **độ vồng nhãn** (độ lệch lớn nhất của nhãn so với dây cung): gần thẳng < 1.5 px, cong nhẹ 1.5–3.5,
cong rõ ≥ 3.5. Ảnh không đưa lên Git; tạo lại `data_ha` bằng
`python scripts/06_prepare_culane.py --output data_ha --min-paint 0.5 --oversample 15 --eval 150`.

### Benchmark EVAL (`experiments/outputs/ha/benchmark/`)
| Bộ | Phương pháp | Gần thẳng | Cong nhẹ | Cong rõ | **Tất cả** | Hàng nhìn thấy 215–270 | MAE@50 (px) |
|---|---|---|---|---|---|---|---|
| `data_ha` | Hà B (Hough) | 78.86 | 74.73 | 57.55 | 70.38 | 78.83 | 8.11 |
| `data_ha` | Hà B + hiệu chỉnh ca-pô | 78.23 | 76.86 | 59.50 | 71.53 | 78.83 | 7.95 |
| `data_ha` | **Hà P** | **80.55** | **78.64** | **61.05** | **73.41** | **80.42** | **7.86** |
| `data_ha` | Đức P | 58.50 | 65.64 | 52.82 | 58.98 | 70.58 | 13.33 |
| `data_2` | Hà B (Hough) | 62.92 | 63.59 | 44.74 | 57.10 | 65.44 | 13.88 |
| `data_2` | Hà B + hiệu chỉnh ca-pô | 62.53 | 65.45 | 46.02 | 58.01 | 65.44 | 13.73 |
| `data_2` | **Hà P** | **65.09** | **68.20** | **48.41** | **60.58** | **67.45** | **13.21** |
| `data_2` | Đức P | 51.87 | 57.02 | 39.87 | 49.59 | 58.93 | 17.83 |

Bảng đầy đủ (gồm Đức B0, B1, thời gian): `benchmark.md`. P chậm hơn B khoảng 6 lần (RANSAC + cửa sổ trượt); số ms/ảnh
dao động theo tải máy nên chỉ nên so tương đối.

### Biểu đồ đường: độ chính xác khi đường cong tăng (`benchmark_lines.png`)
Trục ngang: độ vồng nhãn (px), chia 5 khoảng như E4. Trục dọc: Acc@5 trên EVAL. Mỗi phương pháp một đường; hai đường
đậm là B (cam) và P (xanh lá) của Hà. Số ảnh mỗi khoảng ghi dưới trục ngang.

| Acc@5 (%) theo độ vồng (px) | 0–1.5 | 1.5–3.5 | 3.5–6 | 6–10 | ≥ 10 |
|---|---|---|---|---|---|
| `data_ha` số ảnh | 50 | 50 | 26 | 8 | 16 |
| `data_ha` Hà B / **Hà P** / Đức P | 78.9 / **80.5** / 58.5 | 74.7 / **78.6** / 65.6 | 61.7 / **63.7** / 54.6 | 58.2 / **60.2** / 61.1 | 50.4 / **57.1** / 45.7 |
| `data_2` số ảnh | 134 | 133 | 70 | 39 | 24 |
| `data_2` Hà B / **Hà P** / Đức P | 62.9 / **65.1** / 51.9 | 63.6 / **68.2** / 57.0 | 49.2 / **52.7** / 43.2 | 34.7 / **37.0** / 29.4 | 48.2 / **54.5** / 47.2 |

Cách đọc:
- Các đường nhìn chung đi xuống khi đường cong tăng: càng cong càng khó.
- **P nằm trên B ở mọi khoảng, trên cả hai bộ.** Khoảng cách rộng nhất ở nhóm cong nhất (≥ 10 px): +6.7 (`data_ha`),
  +6.3 (`data_2`), đúng chỗ đường thẳng của B không biểu diễn được đường cong.
- P cao hơn Đức P ở mọi khoảng, trừ khoảng 6–10 px của `data_ha` (60.2 so với 61.1, chỉ 8 ảnh).
- Đường **không giảm đều** (ví dụ ≥ 10 px cao hơn 6–10 px) vì hai khoảng cong nhất ít ảnh và đến từ ít clip (8–39 ảnh);
  độ khó riêng từng ảnh (vạch mờ, xe che) lấn át ảnh hưởng của độ cong. Phép đo sạch về độ bền là E4 bên dưới.

### Điểm gãy (E4, `e4/robustness.png`)
40 ảnh gần thẳng, uốn nhân tạo cả ảnh và nhãn với biên độ A px. Điểm gãy = A nhỏ nhất mà Acc@5 < 80% mức A = 0 của
chính phương pháp ở hai mức liên tiếp.

| % giữ lại so với A = 0 | A = 10 | 15 | 20 | 25 | 30 | 40 | 60 | Điểm gãy |
|---|---|---|---|---|---|---|---|---|
| `data_ha` B | 92.9 | 87.6 | 80.7 | 76.8 | 66.4 | 62.2 | 50.7 | 25 px |
| `data_ha` **P** | 95.5 | 93.3 | 91.8 | 83.2 | 71.4 | 68.7 | 56.6 | **30 px** |
| `data_2` B | 97.3 | 92.8 | 84.5 | 74.0 | 72.2 | 66.9 | 55.9 | 25 px |
| `data_2` **P** | 99.3 | 97.9 | 92.2 | 79.8 | 77.7 | 70.4 | 59.8 | 25 px |

Baseline gãy ở 25 px trên cả hai bộ. P giữ được nhiều hơn B ở mọi mức A ≥ 10. Điểm gãy của P muộn hơn một nấc trên
`data_ha` (30 px); trên `data_2` P ở 25 px giữ 79.8%, chỉ thiếu 0.2 điểm so với ngưỡng.

### Kết luận và giới hạn
- P chính xác hơn B ở mọi tầng và **giảm ít hơn khi đường cong tăng** (E4, biểu đồ đường).
- E3 (bỏ từng thành phần, `data_ha` / `data_2`): bỏ độ cong K −1.0 / −0.8 điểm (cong rõ −2.5 / −1.6); bỏ hiệu chỉnh
  ca-pô −1.0 / −1.1; bỏ cửa sổ trượt −1.6 / −1.4; chia sẻ K giữa hai biên ≈ 0.
- Lỗi lớn nhất còn lại (~17% điểm) là **chọn nhầm vạch** ở bước tìm vạch chung: B sai y hệt, mô hình hyperbol không
  sửa được. Phần lớn độ cong của nhãn nằm dưới nắp ca-pô, nơi không thấy vạch.
- Mức tăng của cửa sổ trượt trên DEV (+1.3) chỉ còn +0.1 / +0.5 trên EVAL.

### Hình kết quả
| Hình | Nội dung |
|---|---|
| `experiments/outputs/ha/benchmark/benchmark_lines.png` | biểu đồ đường Acc@5 theo độ cong, mọi phương pháp, hai bộ |
| `experiments/outputs/ha/benchmark/benchmark.png` | cột Acc@5 theo tầng |
| `experiments/outputs/ha*/e4/robustness.png` | đường % giữ lại theo biên độ uốn A (B vs P) |
| `experiments/outputs/ha*/e4/curvature_sweep.png`, `controlled_examples.png` | Acc@5 theo A; ảnh minh hoạ uốn nhân tạo |
| `experiments/outputs/ha*/e2/pipeline_stages.png`, `parameters.png` | ảnh trung gian từng bước; ảnh hưởng của tham số |
| `experiments/outputs/ha*/e3/ablation.png` | bỏ từng thành phần của P |
| `experiments/outputs/ha*/e1/tiers.png`, `failure_cases.png` | so sánh theo tầng; ca lỗi |
| `experiments/outputs/ha_clear/e1/random_eval_gallery.png` | 15 ảnh EVAL ngẫu nhiên: nhãn, B, P vẽ chồng |

### Chạy lại
```
# bộ data_ha (đổi data_ha → data_2 và ha_clear → ha cho bộ còn lại)
python experiments/ha/e2_parameters.py --manifest data_ha/manifest.csv --output-dir experiments/outputs/ha_clear/e2
python experiments/ha/e1_compare.py    --manifest data_ha/manifest.csv --output-dir experiments/outputs/ha_clear/e1 --params experiments/outputs/ha_clear/e2/selected_params.json
python experiments/ha/e3_ablation.py   --manifest data_ha/manifest.csv --output-dir experiments/outputs/ha_clear/e3 --params experiments/outputs/ha_clear/e2/selected_params.json
python experiments/ha/e4_breakpoint.py --manifest data_ha/manifest.csv --output-dir experiments/outputs/ha_clear/e4 --params experiments/outputs/ha_clear/e2/selected_params.json
python experiments/ha/benchmark.py     # cả hai bộ + biểu đồ đường
```

---

# Nhật ký thí nghiệm (theo thứ tự thời gian)
Các mục dưới ghi lại từng bước, gồm cả thử nghiệm không thành công. **Số liệu ở các mục đầu là của phiên bản cũ**;
số cuối cùng nằm ở phần tóm tắt phía trên.

## Bài toán, C và F
- **Đầu vào:** ảnh camera trước xe (640×360). **Đầu ra:** vị trí x của biên trái / phải làn đang đi tại 22 hàng.
- **Thách thức C:** độ cong của đường (độ vồng nhãn, 3 tầng: gần thẳng < 1.5 px, cong nhẹ 1.5–3.5, cong rõ ≥ 3.5).
- **Hạn chế F của baseline:** Hough chỉ biểu diễn được đường **thẳng** → trên đường cong, đường khớp theo đoạn
  gần lệch dần khỏi vạch ở đoạn xa.

## Phương pháp
Bước chung (`src/ha/common.py`): ROI hình thang hàng 200–272 (dưới là nắp ca-pô) → top-hat trắng 1×21
(vạch sáng hẹp hơn 21 px) ∧ màu sơn trắng/vàng → **tâm vạch** từng hàng (nhãn CULane nằm giữa vạch, nên dùng tâm
thay cho hai mép Canny).

**Baseline B** (`baseline.py`): Hough xác suất trên ảnh tâm vạch → mỗi bên chọn cụm đoạn gần tâm ảnh nhất ở đáy
ROI → khớp một đường thẳng x = m·y + q.

**P** (`proposed.py`): mô hình làn hyperbol (Kluge 1994). Camera cao H_c, chân trời hàng h, biên làn là cung
tròn bán kính R, lệch ngang d:
x = k/(y − h) + b·(y − h) + c, với k = f²H_c/(2R) **chung cho hai biên**, b = d/H_c riêng mỗi biên.
k = 0 cho lại đường thẳng → baseline là trường hợp riêng của P. Ba điều chỉnh để mô hình chạy được trên ảnh thật:
1. **Tham số hoá lại độ cong:** trong ROI hẹp, 1/(y−h), (y−h), 1 gần phụ thuộc tuyến tính → k khớp tự do ra ±10⁴.
   Tách phần của 1/(y−h) trực giao với {1, y−h}, chuẩn hoá → hệ số K = **độ vồng (px)**; chặn |K| ≤ 25, phạt λK².
2. **Neo độ dốc theo Hough:** x = L_Hough(y) + K·g(y) + δb·(y−h) + δc, phạt mạnh δb. Điểm vạch thường chỉ có ở đoạn
   xa; RANSAC tự do trên đoạn ngắn cho độ dốc sai và ngoại suy lệch xuống hàng 320.
3. **RANSAC** (200 lượt, 3 điểm mỗi biên, inlier ≤ 3 px) trên điểm tâm vạch trong dải quanh đường Hough, dải nới
   từ band_near (đáy ROI) tới band_far (đỉnh ROI); dò h quanh điểm tụ của hai đường Hough. Không đủ inlier → trả B.

## Kết quả (chạy 01/12/2026)

### E2 — khoá tham số trên DEV
Lưới 27 cấu hình: band_near ∈ {6, 8, 12}, band_far ∈ {15, 20, 30}, ridge_k ∈ {0.02, 0.2, 1}.
Luật (khoá trước): gần thẳng ≥ B − 1 điểm, rồi Acc@5 trung bình 3 tầng cao nhất.
**Khoá: band_near = 8, band_far = 15, ridge_k = 0.2.** DEV: B 56.33 / 47.81 / 43.25 → P 58.41 / 50.93 / 45.34
(gần thẳng / cong nhẹ / cong rõ). Cả 27 cấu hình đều đạt sàn gần thẳng; dải hẹp tốt hơn dải rộng
(dải rộng hút điểm nhiễu: vạch làn bên, mép xe).

### E1 — EVAL 400 ảnh
| Acc@5 (%) | Ảnh | B (Hough) | **P** | Đường thẳng khớp trên nhãn | Hyperbol khớp trên nhãn |
|---|---|---|---|---|---|
| Gần thẳng | 134 | 60.50 | **61.16** | 100.00 | 100.00 |
| Cong nhẹ | 133 | 59.95 | **62.66** | 99.64 | 99.83 |
| Cong rõ | 133 | 42.75 | **44.33** | 91.34 | 99.61 |
| Tất cả | 400 | 54.41 | **56.06** | 97.00 | 99.81 |

MAE@50: B 15.57 → P 15.08 px. P hơn B ở cả 3 tầng (+0.66 / +2.72 / +1.58 điểm).
- **F được chứng minh về hình học:** khi cho khớp thẳng trên chính điểm nhãn, đường thẳng tụt 100 → 91.3% ở tầng
  cong rõ, hyperbol giữ 99.6%. Giả định "biên thẳng" là nguyên nhân gãy, không phải nhiễu.
- **Nhưng lỗi chính vẫn là tìm vạch:** từ ảnh chỉ đạt ~55–60% ngay cả ở tầng gần thẳng (trên nhãn: 100%).
  Ba ảnh cong nhất (độ vồng 16–27 px, `failure_cases.png`) cả B lẫn P đều hỏng: vạch xa bị xe che hoặc vượt khỏi dải.

### E3 — bỏ từng thành phần (EVAL, chênh lệch so với P, điểm %)
| Biến thể | Gần thẳng | Cong nhẹ | Cong rõ | Tất cả |
|---|---|---|---|---|
| B (Hough) | −0.66 | −2.72 | −1.57 | −1.65 |
| P_noK — bỏ độ vồng K | +0.27 | +0.21 | −0.48 | 0.00 |
| P_sepK — K riêng mỗi biên | +0.98 | +0.68 | −0.44 | +0.41 |
| P_noanchor — bỏ neo Hough | −1.39 | −0.39 | −0.84 | −0.88 |
| P_fixedh — không dò h | +0.53 | +0.46 | −0.31 | +0.23 |

**Kết luận trung thực:** phần lợi của P so với B **chủ yếu không đến từ số hạng cong**. Bỏ K, tổng không đổi
(chỉ mất 0.48 điểm ở tầng cong rõ). Lợi ích đến từ việc khớp lại bằng RANSAC trong dải hẹp quanh Hough (loại điểm
nhiễu) và từ neo độ dốc (+0.88). Chia sẻ K giữa hai biên không giúp (K riêng còn hơn 0.41). Lý do khả dĩ: điểm vạch
chỉ có trên đoạn hàng 200–272, phần cong lộ rõ ở đoạn xa và đoạn ngoại suy, nơi đã thiếu điểm.

### E4 — điểm gãy
Đối chứng có kiểm soát: 40 ảnh gần thẳng (40 clip), uốn nhân tạo cả ảnh và nhãn Δ(y) = A·((320 − y)/120)².
Điểm gãy = A nhỏ nhất mà Acc@5 < 80% mức A = 0 của chính phương pháp, hai mức liên tiếp.

| A (px) | 0 | 10 | 15 | 20 | 25 | 30 | 40 | 60 |
|---|---|---|---|---|---|---|---|---|
| B | 55.9 | 53.9 | 52.3 | 46.0 | **42.6** | 39.6 | 34.9 | 29.1 |
| P | 56.3 | 56.5 | 54.4 | 48.6 | 45.8 | **41.3** | 36.4 | 31.0 |

**Baseline gãy ở A = 25 px, P ở 30 px**, và P cao hơn B ở mọi mức A ≥ 10. Dự đoán trước (B gãy ở 15–25 px,
P muộn hơn) **đúng**, nhưng P chỉ muộn hơn một nấc. Ảnh thật theo độ vồng: P ≥ B ở mọi khoảng; khoảng 6–10 px
có 20 clip, khoảng ≥ 10 px chỉ có 9 clip (ít, cần dè dặt).

## Thử thêm (01/12/2026) để tăng độ chính xác trên `data_2` — không thành công
Chẩn đoán trên DEV: 29% số biên bám nhầm vạch (đa số là vạch làn bên cạnh, lệch ra ngoài ~90–115 px), chiếm
28.9 / 49.5 điểm bị mất. Nhưng vạch đúng **chỉ có trong danh sách ứng viên Hough ở ~55–60% số biên**, nên lỗi nằm
ở khâu phát hiện, không phải khâu chọn. Trong các biên thiếu ứng viên đúng: 39% do vạch mờ (top-hat < 10),
34% có điểm nhưng Hough không ra đoạn (vạch đứt), 15% do lọc độ dốc.
- Chọn **cặp** biên theo tiền nghiệm bề rộng / tâm làn từ nhãn DEV (`HoughConfig.pair`): B 46.5 → 45.1, **kém hơn**.
- Nới ngưỡng phát hiện (top-hat 6, Hough threshold 8, max_gap 50, min_dxdy 0.1): tối đa +0.3 điểm — bắt thêm vạch
  mờ thì cũng bắt thêm nhiễu.
- **Mức trần do dữ liệu:** trung vị chỉ 50% điểm nhãn (hàng 215–270) có vạch nhìn thấy; 10/22 hàng chấm điểm nằm
  dưới nắp ca-pô.

## Bộ dữ liệu vạch rõ `data_ha` (đường thông thoáng)
Tải lại CULane bằng script của Đức với ngưỡng nhìn thấy chặt hơn: `--min-paint 0.5` (bản `data_2`: 0.22) —
mỗi biên ≥ 50% điểm nhãn trùng vạch sơn nhìn thấy, tiêu chí do script tính từ ảnh + nhãn, độc lập với B và P.
CULane test chỉ có 51 ảnh cong rõ qua ngưỡng này → EVAL giảm còn 150 ảnh (50/50/50; cong rõ từ 20 clip).
DEV 600 ảnh (150/200/250). Lệnh: `python scripts/06_prepare_culane.py --output data_ha --min-paint 0.5 --oversample 15 --eval 150`.
Kết quả: `experiments/outputs/ha_clear/`. **Không so trực tiếp được với số trên `data_2` hoặc của Đức.**

E2 trên DEV mới khoá band_near = 8, band_far = 20, ridge_k = 0.2.

| EVAL vạch rõ, Acc@5 (%) | Ảnh | B (Hough) | **P** | Thẳng khớp trên nhãn | Hyperbol khớp trên nhãn |
|---|---|---|---|---|---|
| Gần thẳng | 50 | 75.86 | 75.82 | 100.00 | 100.00 |
| Cong nhẹ | 50 | 71.36 | **73.82** | 99.82 | 100.00 |
| Cong rõ | 50 | 54.77 | 54.82 | 88.86 | 99.68 |
| Tất cả | 150 | 67.33 | **68.15** | 96.23 | 99.89 |

Đối chứng có kiểm soát (E4): **B gãy ở A = 20 px, P ở 30 px**; P ≥ B ở mọi mức A ≥ 5 (ví dụ A = 10: 68.7 → 72.9).
E3 giống bộ `data_2`: bỏ K không làm giảm (+0.15), K riêng mỗi biên tốt hơn K chung (+0.47), neo Hough có ích (−0.68 khi bỏ).
- Dữ liệu vạch rõ nâng cả hai phương pháp ~13 điểm (P 56.1 → 68.2); tầng gần thẳng / cong nhẹ đạt 74–76%.
- Tầng cong rõ vẫn ~55%: đường thẳng khớp trên nhãn còn 88.9% → giới hạn hình học thật, nhưng P không vượt được B
  ở tầng này vì thiếu điểm vạch ở đoạn xa, nơi độ cong lộ rõ.

## Xem hình dự đoán thật (01/12/2026) — độ cong nằm dưới nắp ca-pô
Xem 18 ảnh DEV ngẫu nhiên (6/tầng, seed 7) và 9 ảnh DEV cong nhất (độ vồng > 8 px, mỗi clip một ảnh):
- Ảnh gần thẳng / cong nhẹ: phần lớn đúng gần hoàn toàn.
- Lỗi thấy được: (1) bám vạch / mũi tên / mép xe phía TRONG làn; (2) biên gần thẳng đứng (xe đang chuyển làn) bị bộ
  lọc độ dốc loại, thuật toán bám sang vạch làn bên; (3) P gần như luôn thẳng.
- Thử luật chọn vạch khác trên DEV `data_ha` (P tổng): gần tâm nhất 63.9 (đang dùng) · dài nhất 28.1 · dài × vị trí
  điển hình 58.8 · nới lọc độ dốc 0.15: 63.1 → **giữ luật cũ**.

**Phát hiện:** trên nhãn DEV tầng cong rõ, trong vùng có thể thấy vạch (hàng 215–270) nhãn chỉ lệch khỏi đường
thẳng trung vị **1.0 px**; kéo đường thẳng đó xuống hàng 320 thì lệch **10.2 px** (83% biên > 5 px). Độ cong dùng để
chia tầng **nằm chủ yếu ở hàng 275–320, dưới nắp ca-pô**, nơi không có điểm vạch và nhãn là nét người gán vẽ nối dài.
Phần uốn đó không đoán được từ phần nhìn thấy: mô hình méo ống kính xuyên tâm hoặc độ dốc đường thẳng chỉ giải thích
R² ≈ 0.05. Ban đầu nghi méo ống kính vì vài ảnh có hai biên cong ra ngoài, nhưng chỉ 14–24% ảnh cong có hai biên cong
ngược hướng → bác bỏ. Đây là lý do số hạng cong của P (và của Đức) không phát huy trên ảnh thật.

Thước đo phụ đề xuất cho nhóm — **Acc@5 chỉ trên 12 hàng nhìn thấy (215–270)** (benchmark, EVAL):

| | `data_2` tổng / hàng nhìn thấy | `data_ha` tổng / hàng nhìn thấy |
|---|---|---|
| Hà P | 56.06 / **63.98** | 68.15 / **76.58** (80.0 / 83.4 / 66.3 theo tầng) |
| Hà B | 54.41 / 62.40 | 67.33 / 75.56 |
| Đức P | 49.59 / 58.93 | 58.98 / 70.58 |
| Đức B0 | 49.81 / 58.54 | 59.05 / 69.78 |

## Cải tiến: hiệu chỉnh ngoại suy vùng ca-pô (01/12/2026)
Kéo thẳng đường xuống hàng 320 làm hai biên xoè rộng hơn nhãn. P thêm bước (`calibrate_hood`, chỉ hàng > 270,
vùng nhìn thấy giữ nguyên): x'(y) = x(270) + α·(x(y) − x(270)) ∓ β·(y − 270)/50. (α, β) khoá ở bước 2 của E2 trên DEV:
`data_ha` α = 0.90, β = 3 (DEV 63.94 → 64.84); `data_2` α = 0.90, β = 2 (DEV 50.47 → 51.33).
Bước này dùng được cho mọi phương pháp → thêm đối chứng **B + cùng hiệu chỉnh** (`hough_with_hood`) để tách lợi ích.

| EVAL Acc@5 (%) | B | B + hiệu chỉnh | **P (mới)** | Gần thẳng / cong nhẹ / cong rõ của P |
|---|---|---|---|---|
| `data_ha` 150 ảnh | 67.33 | 69.08 | **70.47** | 75.50 / 77.32 / 58.59 |
| `data_2` 400 ảnh | 54.41 | 55.51 | **57.51** | 60.26 / 65.36 / 46.87 |

- Hiệu chỉnh đóng góp ~1.7 điểm cho B và 2.3 điểm cho P (E3 `P_nohood`: −2.32 trên `data_ha`, −1.44 trên `data_2`).
  Phần P hơn B không nhờ bước chung này vẫn còn: +1.4 (`data_ha`), +2.0 (`data_2`).
- E4 sau cải tiến: `data_ha` B gãy 20 px, P 30 px; `data_2` B 25 px, P 30 px.
- **Kiểm tra bằng hình** (`experiments/outputs/ha_clear/e2/hood_before_after.png`, 12 ảnh DEV cong ngẫu nhiên): 8 tốt hơn,
  2 kém hơn, 2 như nhau. Mỗi ảnh chỉ dịch 1–2 px; lợi ích đến từ việc kéo các điểm lệch 5–7 px về dưới ngưỡng, không phải
  sửa lỗi lớn. Ảnh sai nặng (50–125 px) là bám nhầm vạch, hiệu chỉnh không giúp.

## Kiểm tra bằng mắt trên EVAL (`experiments/outputs/ha_clear/e1/random_eval_gallery.png`)
15 ảnh EVAL `data_ha` ngẫu nhiên (5/tầng, seed 2026), P cuối cùng: **10 ảnh đúng tốt (77–100%)**, kể cả đường cong rõ;
5 ảnh sai: 1 bám mép lề ngoài, 1 bám vạch hơi lệch vào trong, **3 ảnh có biên thật là vạch đứt gần thẳng đứng giữa ảnh**
(xe đè vạch / chuyển làn) → thuật toán bỏ qua và lệch sang làn bên.
- Thử thêm bước xử lý vạch đứng (`HoughConfig.vertical`: tìm vạch |dx/dy| < 0.3 gần tâm ảnh, ghép làm biên trái hoặc phải
  theo bề rộng làn điển hình): DEV `data_ha` 64.84 → 65.12, `data_2` 51.33 → 51.14 → **không giữ** (tắt mặc định).
- Lý do (xem 3 ảnh lỗi): dọc vạch thật có 24–50 điểm tâm vạch, nhưng vạch đứt quá thưa nên Hough không tạo được đoạn
  thẳng nào → bước sau không có ứng viên để chọn. Muốn sửa phải tìm vạch trực tiếp trên điểm (không qua Hough).

## Cải tiến: tìm vạch kết hợp Hough + RANSAC (`HoughConfig.detector = "hybrid"`, mặc định từ 01/12/2026)
- **Bỏ hẳn Hough**, RANSAC tuần tự trực tiếp trên điểm tâm vạch (không lọc dấu độ dốc, chia trái/phải theo vị trí so
  với tâm làn điển hình x = 333 ở hàng 270): DEV `data_ha` P 64.8 → 57.0, **kém hơn**. Xem hình: RANSAC tìm được vạch đứt
  thẳng đứng mà Hough bỏ sót (+89 điểm ở có ảnh) nhưng cũng tạo đường giả thẳng đứng từ hàng rào / mép xe / vệt chói;
  200 ảnh DEV: thắng 36, thua 69.
- **Kết hợp:** dùng Hough; chỉ khi cặp Hough thiếu biên hoặc bề rộng làn ở hàng 270 ngoài [146, 274] px (5–95% nhãn DEV)
  mới thay bằng cặp RANSAC (≥ 20 điểm ủng hộ, trải ≥ 20 hàng) nếu cặp đó có bề rộng hợp lý.
  DEV: `data_ha` B 61.9 → 63.4, P 64.8 → 66.2; `data_2` B 48.0 → 49.3, P 51.3 → 52.0 (tăng ở cả 3 tầng).
- Thử thêm điều kiện tâm làn hợp lý cho cặp Hough: ±0.1 điểm → **không giữ** (`center_ok` tắt mặc định).

Chạy lại E2 → E4 + benchmark (tham số P và hiệu chỉnh ca-pô khoá lại trên DEV):

| EVAL Acc@5 (%) | B | B + hiệu chỉnh | **P** | P theo tầng (gần thẳng / cong nhẹ / cong rõ) | Hàng nhìn thấy (P) |
|---|---|---|---|---|---|
| `data_ha` 150 ảnh | 70.38 | 71.86 | **73.27** | 77.86 / 81.05 / 60.91 | 79.58 |
| `data_2` 400 ảnh | 57.10 | 58.28 | **60.05** | 62.74 / 68.88 / 48.51 | 66.77 |

Đối chứng có kiểm soát (E4), % giữ lại so với A = 0:

| A (px) | 10 | 15 | 20 | 25 | 30 | 40 | 60 |
|---|---|---|---|---|---|---|---|
| `data_ha` B / P | 92.9 / **96.9** | 87.6 / **92.3** | 80.7 / **83.8** | 76.8 / **82.8** | 66.4 / **71.3** | 62.2 / **67.5** | 50.7 / **54.1** |
| `data_2` B / P | 97.3 / **98.7** | 92.8 / **97.1** | 84.5 / **89.5** | 74.0 / **79.9** | 72.2 / **77.7** | 66.9 / **71.1** | 55.9 / **59.4** |

Điểm gãy (< 80%, hai mức liên tiếp): `data_ha` B 25 px, P 30 px; `data_2` B 25 px, P 25 px — P ở 25 px giữ 79.9%,
sát ngưỡng. P giảm ít hơn B ở mọi mức A ≥ 10 trên cả hai bộ.

Kiểm tra bằng mắt cùng 15 ảnh EVAL (`random_eval_gallery.png`, bản cũ: `random_eval_gallery_hough.png`): 10 → **11 ảnh
đúng tốt**; cong rõ #2 14% → 64% (giờ bám đúng vạch đứt dọc giữa ảnh). Vẫn sai: gần thẳng #5 (chọn nhầm cả làn bên
trái — cặp sai có bề rộng hợp lý nên không kích hoạt RANSAC), cong rõ #3 (bám mép đường ngoài).

## Thử tối ưu riêng cho P (01/12/2026) — 7 hướng không thành công

Mọi thử nghiệm làm trên DEV (600 ảnh mỗi bộ), so với P hiện tại (`data_ha` 66.20, `data_2` 52.18).

**Chẩn đoán P đang mất điểm ở đâu** (`data_ha` DEV, 1200 biên):

| Nhóm | Số biên | Mất (≈ % tổng điểm) | Nguyên nhân |
|---|---|---|---|
| Chọn nhầm vạch (lệch trung vị > 15 px) | 209 | ~17% | bước tìm vạch **dùng chung với B** (191 biên B cũng sai y hệt) |
| Lệch 4–15 px ở vùng thấy vạch | 114 | ~7% | vạch chỉ thấy một đoạn ngắn ở xa → độ dốc Hough sai, P giữ độ dốc đó |
| Đúng vùng thấy vạch, sai dưới ca-pô | 213 | ~7% | độ cong ngoại suy quá nhỏ |

Phát hiện: nếu khớp hyperbol lên **nhãn** ở vùng thấy vạch (215–270) rồi ngoại suy, vùng ca-pô ở ảnh cong rõ đúng 82%
(đường thẳng chỉ 55%). Vậy độ cong dưới ca-pô *có* suy ra được từ độ cong nhìn thấy, nhưng độ cong P ước lượng từ điểm
vạch chỉ lệch ~1 px ở hàng 320 so với ~8.6 px của nhãn (tương quan 0.41). Ridge co K về 0, và vùng 200–272 gần như thẳng.

| Thử | `data_ha` | `data_2` | Kết luận |
|---|---|---|---|
| Chỉnh ridge_slope (0–1000), inlier_px (2/4), iterations 500, 5 mức h, k_max 40, min_points 6/25 | −0.95…0.00 | −0.93…+0.28 | đã gần tối ưu |
| Khuếch đại phần cong khi ngoại suy xuống ca-pô (gain 1.5–5, chỉnh lại α/β) | +0.22 (cong rõ +0.7, gần thẳng −0.5) | +0.01 | quá nhỏ, không giữ |
| Lấy thêm điểm vạch ở hàng 185–200 (đoạn xa, độ cong rõ hơn) cho P | −0.01…−3.3 | −0.4…−2.5 | điểm xa nhiễu (vạch nhỏ, vật lạ), không giữ |
| Ràng buộc điểm tụ chung của Kluge (hai biên gặp nhau tại hàng h) | −0.8…−5.3 | −0.7…−4.4 | làm hỏng độ lệch riêng mỗi biên, không giữ |
| Nới neo độ dốc cho biên ít điểm | +0.03 | +0.04 | không đáng kể |
| Bề rộng làn chuẩn cho biên yếu | — | — | bề rộng thật ở hàng 270 dao động ±41 px, không dùng được làm ràng buộc |
| P làm bộ kiểm chứng: khớp cả cặp Hough lẫn cặp RANSAC, giữ cặp nhiều inlier hơn | +0.17 | +0.16 | trần lý thuyết (chọn đúng mọi lần) chỉ +1.1; không giữ |

Kết luận: với một ảnh đơn và bước tìm vạch hiện tại, P đã ở mức trần (mọi thay đổi ≤ ±0.3 điểm, trong mức nhiễu).
Phần còn lại chủ yếu nằm ở bước tìm vạch chung (chọn nhầm vạch ~17%), không thuộc mô hình hyperbol. Muốn tăng tiếp
cần thông tin mà một ảnh đơn không có, ví dụ theo dõi vạch qua nhiều khung hình liên tiếp của clip CULane.

## Cải tiến: gom điểm bằng cửa sổ trượt trên mặt đường (`HyperbolaConfig.collect = "window"`, mặc định từ 01/12/2026)

**Vấn đề (xem hình các ca lệch 4–15 px):** P chỉ lấy điểm trong một dải cố định ±8–20 px quanh đường Hough thẳng. Khi
vạch cong hoặc chỉ thấy một đoạn ngắn ở xa, dải lệch khỏi vạch thật và P bị neo vào độ dốc sai.

**Cách làm (`window_points` trong `src/ha/proposed.py`):** chiếu điểm vạch lên mặt đường bằng IPM giải tích
(mặt đường phẳng, chân trời h): độ lệch ngang d = (x − L(y))/(y − h), độ sâu z = 1/(y − h). Đường thẳng qua điểm tụ
có d hằng, biên cong đổi d dần theo z. Cửa sổ ±`win_px` px bắt đầu ở dải hàng có nhiều điểm sát Hough nhất, trượt lên
và xuống, mỗi bước dự đoán tâm từ xu hướng 3 tâm trước nên đi theo vạch cong. Vì điểm giờ bám đúng vạch hơn, neo độ
dốc được nới (ridge_slope 200 → 20).

**Khoá trên DEV:** E2 đổi lưới thành win_px {3, 4, 6} × win_rows {6, 8, 10} × ridge_k {0.05, 0.1, 0.2}; cả hai bộ chọn
`wp3_wr6_rk0.05`, hood α = 0.95, β = 0. DEV (sau hiệu chỉnh ca-pô): `data_ha` 66.20 → **67.60**, `data_2` 52.18 → **53.39**.

**EVAL (Acc@5 %):**

| Bộ | B | P trước (dải) | **P cửa sổ** | P theo tầng (gần thẳng / cong nhẹ / cong rõ) | P hàng nhìn thấy |
|---|---|---|---|---|---|
| `data_ha` 150 ảnh | 70.38 | 73.27 | **73.41** | 80.55 / 78.64 / 61.05 | 80.42 (trước 79.58) |
| `data_2` 400 ảnh | 57.10 | 60.05 | **60.58** | 65.09 / 68.20 / 48.41 | 67.45 (trước 66.77) |

Trung thực: mức tăng trên DEV (+1.2–1.4) chỉ còn +0.1 / +0.5 trên EVAL, và tầng cong rõ trên EVAL gần như không đổi
(61.05 so với 60.91; 48.41 so với 48.51). EVAL `data_ha` chỉ có 50 ảnh mỗi tầng nên dao động lớn. Giữ cải tiến vì nó
không làm giảm ở bộ nào và tăng ở vùng nhìn thấy vạch.

E3 mới có thêm `P_band` (cùng tham số nhưng gom bằng dải cố định, ridge_slope 200): −1.6 (`data_ha`) / −1.4 (`data_2`)
so với P. Thành phần này có ích khi đi cùng ridge_k nhỏ đã khoá.

E4 (% giữ lại so với A = 0): `data_ha` P ở A = 20 giữ 91.8% (trước 83.8%), điểm gãy B 25 px / P 30 px như cũ.
`data_2` P ở A = 20 giữ 92.2% (trước 89.5%), ở A = 25 giữ 79.8%, nên điểm gãy vẫn 25 px, sát ngưỡng như trước.

Xem bằng mắt 15 ảnh EVAL ngẫu nhiên: vẫn 11/15 tốt. Trên các ca lỗi DEV, cửa sổ sửa được ca bám sai độ dốc (cong nhẹ
57% → 89%), nhưng có ca bị cửa sổ kéo theo vật lạ cạnh vạch (cong rõ 45% → 16%).

## Việc tiếp theo
- Lỗi lớn nhất là bước tìm vạch, không phải mô hình. Nới ROI lên trên hàng 200 đã thử và không giúp (xem trên);
  hướng còn lại: học bộ phân loại điểm vạch từ nhãn DEV, hoặc theo dõi vạch giữa các khung hình.
- Với bản cuối, E3 cho thấy độ cong K có ích (bỏ K: −1.0 / −0.8 điểm, cong rõ −2.5 / −1.6), khác với bản đầu
  (bỏ K không đổi). Vẫn nên nêu: hyperbol khớp trên nhãn đạt 99.6% ở tầng cong rõ, còn từ ảnh chỉ ~61%, vì phần lớn
  độ cong nằm dưới nắp ca-pô.
