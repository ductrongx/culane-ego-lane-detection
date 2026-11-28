# H2 — High-pass σ nhỏ (đúng σ≈3.3 px của lý thuyết gốc) làm σ_W bền với mép bóng

**Khoá:** 2026-11-28, trước khi chạy.

## Lập luận
Lọc thông cao (γL=0, γH=1) một bước nhảy cao h cho một "lưỡng cực" rộng ~2σ, biên độ ~h/2.
Phương sai trong cửa sổ w quanh mép giảm cỡ σ/w lần so với bước nhảy thô (h²/4), còn kết cấu ổ gà
(tần số cao, thang < σ) gần như giữ nguyên. Nên σ nhỏ ⇒ mép bóng yếu đi so với ổ gà.

## Thiết kế (99 ảnh dev, w=31)
Điều kiện: noshadow (k=1), edge4 (k=0.4, edge_sigma=4), edge0 (k=0.4, mép sắc).
Phương pháp: P_log (đối chứng), P_hp σ ∈ {2, 4, 8, 16} với γL=0, γH=1.

## Dự đoán
1. Ở edge4/edge0: F1 tăng khi σ giảm; P_hp σ=2–4 đạt ≥ 0.12 ở edge4 (P_log .040).
2. Ở noshadow: P_hp σ nhỏ mất ≤ 0.03 F1 so với P_log (.208) — vì ổ gà lớn có cả kết cấu tần số thấp.
3. Đánh đổi: σ quá nhỏ (2) sẽ bắt nhầm hạt đá → precision noshadow giảm.
