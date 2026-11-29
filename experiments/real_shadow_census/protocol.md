# R-3 — Bóng thật có "lá đốm" không? (đo p trên ảnh thật)

**Khoá:** 2026-11-29, trước khi chạy. Chỉ đo/đếm, **không chỉnh tham số** (EVAL đã dùng để báo cáo).

## Câu hỏi
R-2: MAD thắng σ_W chỉ dưới bóng lá (p ≈ .19), thua ở chỗ khác. Bóng lá có chiếm phần đáng kể của bóng thật không?

## Dữ liệu
Mọi ảnh có shadow_ratio_percent > 0 và có mặt nạ SHADOW: 25 EVAL + 12 extra = 37 ảnh.

## Đo gì (cùng định nghĩa R-2)
g = ln I − median₁₅(ln I); σ₀ = 1.4826·MAD(g) trên đường lành **ngoài bóng** của chính ảnh;
pixel mép = |g| > 3σ₀; p = tỉ lệ pixel mép trong ô 31×31. Với mỗi ảnh (bỏ ảnh có < 2000 px đường lành trong bóng):
- p_median trên đường lành trong bóng (so mốc tổng hợp: sharp .039, dapple .193),
- độ phồng = trung vị đặc trưng trong bóng / ngoài bóng, cho σ_W và MAD,
- số mảnh bóng (thành phần liên thông ≥ 50 px trong mặt đường).

## Dự đoán
1. Đa số ảnh có p_median < 0.1 (bóng khối lớn kiểu cây/xe, giống sharp).
2. Ảnh "giống lá đốm" (p_median ≥ 0.15) ≤ 5/37.
3. Ở ảnh giống lá đốm, σ_W phồng > MAD phồng; ở ảnh còn lại hai cái gần bằng nhau.
