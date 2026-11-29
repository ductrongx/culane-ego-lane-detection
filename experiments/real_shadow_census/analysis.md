# R-3 — Kết quả

`results/per_image.csv`, `results/top_p.png`. 37 ảnh có bóng thật; 33 đo được (4 ảnh < 2000 px bóng).

## Đối chiếu dự đoán
1. Đa số ảnh p_median < 0.1: **SAI** — chỉ 11/33 (gần như toàn bộ là ảnh extra).
2. Ảnh p_median ≥ 0.15 ≤ 5/37: **SAI về số** — 18/33. **Nhưng xem ảnh (top_p.png): không ảnh nào là bóng lá đốm.**
   Tất cả là bóng khối của cây ven đường, 1–3 mảng (n_blobs), thường ở **phía xa** (gần đỉnh ảnh).
3. Ảnh p cao: σ_W phồng > MAD phồng: **ĐÚNG MỘT PHẦN** — vài ảnh bóng nhỏ (992866: σ_W×7.9, MAD×1.6),
   nhưng ở ảnh bóng lớn hai cái phồng gần bằng nhau (vd 1025856: ×2.72 vs ×2.27).

## Đọc kết quả
- **Bóng lá đốm gần như không có trong dữ liệu thật.** R-2 tối ưu cho tình huống không xuất hiện.
- **p định nghĩa trong R-2 không chỉ đếm "mép".** |g| > 3σ₀ đúng với mọi pixel nhiễu lớn. Ở bóng thật MAD cũng
  phồng ×2–4 ⇒ biến thiên trong bóng là **dày**, không thưa ⇒ không phải mép, MAD không cứu được.
- Hai giả thuyết (CHƯA kiểm) cho biến thiên dày trong bóng thật:
  (a) **Nhiễu cảm biến/JPEG bị log khuếch đại**: d(ln I) = dI / I → vùng tối (I nhỏ) nhiễu ln I lớn hơn.
      Bóng tổng hợp không có hiệu ứng này (nhân k lên ảnh sáng, nhiễu không đổi theo k).
  (b) **Gây nhiễu vị trí**: bóng nằm phía xa (đỉnh ảnh), σ₀ lấy từ phần ngoài bóng chủ yếu ở gần.
      Đã có chia trung vị hàng trong P_row, nhưng chỉ số "độ phồng" ở đây thì không chia theo hàng.
- Ảnh extra (camera khác) có p ≈ 0 và độ phồng < 1: hiện tượng phụ thuộc camera/nguồn ảnh.

## Kết luận
Không đổi σ_W → MAD trong P_row. Thất bại chính trên bóng thật không phải "mép thưa" mà là "biến thiên dày
trong vùng tối" — cần một thí nghiệm riêng tách (a) và (b) trước khi đề xuất gì.
