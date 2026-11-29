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

## Trạng thái: CHƯA CHẠY — nhóm chạy (giao ngày 2026-11-29)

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
