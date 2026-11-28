# H-M2 — Kết quả (CONFIRMATORY)

Ngưỡng chọn trên TUNE: log .09 · hp2 .06 · med15 .08 · med31 .09 · med61 .09.
Kiểm tra tái lập: log noshadow F1 = .271 — **khớp đúng H-O1** ✅.

| biến thể | noshadow | edge4 | edge0 | dapple | (micro-F1, 99 ảnh dev có ổ gà) |
|---|---|---|---|---|---|
| log | .271 | .085 | .087 | .079 |
| hp2 | .225 | .223 | .056 | .091 |
| **med15** | .265 | **.262** | **.175** | .090 |
| med31 | **.290** | .195 | .111 | .080 |
| med61 | .289 | .111 | .086 | .079 |

Recall gần như KHÔNG đổi giữa noshadow/edge4/edge0 cho mọi biến thể (log .404/.424/.425; med15 .247/.249/.255).
Tỉ lệ bóng bị tô nhầm ở edge4: log .48 · med31 .10 · med15 .03 · hp2 .02.

## Đối chiếu dự đoán
1. noshadow med31 trong ±.02 so với log: **ĐÚNG** (+.019).
2. edge4 med31 ≥ log + .10: **ĐÚNG** (+.110). edge0 med15 > med31 > log: **ĐÚNG** (.175 > .111 > .087).
3. Không biến thể nào edge0 > noshadow: **ĐÚNG** — "điểm lạ" H-M1 biến mất ⇒ xác nhận nó do Otsu.
4. dapple mất ≥ 50%: **ĐÚNG** (mất 66–71%).

## Diễn giải (thay đổi cách hiểu H1)
- Với ngưỡng cố định, **recall không giảm dưới bóng** ⇒ lấy log ĐÃ giữ được độ nhám bên trong bóng (đúng lý thuyết).
  Việc "ổ gà trong bóng bị bỏ sót" ở H1 phần lớn là do Otsu nâng ngưỡng, không phải do log thất bại.
- Toàn bộ thiệt hại do bóng (với ngưỡng cố định) là **FP ở viền bóng** (precision .204 → .047 với log).
- Median gỡ FP viền: med15 gần như bất biến ở viền mềm (.265 → .262), giữ được nhiều nhất ở viền sắc (.175),
  chỉ mất .006 khi không bóng so với log ⇒ **med15 + ngưỡng cố định là cấu hình tốt nhất tới giờ dưới bóng.**
  Đánh đổi theo k còn đó nhưng nhỏ: k lớn hơn → tốt hơn chút khi không bóng, kém hơn nhiều ở viền sắc.
- Bóng lá vẫn hỏng hoàn toàn (73–95% vùng bóng bị tô) ⇒ cần hướng khác (sắc độ).
