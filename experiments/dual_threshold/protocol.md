# H-D1 — Ngưỡng kép: nhám hơn xung quanh (tương đối) VÀ đủ nhám (tuyệt đối)

**Khoá:** 2026-11-28, trước khi chạy. Người dùng chọn cải tiến #1.

## Cơ sở
H-O1/H-M2: ngưỡng tuyệt đối nói được "không có gì" nhưng không chuyển được sang mặt đường/camera khác (H-X1: extra bị tô gần hết).
H-R1: ngưỡng tương đối theo hàng thích nghi được nhưng "luôn tìm thấy gì đó" (0% ảnh sạch).
⇒ Ghép AND: ổ gà ⇔ σ_W/median_hàng > r VÀ σ_W > t_min.

## Thiết kế (bước ② = median k=15, w=31, hậu xử lý như cũ)
- 3 họ, mỗi họ chọn tham số theo micro-F1 trên TUNE (dev trộn, không bóng, như H-O1):
  fixed (chỉ t), rel (chỉ r), dual (r và t). Lưới r ∈ {1.5, 2, 2.5, 3}, t ∈ {.03 … .10}.
- TEST: (A) dev trộn không bóng (198 ảnh); (B) 99 ảnh dev có ổ gà + bóng giả edge4 (k=.4);
  (C) extra 12 ảnh có mặt nạ bóng (không chỉnh tham số trên extra).

## Dự đoán
1. (A) dual: % ảnh không ổ gà sạch > fixed, và F1 ≥ max(fixed, rel).
2. (C) tier_2+3: dual precision ≥ .20 (med15 fixed ở H-X1: .155) và F1 > .264.
3. (B) dual giữ độ bền với bóng: F1 edge4 không thấp hơn fixed quá .02.
