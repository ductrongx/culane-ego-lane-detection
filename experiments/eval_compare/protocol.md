# E-EVAL — Chạy cấu hình đã khoá trên EVAL (bóng thật) + so từng ảnh (CONFIRMATORY)

Tham số KHÔNG chỉnh thêm; tất cả đã chọn trên TUNE (dev) ở các bước trước.

| Tên | Cấu hình |
|---|---|
| doc | homomorphic σ=3.3, γL=.5, γH=1.5 (đúng proposed_method_theory.md) + Otsu |
| med15_fixed | median k=15, σ_W(w=31) > .08 |
| med15_dual | median k=15, (σ_W / trung vị hàng > 2) AND (σ_W > .05) — cấu hình tốt nhất |

Tập: eval (1055 ảnh: 171 có ổ gà, tier_1/2/3 theo bóng thật; 884 không ổ gà) + extra (50).
Đo: micro P/R/F1 theo pixel; % ảnh không ổ gà để trống hoàn toàn; % ảnh có ổ gà bắt được ≥1 pixel ổ gà.

**Dự đoán:**
1. med15_dual có F1 cao nhất trên eval có ổ gà, và % ảnh sạch cao nhất.
2. Trên eval tier_2/3 (bóng thật đè ổ gà) med15_* hơn doc.
3. Thứ tự giữ như trên dev: dual > fixed > doc trên eval trộn.

Gallery: mọi ảnh eval có ổ gà + extra + 30 ảnh eval không ổ gà (chọn ngẫu nhiên, seed 0), mỗi ảnh 4 ô
[ảnh gốc + nhãn | doc | med15_fixed | med15_dual].
