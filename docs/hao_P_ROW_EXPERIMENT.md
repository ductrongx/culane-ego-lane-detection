# Tài liệu Thí nghiệm E1 cho P_row — Phương pháp đề xuất so với Baseline chính

Tài liệu này mô tả cách chạy, đầu vào, luồng xử lý, đầu ra và kết quả của **E1 cho phương pháp đề xuất P_row**, cài đặt tại [`experiments/hao_e1_p_row.py`](../experiments/hao_e1_p_row.py). Thí nghiệm dùng **cùng khuôn** với E1 của baseline ([`docs/E1_EXPERIMENT.md`](./E1_EXPERIMENT.md), [`experiments/e1_diagnostic.py`](../experiments/e1_diagnostic.py)): cùng tập EVAL, cùng phân tầng bóng, cùng metric, cùng ca thất bại, cùng bóng nhân tạo và seed. Vì vậy số liệu của hai tài liệu so sánh được trực tiếp.

Lý thuyết của P_row: [`docs/proposed_method_theory.md`](./proposed_method_theory.md) (mục "P_row — toàn bộ pipeline").

---

## 1. Mục tiêu

E1 của baseline đã chứng minh **thách thức bóng đổ `C` có thật**: khi bóng tăng từ `Tier 1 → Tier 3`, B2 tụt precision và sai số `% hư hỏng` tăng gần 8 lần. Thí nghiệm này trả lời câu hỏi tiếp theo:

1. **P_row có bền với bóng hơn B2 không?** So sánh chỉ số theo 3 tầng bóng thật trên cùng 171 ảnh EVAL.
2. **Trên chính các ca B2 hỏng, P_row xử lý ra sao?** Dùng lại đúng 4 ca thất bại E1 chọn theo lỗi của B2. P_row không được chọn ca có lợi cho mình.
3. **Cô lập nguyên nhân:** khi chỉ đổi độ đậm bóng nhân tạo (k = 1.0 → 0.4) trên cùng ảnh, P_row có giữ nguyên chỉ số không?

---

## 2. Cách chạy

```bash
# Đầy đủ (gồm đối chứng bóng nhân tạo)
python experiments/hao_e1_p_row.py

# Nhanh, chỉ bóng thật
python experiments/hao_e1_p_row.py --no-synthetic
```

| Tham số | Mặc định | Ý nghĩa |
|---|---|---|
| `--output-dir` | `experiments/outputs/hao_e1_p_row` | Thư mục lưu CSV, Markdown, PNG. |
| `--dark-thr` | `0.9` | Ngưỡng `darkness` lọc tập con ổ gà tối rõ (giống E1). |
| `--no-synthetic` | `False` | Bỏ phần bóng nhân tạo. |

Thời gian chạy đầy đủ: khoảng vài phút (P_row mất ~75 ms/ảnh, B2 mất ~18 ms/ảnh).

---

## 3. Đầu vào

### 3.1. Tập dữ liệu
Giống hệt E1: `RoadDataset(split="eval", only_potholes=True)`, **171 ảnh**, phân tầng bằng mặt nạ bóng vẽ tay. Script có `assert` chỉ chạy trên `eval`.

| Tầng | Số ảnh | Trong đó ổ gà tối rõ |
|---|---|---|
| `tier_1` (không/ít bóng) | 157 | 59 |
| `tier_2` (bóng 5–30%, không đè ổ gà) | 10 | 4 |
| `tier_3` (bóng > 30% hoặc đè ổ gà) | 4 | 4 |

### 3.2. Phương pháp (tham số chốt trên DEV, không chỉnh trên EVAL)

| Mã | Hàm | Tham số | Vai trò |
|---|---|---|---|
| **P_row** | `pothole_shadow.proposed.p_row` | `median_k=15, win=31, rel_thr=2.0, fixed_thr=0.05` | Phương pháp đề xuất (độ nhám, không dựa vào độ tối) |
| **B2** | `pothole_shadow.baselines.adaptive_local` | `block_size=75, offset=5` | Baseline chính để đối chiếu |

Cả hai dùng chung hậu xử lý (`core/postprocess.py`): mở elip 7×7, đóng elip 7×7, cắt theo làn, bỏ vùng < 300 px.

---

## 4. Quy trình trong `hao_e1_p_row.py`

Script **import lại** các hàm của `e1_diagnostic.py` mà không sửa file đó: `_order_tiers`, `compute_confounder_stats`, `select_failure_cases`, `make_diagnostic_overlay`, `TIER_ORDER`, `REPORT_COLS`.

1. **Đánh giá hàng loạt** (`evaluate_methods`): B2 và P_row trên 171 ảnh, tổng cộng 342 lượt dự đoán.
2. **Tổng hợp theo tầng** (`summarize_by_group`): trên toàn EVAL và trên tập con ổ gà tối rõ.
3. **Yếu tố ngoài bóng** (`E1.compute_confounder_stats`): giống E1.
4. **4 ca thất bại** (`E1.select_failure_cases`): chọn theo lỗi của **B2**, gồm 2 ca `tier_2` có tỉ lệ báo nhầm trong bóng cao nhất và 2 ca `tier_3` có bóng đè ổ gà. Hình có 4 cột: `Ảnh gốc + GT | Nhãn bóng | B2 | P_row`.
5. **Bóng nhân tạo**: cùng 59 ảnh `tier_1` ổ gà tối, mảng bóng 30% mặt đường, $I' = I \cdot L$ với $k \in \{1.0, 0.8, 0.6, 0.4\}$, **cùng seed với E1** (`1000 + i`).

---

## 5. Metric
Giống E1, xem [`docs/E1_EXPERIMENT.md`](./E1_EXPERIMENT.md) §5 và [`docs/METRICS.md`](./METRICS.md).

---

## 6. Tệp xuất ra (`experiments/outputs/hao_e1_p_row/`)

| Tệp | Nội dung |
|---|---|
| `hao_e1p_per_image.csv` | 342 dòng (171 ảnh × 2 phương pháp), mọi metric |
| `hao_e1p_summary_all_eval.csv` | Chỉ số theo tầng, toàn EVAL |
| `hao_e1p_summary_dark_potholes.csv` | Chỉ số theo tầng, ổ gà tối rõ |
| `hao_e1p_confounder_stats.csv` | Yếu tố ngoài bóng giữa 3 tầng |
| `hao_e1p_controlled_shadow.csv` | Bóng nhân tạo k = 1.0 → 0.4 |
| `hao_e1p_summary.md` | Gom các bảng trên ở dạng Markdown để chép vào báo cáo |
| `fig1_hao_e1p_tier_trends.png` | 2×2: Precision, IoU, sai số % hư hỏng, % đường báo nhầm trong bóng theo tầng |
| `fig2_hao_e1p_failure_cases.png` | 4 ca thất bại của B2: B2 cạnh P_row |
| `fig3_hao_e1p_controlled_shadow.png` | Đường cong theo k |

---

## 7. Kết quả chính (chạy 2026-11-30)

### 7.1. Bóng thật — toàn bộ 171 ảnh EVAL

| | Tầng | Precision | Recall | F1 | IoU | Sai số % hư hỏng | % đường báo nhầm trong bóng |
|---|---|---|---|---|---|---|---|
| B2 | tier_1 | .083 | .151 | .107 | .057 | **2.54** | .07 |
| B2 | tier_2 | .043 | .369 | .078 | .040 | 9.40 | 8.05 |
| B2 | tier_3 | .042 | .223 | .071 | .037 | 19.88 | 14.76 |
| **P_row** | tier_1 | **.139** | **.490** | **.216** | **.121** | 4.68 | **.02** |
| **P_row** | tier_2 | **.096** | **.436** | **.157** | **.085** | **4.45** | **1.83** |
| **P_row** | tier_3 | **.089** | **.325** | **.139** | **.075** | **10.12** | **5.59** |

- **P_row tốt hơn B2 ở mọi tầng** về precision, recall, F1, IoU. F1 cao gấp khoảng 2 lần.
- **Dưới bóng, P_row báo nhầm ít hơn nhiều:** % đường trong bóng bị báo nhầm là 1.83% so với 8.05% ở `tier_2` (giảm 4.4 lần), và 5.59% so với 14.76% ở `tier_3` (giảm 2.6 lần).
- **Sai số % hư hỏng khi có bóng giảm khoảng một nửa:** 4.45 so với 9.40 ở `tier_2`, 10.12 so với 19.88 ở `tier_3`.
- **P_row vẫn chưa miễn nhiễm với bóng:** precision vẫn tụt từ .139 xuống .089 khi đi từ `tier_1` sang `tier_3`.
- **Điểm yếu:** ở `tier_1` (không bóng), sai số % hư hỏng của P_row (4.68) **cao hơn** B2 (2.54). Lý do là recall cao hơn nhiều nên vùng tô ra rộng hơn, và precision mới đạt .139 nên phần tô thừa vẫn lớn.
- Mức đối tượng (`obj_recall`) ở `tier_2`/`tier_3` của P_row là 0. Lưu ý mỗi tầng này chỉ có 10 và 4 ảnh.

### 7.2. Bóng nhân tạo — 59 ảnh EVAL tier_1, ổ gà tối

| k | B2 Precision | B2 sai số % hư hỏng | B2 tỉ lệ báo nhầm trong bóng | P_row Precision | P_row sai số % hư hỏng | P_row tỉ lệ báo nhầm trong bóng |
|---|---|---|---|---|---|---|
| 1.0 | .125 | 2.21 | .026 | .129 | 6.18 | .063 |
| 0.8 | .031 | 10.42 | .338 | .130 | 6.15 | .063 |
| 0.6 | .023 | 17.72 | .581 | .131 | 6.09 | .062 |
| 0.4 | .021 | 20.24 | .665 | .128 | 6.21 | .066 |

- **P_row gần như không đổi theo k:** precision giữ quanh .13, tỉ lệ báo nhầm trong bóng giữ quanh .06. Bóng nhân tạo (đổi chiếu sáng thuần, mép mềm) bị bước ② "ln − median" khử gần như hoàn toàn.
- **B2 sụp ngay khi k = 0.8:** precision giảm từ .125 xuống .031, và 34% vùng bóng bị báo nhầm.
- Khi **không có bóng** (k = 1.0), sai số % hư hỏng của P_row (6.18) vẫn cao hơn B2 (2.21), khớp với điểm yếu ở §7.1.

### 7.3. Đọc hình 4 ca thất bại (`fig2_hao_e1p_failure_cases.png`)
- **Ca 1, 2 (`tier_2`):** B2 tô kín các mảng bóng (đỏ = FP trong bóng). P_row gần như không tô trong mảng bóng, chỉ còn vệt ở **mép bóng** và vài vết nứt, vạch sơn (vàng = FP ngoài bóng). Sai số % hư hỏng giảm từ 11.5 xuống 0.8 (ca 1) và từ 17.0 xuống 8.8 (ca 2).
- **Ca 3, 4 (`tier_3`, bóng đè ổ gà):** B2 bỏ sót phần lớn ổ gà (R = .15 và .46). P_row bắt được toàn bộ (R = 1.00) nhưng tô thừa vùng mặt đường lởm chởm xung quanh, nên precision vẫn thấp (.016, .026).
- Điểm gãy còn lại khớp với lý thuyết: **mép bóng sắc** và **bóng lá lốm đốm** (ca 3) vẫn sinh FP.

### 7.4. Giới hạn
- `tier_2` và `tier_3` chỉ có 10 và 4 ảnh, nên chênh lệch ở hai tầng này cần đọc thận trọng.
- P_row chậm hơn B2 khoảng 4 lần (khoảng 75 ms so với 18 ms mỗi ảnh), chủ yếu do bước median và vòng lặp trung vị theo hàng.
- Tham số chốt trên DEV và **không chỉnh lại** sau khi xem kết quả EVAL này.
