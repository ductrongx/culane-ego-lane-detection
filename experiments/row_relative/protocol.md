# H-R1 — Độ nhám tương đối theo hàng giảm tô nhầm mặt đường nhám

**Khoá:** 2026-11-28, trước khi chạy.

## Cơ sở
- Gallery 787 ảnh dev không ổ gà (σ_W > 0.09): loại FP lớn nhất là mặt đường nhám đều, nhất là gần camera.
- Đo trước (50 ảnh không ổ gà): median σ_W tăng từ 0.027 (xa) → 0.052 (gần), ≈ ×1.9.

## Phương pháp
r(x,y) = σ_W(x,y) / median_hàng_y(σ_W) (làm trơn theo y, σ=10 hàng); tô khi r > rel_thr.

## Thiết kế
Giống H-O1: TUNE/TEST tách theo chỉ số (dev, không bóng, có + không ổ gà). rel_thr ∈ {1.5, 2, 2.5, 3, 3.5, 4}
chọn theo micro-F1 trên TUNE. So trên TEST với Otsu và fixed σ_W > 0.09.

## Dự đoán
1. Precision tập trộn ≥ 0.13 (fixed: .102).
2. Tỉ lệ ảnh không ổ gà KHÔNG bị tô gì tăng rõ: ≥ 25% (fixed: 7%).
3. F1 chỉ ảnh có ổ gà ≥ .271 (không tệ hơn fixed).
Rủi ro: ổ gà lớn chiếm nhiều pixel của một hàng → kéo median lên → mất recall.
