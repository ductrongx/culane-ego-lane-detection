# O-1 — So sánh tổng thể: ban đầu vs sau tối ưu, cùng tập, cùng metric (CONFIRMATORY cho P; B2 để tham chiếu)

| Tên | Cấu hình (không chỉnh thêm) |
|---|---|
| B2 | baseline tìm theo độ tối: adaptive_local mặc định (block 75, offset 5) |
| P_goc | đúng docs/proposed_method_theory.md: homomorphic σ=3.3, γL=.5, γH=1.5 → σ_W(w=31) → Otsu |
| P_toiuu | median k=15 → σ_W(w=31) → (σ_W/median hàng > 2) AND (σ_W > .05) |

Hậu xử lý giống nhau (mở 7, đóng 7, bỏ vùng < 300 px).

Tập:
- A dev TEST trộn (99 có ổ gà + 99 không), không bóng
- B 99 ảnh dev có ổ gà + bóng giả k=.4: viền mềm (edge4), viền sắc (edge0), bóng lá (dapple)
- C extra (50, đường đất, bóng thật)
- D EVAL toàn bộ 1055 ảnh (trộn), và riêng ảnh có ổ gà theo tier 1/2/3 — lần đầu chạm EVAL

Metric: micro P/R/F1/IoU theo pixel trong mặt đường; % ảnh có ổ gà bắt được (≥1 px TP);
% ảnh không ổ gà để trống hoàn toàn.

Dự đoán: P_toiuu > P_goc về F1 trên mọi tập có bóng (B, C, D tier 2/3) và về % ảnh sạch;
P_goc ≥ B2 trên A. Trên EVAL, F1 tuyệt đối của mọi cách < .15 (ổ gà nhỏ).
