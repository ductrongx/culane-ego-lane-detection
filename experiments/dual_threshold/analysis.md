# H-D1 — Kết quả (CONFIRMATORY)

Chọn trên TUNE (median k=15): fixed t=.08 · rel r=2.0 · **dual r=2.0 & t=.05**. Hình: `to_human/figs/hd1_extra_dual.png`.

| TEST | họ | precision | recall | F1 | % ảnh không ổ gà sạch |
|---|---|---|---|---|---|
| A dev trộn, không bóng | fixed | .133 | .247 | .173 | **15%** |
| | rel | .169 | .336 | .225 | 0% |
| | **dual** | **.194** | .318 | **.241** | 4% |
| B dev + bóng edge4 | fixed | .276 | .249 | .262 | – |
| | **dual** | **.333** | .294 | **.312** | – |
| C extra tier_2+3 (bóng thật) | fixed | .155 | .897 | .264 | – |
| | **dual** (= rel) | **.549** | .449 | **.494** | – |

## Đối chiếu dự đoán
1. (A) dual F1 ≥ max(fixed, rel): **ĐÚNG** (.241). dual sạch hơn fixed: **SAI** (4% < 15%).
2. (C) dual precision ≥ .20 và F1 > .264: **ĐÚNG** (.549 / .494).
3. (B) dual không kém fixed quá .02 dưới bóng: **ĐÚNG** (còn tốt hơn: .312 vs .262).

## Diễn giải
- Phần TƯƠNG ĐỐI giải quyết lệch miền: trên extra, dual = rel (sàn t=.05 không bao giờ là ràng buộc trên đường đất nhám).
  Ảnh: hầu hết vùng đỏ (đường nhám, dải bóng, cả bên trong bóng rất tối của img0021) biến mất.
- Phần TUYỆT ĐỐI thêm precision trên đường nhựa DNIT (rel .169 → dual .194) nhưng sàn chọn theo F1 thấp (.05)
  nên không đủ để làm ảnh không ổ gà "sạch". Mục tiêu "nói ảnh không có gì" và mục tiêu F1 pixel kéo về hai phía
  → có lẽ cần quyết định ở mức ảnh/đối tượng, không phải ngưỡng pixel.
- ⚠️ Micro-F1 trên extra che một sự chia đôi: 4/8 ảnh tăng mạnh (img0082 .38 → .72), 4/8 mất hẳn ổ gà
  (img0080, img0021, TSU33 .38 → .07, TSU134 → 0). Trung bình từng ảnh: .226 → .276. Ổ gà nhỏ/ít nhám hơn
  mặt đất xung quanh không vượt được "gấp 2 lần trung vị hàng". n = 8 → chỉ là hướng.
