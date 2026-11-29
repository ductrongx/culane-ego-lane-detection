# R-4 — P_row vs P_row_MAD: F1 phân đoạn thật (không chỉ AUC)

**Khoá:** 2026-11-29, trước khi chạy. Không chỉnh tham số: P_row_MAD = P_row y hệt (median₁₅, ô 31,
rel_thr 2.0 AND fixed_thr 0.05) chỉ thay σ_W bằng σ̂_MAD (cùng đơn vị σ nên giữ nguyên fixed_thr). B2 (75,5) làm mốc.

## Dữ liệu
- DEV tổng hợp (như S-1/R-2): 99 ảnh, không bóng + soft/sharp/dapple ở k = 0.4.
- Ảnh thật: EVAL có ổ gà (171, theo tier) + extra (50, theo tier). Chỉ báo cáo, không dùng để chọn gì.

## Đo
micro F1, precision, recall, % mặt đường tô nhầm trong bóng (summarize_by_group).

## Dự đoán (từ R-2 AUC và R-3)
1. DEV dapple: F1 P_row_MAD > P_row.
2. DEV không bóng / soft: F1 P_row_MAD < P_row (R-2: AUC thấp hơn .05–.07; mất vành ổ gà → recall giảm).
3. Ảnh thật (EVAL, extra, mọi tier): P_row_MAD không tốt hơn P_row quá +0.02 F1 (R-3: biến thiên trong bóng thật là dày).
