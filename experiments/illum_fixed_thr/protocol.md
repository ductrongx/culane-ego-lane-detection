# H-M2 — So sánh bước khử chiếu sáng với NGƯỠNG CỐ ĐỊNH (bỏ nhiễu do Otsu)

**Khoá:** 2026-11-28, trước khi chạy. Lý do: chẩn đoán H-M1 cho thấy Otsu đổi ngưỡng theo viền bóng,
làm lẫn tác dụng của bước ② với hành vi của ngưỡng.

## Thiết kế
- Biến thể bước ②: log, hp2 (Gauss high-pass σ=2), med15, med31, med61. w=31, hậu xử lý như cũ.
- Mỗi biến thể có NGƯỠNG CỐ ĐỊNH RIÊNG (thang σ_W khác nhau), chọn theo micro-F1 trên TUNE của H-O1
  (dev, không bóng, có + không ổ gà). Lưới 0.02 → 0.16 bước 0.01.
- TEST: 99 ảnh dev có ổ gà (như H-M1), 4 điều kiện: noshadow, edge4, edge0, dapple (cùng seed với H-M1).
- Kiểm tra tái lập: log phải chọn lại ≈ .09 và cho F1 noshadow ≈ .271 (H-O1).

## Dự đoán
1. noshadow: med31 trong khoảng ±.02 F1 so với log.
2. edge4: med31 ≥ log + .10. edge0: med15 > med31 > log (median bo góc nhiều hơn khi k lớn).
3. Hết "điểm lạ": không biến thể nào có F1 edge0 > noshadow.
4. dapple: mọi biến thể mất ≥ 50% F1 so với noshadow (median không xử lý được đốm lá).
