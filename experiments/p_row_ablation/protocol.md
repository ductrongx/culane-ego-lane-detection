# A-1 — Ablation P_row (E3): mỗi bước có "chịu lực" không?

**Khoá:** 2026-11-29, trước khi chạy.

## Pipeline đầy đủ
ln I − median₁₅(ln I) → σ_W (31×31) → [σ_W / m(y) > 2 VÀ σ_W > 0.05] → mở 7, đóng 7, bỏ vùng < 300 px.

## Biến thể (bỏ đúng một bước, giữ nguyên phần còn lại)
| Tên | Bỏ bước | Bước đó nhằm xử lý |
|---|---|---|
| P_row | (đầy đủ) | |
| −median | trừ median₁₅ (σ_W tính thẳng trên ln I) | mép bóng (σ_W vọt ở bậc thang chiếu sáng) |
| −abs | vế σ_W > 0.05 | ảnh không ổ gà (ngưỡng tương đối luôn tìm thấy gì đó) |
| −row | vế σ_W / m(y) > 2 | phối cảnh (đường gần nhám hơn đường xa) |
| −post | mở/đóng/bỏ vùng nhỏ | đốm nhiễu lẻ tẻ |

Không ablate bước ln: bỏ ln thì σ_W đổi thang đo (mức xám thay vì log) nên ngưỡng 0.05 mất nghĩa; vai trò của ln đã
được chứng minh lý thuyết (σ(kI) = kσ(I), σ(ln kI) = σ(ln I)) và đo ở H-O1/H-M1 trên nhánh research.

## Dữ liệu (DEV, không chạm EVAL)
- A: 393 ảnh có ổ gà + 200 ảnh không ổ gà, không bóng (cùng tập B2-T, P-N).
- B: 99 ảnh có ổ gà (như S-1) ở 3 điều kiện: không bóng, bóng soft k = 0.4, bóng sharp k = 0.4.

## Metric
A: micro P/R/F1, sai số % hư hỏng, % ảnh không ổ gà để trống. B: micro F1, độ giữ F1 = F1(bóng)/F1(không bóng),
% mặt đường tô nhầm trong bóng.

## Dự đoán (bước "chịu lực" khi bỏ nó làm hỏng đúng chỗ nó nhằm xử lý)
1. −median: trên A, F1 chênh P_row ≤ 0.03; dưới bóng sharp, tô nhầm trong bóng ≥ 2 lần P_row và độ giữ F1 thấp hơn rõ.
2. −abs: % ảnh không ổ gà để trống < 2%; precision trên A thấp hơn P_row.
3. −row: F1 trên A thấp hơn P_row ≥ 0.03.
4. −post: precision trên A thấp hơn P_row; F1 thấp hơn.

## Bổ sung (2026-11-29, trước khi chạy) — bỏ hẳn mô hình I = R·L, thêm bóng lá
Người dùng muốn xem P cải tiến gì so với B2 khi **không** dựa vào I = R·L (bỏ cả ln lẫn trừ median).
| Tên | Bỏ bước | Ghi chú |
|---|---|---|
| −ln−median | ln và trừ median₁₅: σ_W tính thẳng trên độ sáng I (đã làm mờ 3×3) | ngưỡng tuyệt đối quy đổi: σ_W(I) > 0.05 × trung vị I mặt đường của ảnh (vì σ(ln I) ≈ σ(I)/I); vế theo hàng (> 2) là tỉ số nên giữ nguyên |
Tập B thêm điều kiện **dapple** (bóng lá, k = 0.4, cùng seed S-1). Đồng hình (P_goc) không nằm trong so sánh.

Dự đoán:
5. Không bóng (A): F1 −ln−median chênh P_row ≤ 0.03 (không có bóng thì I = R·L không có việc gì để làm).
6. Bóng soft/sharp: −ln−median tô nhầm trong bóng ≥ 2 lần P_row và độ giữ F1 thấp hơn P_row
   (mép bóng thành "nhám"; trong bóng kết cấu bị nhân k nên sót ổ gà).
7. P_row có độ giữ F1 cao hơn B2 ở soft và sharp; ở dapple cả P_row lẫn B2 đều gãy (độ giữ < 0.5).

## Trạng thái: ĐÃ CHẠY 2026-11-29 (kết quả: analysis.md)

Cách chạy (từ thư mục gốc repo, đã cài `.venv`):
```
.venv/bin/python experiments/p_row_ablation/code/run_ablation.py
```
- Ước tính vài phút (chưa đo). Kết quả ghi vào `experiments/p_row_ablation/results/`:
  `dev_mixed_summary.csv` (tập A), `synthetic_summary.csv` (tập B), kèm bảng từng ảnh.
- Script **chưa được chạy thử lần nào**: nếu lỗi, chỗ dễ sai nhất là tên cột `pothole_area` / `damage_pred`
  trả về từ `evaluate_methods`, và ảnh DEV không có `shadow_mask` (None).
- Không chỉnh tham số dựa trên kết quả này; chỉ đối chiếu với 4 dự đoán ở trên.

Sau khi chạy, tạo `analysis.md` theo mẫu các thí nghiệm khác:
| | P | R | F1 | Sai số % hư hỏng | % ảnh sạch | F1 soft / sharp | Độ giữ soft / sharp | Tô nhầm trong bóng soft / sharp |
|---|---|---|---|---|---|---|---|---|
| P_row | | | | | | | | |
| −median | | | | | | | | |
| −abs | | | | | | | | |
| −row | | | | | | | | |
| −post | | | | | | | | |
| B2 / empty | | | | | | | | |

rồi ghi ĐÚNG/SAI cho từng dự đoán 1–4 và giải thích bước nào "chịu lực" cho thách thức nào.

---

# A-3 — Median thắng đồng hình vì MEDIAN, hay vì γ_L = 0.5 / thang σ?

**Khoá:** 2026-11-30, trước khi chạy. Cùng DEV (A) và bóng nhân tạo (B) như A-1, A-2. Không chạm EVAL.

Đồng hình (A-2) khác P_row ở 3 chỗ cùng lúc: bộ lọc (Gauss vs median), γ (giữ 0.5 chiếu sáng, khuếch 1.5 chi tiết),
thang (σ = 30 vs k = 15). Tách từng yếu tố, mỗi bước đổi đúng một thứ:

| Tên | Bước ② | Đổi so với hàng trên |
|---|---|---|
| homo (A-2) | 1.5·ln I − 1.0·G₃₀*(ln I) | |
| G-30 | ln I − G₃₀*(ln I)  (γ_L = 0, γ_H = 1 = SSR thuần, log trước) | γ |
| G-4 | ln I − G₄.₃*(ln I) | thang: σ = 15/√12 ≈ 4.3 (độ lệch chuẩn cửa sổ 15 px) |
| P_row | ln I − median₁₅(ln I) | Gauss → median |

Các bước còn lại giữ nguyên P_row (σ_W 31, theo hàng > 2, σ_W > 0.05, hậu xử lý). Không dò σ.

## Dự đoán
8. G-30 tốt hơn homo dưới bóng sharp (độ giữ F1 > .16; tô nhầm trong bóng < 12.7%): bỏ γ_L = 0.5 là bỏ nửa bậc thang
   chiếu sáng còn sót trong g.
9. G-30 có precision trên A cao hơn homo (> .242): γ_H = 1 thôi khuếch σ_W lên 1.5 lần nên ngưỡng 0.05 bớt lỏng.
10. G-4 vẫn thua P_row dưới bóng sharp (độ giữ < .53; tô nhầm > 3.0%): Gauss luôn làm nhoè bậc thang ở mép bóng
    thành dải dư ~σ px, median giữ bậc thang → phần thua còn lại là do Gauss vs median.
11. G-4 tốt hơn G-30 dưới bóng sharp (dải nhoè hẹp hơn).

## Trạng thái: chạy bằng `code/run_ssr_gauss.py`, kết quả `results/ssr_gauss_*`.

---

# A-4 — Ước lượng m(y): nội suy hàng thiếu và làm trơn có "chịu lực" không?

**Khoá:** 2026-11-30, trước khi chạy. Cùng DEV (A) và bóng nhân tạo (B) như A-1. Không chạm EVAL.

Trong cài đặt, m(y) không chỉ là trung vị hàng mà qua 3 bước (`proposed/baseline.py::row_relative`):
(a) hàng có < 20 pixel đường → NaN; (b) **nội suy tuyến tính** NaN từ hàng tốt gần nhất (hai đầu: chép hàng tốt gần nhất);
(c) **làm trơn Gauss σ = 10 hàng**. Hai bước (b), (c) chạy trong mọi thí nghiệm trước nhưng chưa được ghi/đo riêng.

| Tên | Đổi so với P_row |
|---|---|
| P_row | (đầy đủ) |
| −interp | (b) → hàng NaN lấy trung vị σ_W của **toàn bộ** mặt đường trong ảnh (cách "ngây thơ" không cần hàng lân cận) |
| −smooth | bỏ (c): m(y) = trung vị hàng (đã nội suy), không làm trơn |

Ghi thêm (mô tả, không phải metric): % pixel mặt đường nằm trong hàng < 20 pixel đường, trên tập A.

## Dự đoán
12. % pixel đường nằm trong hàng thưa (< 20 px) < 1% → (b) chỉ chạm rất ít pixel.
13. −interp: |ΔF1| ≤ 0.005 so với P_row trên A và trên cả 4 điều kiện của B (hệ quả của 12).
14. −smooth: F1 trên A thấp hơn P_row ≥ 0.01 (trung vị từng hàng nhiễu + ổ gà lớn kéo trung vị hàng của chính nó lên → mất recall).
