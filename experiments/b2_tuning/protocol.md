# B2-T — Dò tham số (b, c) cho baseline B2 `adaptive_local`

**Khoá:** 2026-11-29, trước khi chạy.

## Mục đích
Đưa B2 về phiên bản tốt nhất của chính nó khi không có bóng, để so sánh với P công bằng.
Đây là việc bắt buộc của thực nghiệm, không phải đóng góp của nhóm.

## Cơ sở lý thuyết (docs/proposed_method_theory.md, mục B2)
- Đường kính tương đương ổ gà trên DEV: trung vị 51 px, phân vị 75% = 76 px, 90% = 126 px.
- Ổ gà tự triệt tiêu khi chiếm tỉ lệ ρ lớn trong ô: điều kiện bắt được là Δ(1 − ρ) > c → cần b lớn.
- Dải FP ở mép bóng rộng ≈ b/2 → b lớn có giá (không đo ở bước này, đo ở bước bóng nhân tạo).
- Notebook 02: c = 5 là giá trị nhỏ nhất của lưới cũ → mở rộng lưới xuống.

## Thiết kế
- Dữ liệu: DEV, 393 ảnh có ổ gà + 200 ảnh không ổ gà (chọn ngẫu nhiên, seed 0). Không chạm EVAL.
- Lưới: b ∈ {31, 51, 75, 101, 151, 201}, c ∈ {1, 2, 3, 5, 8}. Các tham số khác giữ mặc định
  (blur 5, open 7, close 7, min_area 300).
- Mốc so sánh: dự đoán rỗng (không tô gì).
- Metric chọn: micro-F1 theo pixel trên 393 ảnh có ổ gà.
- Metric phụ: micro P/R/IoU, sai số % hư hỏng trung bình (ảnh có ổ gà);
  % ảnh không ổ gà để trống và % mặt đường bị tô nhầm trung bình (ảnh không ổ gà).

## Dự đoán
1. F1 tốt nhất ở b ∈ {101, 151} (lớn hơn 75).
2. F1 tốt nhất ở c ∈ {2, 3} (nhỏ hơn 5).
3. Recall tăng khi b tăng (đến khi ô lớn hơn ~2–3 lần đường kính ổ gà).
4. c nhỏ làm tô nhầm trên ảnh không ổ gà tăng mạnh (% ảnh sạch giảm).
