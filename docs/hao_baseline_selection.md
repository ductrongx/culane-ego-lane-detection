# Chọn baseline làm mốc cho P

#baseline #E1

- Code chạy: `experiments/e1_diagnostic.py` -> kết quả ở `experiments/outputs/hao_e1/`
- Chạy lại: `python experiments/e1_diagnostic.py --output-dir experiments/outputs/hao_e1` (cỡ vài phút)

## 1. Thử những baseline nào

| Mã | Hàm | Tham số | Ý tưởng |
|---|---|---|---|
| B0 | `otsu_global` | mặc định | 1 ngưỡng Otsu cho cả mặt đường |
| B1 | `otsu_bimodal` | `max_valley_ratio=0.85`, `max_dark_fraction=0.1` | Otsu nhưng chỉ khi histogram có 2 đỉnh |
| ***B2*** | `adaptive_local` | `block_size=75`, `offset=5` | tối hơn trung bình xung quanh `offset` mức xám |
| B3 | `relative_median` | `ratio=0.9` | tối hơn `0.9 ×` trung vị mặt đường |

- Cả 4 dùng chung hậu xử lý: mở 7, đóng 7, bỏ vùng < 300 px
- Cả 4 cùng 1 giả định: ***ổ gà = chỗ tối*** -> bóng phá đúng giả định này

Đặt cạnh để so: ***P_row*** (`src/pothole_shadow/proposed/baseline.py`, hàm `p_row`)
- `median_k=15`, `win=31`, `rel_thr=2`, `fixed_thr=0.05` (chốt trên DEV)
- Không nhìn độ tối mà nhìn ***độ nhám***: `ln I − median₁₅(ln I)` -> độ lệch chuẩn ô 31×31 -> so với trung vị cùng hàng > 2 VÀ > 0.05
- Cùng hậu xử lý với B0–B3 -> khác nhau chỉ ở phần lõi

## 2. Chọn tham số trên DEV (không bóng)

- Tiêu chí: ***F1 cao nhất trên DEV không bóng***, xem thêm IoU và % ảnh không ổ gà để trống
- DEV: 393 ảnh có ổ gà + 200 ảnh không ổ gà (cùng tập `experiments/b2_tuning`)

| | F1 | IoU | P | R | % ảnh không ổ gà để trống |
|---|---|---|---|---|---|
| B0 | .072 | .037 | .038 | .561 | 0 |
| B1 | .008 | .004 | .132 | .004 | 96 |
| ***B2*** | ***.181*** | ***.099*** | .194 | .170 | 6.5 |
| B3 | .101 | .053 | .074 | .160 | 7 |
| ***P_row*** | ***.363*** | ***.222*** | .376 | .350 | 4 |

- B2 tốt nhất trong B0–B3 -> ***chọn B2 làm baseline chính***
- P_row gấp đôi B2 ngay cả khi ***không có bóng*** (F1 .363 vs .181)
- B0 tô bừa (% ảnh sạch = 0), B1 gần như không tô gì -> chỉ để tham khảo
- Tham số B2 `(75, 5)`: dò lưới 30 cấu hình ở `experiments/b2_tuning` -> nằm trên "sống núi" F1, kém đỉnh `(51, 3)` chỉ .012 nhưng ít tô nhầm hơn -> giữ `(75, 5)`
- ***Giữ nguyên tham số này trên EVAL***, không chỉnh lại

## 3. Kết quả trên EVAL theo tier (bóng vẽ tay)

| | tier_1 (157 ảnh) | tier_2 (10 ảnh) | tier_3 (4 ảnh) |
|---|---|---|---|
| ***B2*** F1 / IoU | .107 / .057 | .078 / .040 | .071 / .037 |
| B3 F1 / IoU | .076 / .039 | .052 / .027 | .102 / .054 |
| B0 F1 / IoU | .044 / .022 | .002 / .001 | .109 / .057 |
| B1 F1 / IoU | 0 / 0 | 0 / 0 | 0 / 0 |
| ***P_row*** F1 / IoU | ***.216 / .121*** | ***.157 / .085*** | ***.139 / .075*** |

- B2 tụt đều khi bóng tăng: F1 .107 -> .078 -> .071
- P_row cũng tụt (.216 -> .157 -> .139) nhưng ở tier nào cũng ~gấp đôi B2
- B0, B3 nhảy lung tung ở tier_3 vì chỉ có 4 ảnh và 2 cái này tô rất rộng -> đừng đọc nhiều
- Chi tiết đủ cột: `experiments/outputs/hao_e1/e1_summary.md`

## 4. Cùng 1 ảnh, trước và sau khi phủ bóng -> hỏng ở đâu

- Lấy 59 ảnh EVAL tier_1 (ổ gà tối) -> phủ bóng nhân tạo 30% mặt đường, đậm dần `k = 1.0 -> 0.4`
- Ảnh, ổ gà, tham số giữ nguyên -> chỉ bóng thay đổi

| B2 | k = 1.0 (không bóng) | 0.8 | 0.6 | 0.4 |
|---|---|---|---|---|
| F1 | .169 | .056 | .042 | .039 |
| Precision | .125 | .031 | .023 | .021 |
| Recall | .261 | .268 | .316 | .330 |
| % vùng bóng bị tô nhầm | 2.6 | 33.8 | 58.1 | 66.5 |

- ***Recall không tụt***, chỉ precision tụt -> B2 không mất ổ gà, mà ***tô nhầm cả mảng bóng***
- Mới `k = 0.8` (bóng nhạt) đã tô nhầm 1/3 vùng bóng
- Bóng thật cũng y vậy: ở tier_2/3 ***~78% lỗi tô nhầm của B2 nằm trong bóng***
- Nhìn hình `fig2_e1_failure_cases.png`: tô kín mảng bóng + dải dọc mép bóng (B2 so với trung bình cửa sổ 75 px -> mép bóng kéo trung bình lệch)

> [!note] Tóm lại
> B2 hỏng vì ***bóng = vùng tối*** -> bị coi là ổ gà. Không phải do bỏ sót ổ gà.

P_row trên đúng 59 ảnh đó, cùng bóng, cùng seed:

| P_row | k = 1.0 | 0.8 | 0.6 | 0.4 |
|---|---|---|---|---|
| F1 | .217 | .218 | .219 | .215 |
| Precision | .129 | .130 | .131 | .128 |
| Recall | .683 | .683 | .684 | .681 |
| % vùng bóng bị tô nhầm | 6.3 | 6.3 | 6.2 | 6.6 |

- ***Gần như không đổi theo k*** -> bóng nhân tạo bị bước `ln − median` khử gần hết
- Nhưng ở k = 1.0 (không bóng) P_row tô nhầm 6.3% (B2 2.6%) -> tô rộng hơn

## 5. Mốc để đánh giá P

P phải hơn B2 ở mấy chỗ này (cùng tập, cùng metric):

| | Mốc B2 | P_row | Hơn? |
|---|---|---|---|
| F1 EVAL tier_1 / tier_2 / tier_3 | .107 / .078 / .071 | .216 / .157 / .139 | ✅ |
| IoU EVAL tier_1 / tier_2 / tier_3 | .057 / .040 / .037 | .121 / .085 / .075 | ✅ |
| % mặt đường tô nhầm trong bóng tier_2 / tier_3 | 8.05 / 14.76 | 1.83 / 5.59 | ✅ |
| Sai số % hư hỏng tier_1 / tier_2 / tier_3 | 2.54 / 9.40 / 19.88 | 4.68 / 4.45 / 10.12 | ❌ tier_1, ✅ tier_2–3 |
| Bóng nhân tạo: F1 ở k = 1.0 -> 0.4 | .169 -> .039 | .217 -> .215 | ✅ |

- Đề không chấm số tuyệt đối -> cái cần là ***P tụt chậm hơn B2 khi bóng tăng*** -> P_row đạt
- Chỗ P_row còn thua: ***ảnh không bóng*** -> sai số % hư hỏng cao hơn B2 (tô rộng hơn)
- tier_2 / tier_3 chỉ 10 / 4 ảnh -> đọc thận trọng
- Số P_row trên EVAL: `experiments/hao_e1_p_row.py` -> `experiments/outputs/hao_e1_p_row/` (cùng ảnh, cùng ca, cùng seed với E1)
