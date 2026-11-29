# B2-T — Kết quả

`results/summary.csv`, `results/per_image.csv`. DEV: 393 ảnh có ổ gà + 200 ảnh không ổ gà (seed 0).

## Micro-F1 trên 393 ảnh có ổ gà

| b \ c | 1 | 2 | 3 | 5 | 8 |
|---|---|---|---|---|---|
| 31 | .172 | .181 | .165 | .115 | .061 |
| 51 | .146 | .181 | **.193** | .168 | .113 |
| 75 | .124 | .158 | .180 | .181 (mặc định) | .138 |
| 101 | .109 | .138 | .162 | .177 | .145 |
| 151 | .093 | .114 | .134 | .158 | .146 |
| 201 | .084 | .100 | .115 | .140 | .139 |

## So sánh vài cấu hình

| Cấu hình | P | R | F1 | Sai số % hư hỏng | % ảnh không ổ gà để trống |
|---|---|---|---|---|---|
| Dự đoán rỗng | — | 0 | 0 | 3.54 | 100 |
| B2 (51, 3) — F1 cao nhất | .178 | .210 | .193 | 3.52 | 3.0 |
| B2 (75, 5) — mặc định | .194 | .170 | .181 | 3.22 | 9.0 |

## Đối chiếu dự đoán
1. F1 tốt nhất ở b ∈ {101, 151}: **SAI**. Tốt nhất ở b = 51.
2. F1 tốt nhất ở c ∈ {2, 3}: **ĐÚNG** (c = 3), nhưng chỉ khi đi cùng b nhỏ.
3. Recall tăng khi b tăng: **ĐÚNG**. Ở c = 3: .138 → .210 → .244 → .262 → .281 → .292.
4. c nhỏ làm tô nhầm trên ảnh không ổ gà tăng mạnh: **ĐÚNG**. c ≤ 2 (trừ b = 31) cho 0% ảnh sạch.

## Diễn giải
- **Mặt F1 là một "sống núi" chéo**: b tăng thì c tối ưu cũng tăng ((31,2), (51,3), (75,5), (101,5)).
  Ô lớn chứa nhiều biến thiên chậm của mặt đường hơn → nhiều pixel lệch khỏi μ hơn → cần c lớn hơn để giữ precision.
- **Lý thuyết ρ chỉ đúng một nửa**: b lớn đúng là tăng recall (dự đoán 3), nhưng precision giảm nhanh hơn,
  nên F1 không tăng. Dự đoán 1 bỏ qua cái giá về precision.
- **Mặc định (75, 5) nằm trên sống núi**, chỉ kém đỉnh 0.012 F1 (chưa kiểm định thống kê),
  nhưng sai số % hư hỏng và % ảnh sạch tốt hơn đỉnh.
- **Sai số % hư hỏng của B2 gần như bằng dự đoán rỗng** (3.22–3.52 so với 3.54).
  Về ước lượng mức hư hỏng, B2 gần như không hơn việc không làm gì.
