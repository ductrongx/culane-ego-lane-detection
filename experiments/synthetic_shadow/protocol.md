# S-1 — Bóng nhân tạo: B2 vs P_row theo độ đậm k và loại bóng

**Khoá:** 2026-11-29, trước khi chạy.

## Câu hỏi
EVAL tier_3 chỉ có 4 ảnh: chưa đủ để nói P_row có **ít bị bóng ảnh hưởng hơn** B2 không
(F1 tier_3/tier_1: P_row 0.64, B2 0.66). Bóng nhân tạo giữ nguyên ảnh và nhãn, chỉ đổi bóng,
nên mọi thay đổi chỉ do bóng. Đồng thời tách được **loại bóng nào** làm P_row gãy.

## Thiết kế
- Dữ liệu: DEV, 99 ảnh có ổ gà (mỗi 4 ảnh lấy 1, giống các thí nghiệm trên nhánh research). Không chạm EVAL.
- Mô hình bóng: I' = I · (1 − (1 − k) · soft), k ∈ {1.0, 0.8, 0.6, 0.4, 0.2}.
- 3 loại bóng (cùng hàm của nhánh research):
  | Tên | Hình dạng | Mép |
  |---|---|---|
  | soft | mảng tán cây ~30% mặt đường ∪ vùng ổ gà nới 20 px (bóng chắc chắn đè ổ gà) | mềm (σ = 4 px) |
  | sharp | như soft | sắc (σ = 0) |
  | dapple | đốm lá nhỏ, ~40% mặt đường | gần sắc (σ = 1 px) |
- Phương pháp (tham số đã chốt): empty, B2 (75, 5), P_row.
- Metric: micro P/R/F1, % mặt đường tô nhầm trong bóng, sai số % hư hỏng;
  **độ giữ F1** = F1(k) / F1(k = 1) cho từng phương pháp.

## Dự đoán
1. B2: F1 giảm đều khi k giảm, với cả 3 loại bóng; tô nhầm trong bóng tăng mạnh (giống E1).
2. P_row, bóng soft: gần như không đổi — độ giữ F1 ≥ 0.8 ở k = 0.4.
3. P_row, bóng sharp: tụt nhiều hơn soft (dải FP ở mép bóng).
4. P_row, bóng dapple: tụt nhiều nhất trong 3 loại (đốm lá trông "nhám").
5. Ở k = 0.4, độ giữ F1 của P_row > của B2 với soft và sharp.

## S-3 (2026-11-29, trước khi chạy): bóng lá — trộn hàng/cột có cứu được không?
Cùng 99 ảnh DEV, cùng bóng dapple của S-1, k ∈ {1, 0.6, 0.4}. Phương pháp: B2, P_row, P_col, P_cross, P_and, P_or.
Đo thêm **độ phồng trung vị** = trung vị theo hàng (hoặc cột) của σ_W khi có bóng chia cho khi không bóng.

Dự đoán:
6. Kiểm cơ chế S-1: ở k = 0.4 trung vị σ_W theo hàng phồng ≥ 2 lần.
7. Đốm lá phủ đều mọi hướng → trung vị theo cột phồng gần như hàng → P_col, P_cross, P_and **không** cứu được recall
   (recall mỗi cách ≤ recall P_row + 0.03 ở k = 0.4). P_and còn kém hơn P_row.
