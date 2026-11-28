# H-M1 — Khử chiếu sáng bằng median (giữ viền) thay cho Gauss

**Khoá:** 2026-11-28, trước khi chạy. Ý người dùng chọn: hướng A.

## Cơ sở
H1.1: P gãy vì viền bóng sắc. H2: high-pass Gauss σ nhỏ triệt viền nhưng mất F1 khi không bóng
(Gauss làm nhoè viền ⇒ phần dư lớn ở viền). Median giữ bậc thang ⇒ phần dư ≈ 0 ở viền bóng lớn hơn k/2.

## Thiết kế (giữ y như H2 để so trực tiếp: 99 ảnh dev, w=31, ngưỡng Otsu)
Điều kiện: noshadow; edge4 (k=.4, mép 4px); edge0 (k=.4, mép sắc) — bóng đè ổ gà như H1/H2;
dapple (k=.4, bóng lá: cover .4, blob_sigma 8, mép 1px, trên toàn mặt đường).
Phương pháp: P_log, P_hp2 (từ H2), P_med15, P_med31, P_med61 (k median).

## Dự đoán
1. edge4 & edge0: P_med31 F1 ≥ .15 (P_log .040/.027; P_hp2 .130/.069).
2. noshadow: P_med31 mất ≤ .02 so với P_log (.208) — tức KHÔNG phải đánh đổi như H2.
3. dapple: lợi ích nhỏ hơn bóng mảng lớn; k median càng nhỏ càng tốt với đốm lá.
