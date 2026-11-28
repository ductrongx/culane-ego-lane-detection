# H-V1 — Lọc ở mức vùng: ngưỡng pixel thấp + giữ/bỏ từng vùng theo đặc trưng vùng

**Khoá:** 2026-11-28, trước khi chạy. Người dùng chọn.

## Cơ sở
H-D1: ngưỡng kép mất ổ gà nhỏ/ít nhám (4/8 ảnh extra) và hiếm khi để ảnh không ổ gà sạch (4%).
Ý tưởng: hạ ngưỡng pixel để bắt nhiều ứng viên, rồi quyết định trên cả VÙNG (nhiều thông tin hơn 1 pixel).

## Thiết kế
- Ứng viên: median k=15, σ_W (w=31), pixel đạt r > 1.5 VÀ σ_W > .04, hậu xử lý chung (mở 7, đóng 7, ≥300 px).
- Đặc trưng vùng (src/pothole_shadow/proposed/region_filter.py): rough_contrast (σ_W vùng / σ_W vành 15px),
  darkness (ln I vùng − ln I vành), solidity, elongation, area_pct.
- Quy tắc = AND của: rough_contrast ≥ a, solidity ≥ s, elongation ≤ e, darkness ≤ d; lưới 700 quy tắc.
- Chọn trên TUNE (như H-O1): (chính) F1 cao nhất; (phụ) F1 cao nhất với ≥ 30% ảnh không ổ gà sạch.
- TEST: A dev trộn không bóng; B dev + bóng edge4; C extra 12 ảnh (8 có bóng). So với H-D1 (A .241, B .312, C .494).

## Dự đoán
1. Trên TUNE, vùng ổ gà (≥50% pixel thuộc GT) có trung vị solidity cao hơn, elongation thấp hơn, darkness âm hơn vùng không phải ổ gà.
2. A (chính): F1 ≥ .241; (phụ): ≥ 30% ảnh sạch với F1 ≥ .20.
3. C: lấy lại ổ gà ở ≥ 2/4 ảnh mà H-D1 mất (F1 ảnh > .10), micro-F1 tier_2+3 ≥ .40.
