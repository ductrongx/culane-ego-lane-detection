# R-1 — Đo độ nhám: σ_W vs λ_min của tensor cấu trúc

**Khoá:** 2026-11-29, trước khi chạy.

## Câu hỏi
S-3: dưới bóng lá, độ nhám nền σ_W phồng ×3.55 → mọi cách chuẩn hoá đều hỏng. σ_W không phân biệt
"mép bóng" (gradient một hướng) với "kết cấu ổ gà" (gradient mọi hướng). λ_min có phân biệt được không?

## Hai cách đo (cùng đầu vào g = ln I − median₁₅(ln I) như P_row, cùng ô 31×31, chỉ tính trên mặt đường)
- σ_W = sqrt(E_W[g²] − E_W[g]²)  (hiện tại)
- √λ_min, với J = box₃₁( [g_x², g_x g_y; g_x g_y, g_y²] ), g_x, g_y = Sobel của G_{σ=1} * g,
  λ_min = (J_xx + J_yy)/2 − sqrt( ((J_xx − J_yy)/2)² + J_xy² ). Lấy căn để cùng đơn vị "biên độ" với σ_W.

## Đo gì (không cần ngưỡng)
Trên 99 ảnh DEV có ổ gà (như S-1), 4 điều kiện: không bóng, soft, sharp, dapple (k = 0.4, cùng seed S-1):
1. **Độ phồng nền** = trung vị đặc trưng trên đường lành khi có bóng / khi không bóng (trung vị theo ảnh). Lý tưởng = 1.
2. **AUC** tách pixel ổ gà khỏi pixel đường lành, trên đặc trưng **đã chia trung vị hàng** (đúng cái P_row dùng).
3. **AUC trong bóng**: pixel ổ gà vs pixel đường lành **nằm trong bóng** — đo riêng khả năng không nhầm bóng.

## Dự đoán
1. Không bóng: AUC của hai cách chênh nhau ≤ 0.03.
2. Dapple: độ phồng nền của √λ_min nhỏ hơn rõ σ_W (σ_W ≈ ×3.5 theo S-3) và AUC √λ_min cao hơn σ_W.
3. Sharp: √λ_min tốt hơn σ_W (mép thẳng có λ_min ≈ 0).
4. Điểm gãy: góc/chỗ giao của đốm lá vẫn sáng trên bản đồ √λ_min (xem hình).
