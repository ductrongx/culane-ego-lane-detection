# Chọn baseline làm mốc cho P

#baseline #E1

- Code chạy: `experiments/e1_diagnostic.py` -> kết quả ở `experiments/outputs/e1/`
- Chạy lại: `python experiments/e1_diagnostic.py` (cỡ vài phút)

## 1. Thử những baseline nào

| Mã | Hàm | Tham số | Ý tưởng |
|---|---|---|---|
| B0 | `otsu_global` | mặc định | 1 ngưỡng Otsu cho cả mặt đường |
| B1 | `otsu_bimodal` | `max_valley_ratio=0.85`, `max_dark_fraction=0.1` | Otsu nhưng chỉ khi histogram có 2 đỉnh |
| ***B2*** | `adaptive_local` | `block_size=75`, `offset=5` | tối hơn trung bình xung quanh `offset` mức xám |
| B3 | `relative_median` | `ratio=0.9` | tối hơn `0.9 ×` trung vị mặt đường |

- Cả 4 dùng chung hậu xử lý: mở 7, đóng 7, bỏ vùng < 300 px
- Cả 4 cùng 1 giả định: ***ổ gà = chỗ tối*** -> bóng phá đúng giả định này

## 2. Chọn tham số trên DEV (không bóng)

- Tiêu chí: ***F1 cao nhất trên DEV không bóng***, xem thêm IoU và % ảnh không ổ gà để trống
- DEV: 393 ảnh có ổ gà + 200 ảnh không ổ gà (cùng tập `experiments/b2_tuning`)

| | F1 | IoU | P | R | % ảnh không ổ gà để trống |
|---|---|---|---|---|---|
| B0 | .072 | .037 | .038 | .561 | 0 |
| B1 | .008 | .004 | .132 | .004 | 96 |
| ***B2*** | ***.181*** | ***.099*** | .194 | .170 | 6.5 |
| B3 | .101 | .053 | .074 | .160 | 7 |

- B2 tốt nhất -> ***chọn B2 làm baseline chính***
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

- B2 tụt đều khi bóng tăng: F1 .107 -> .078 -> .071
- B0, B3 nhảy lung tung ở tier_3 vì chỉ có 4 ảnh và 2 cái này tô rất rộng -> đừng đọc nhiều
- Chi tiết đủ cột: `experiments/outputs/e1/e1_summary.md`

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

## 5. Mốc để đánh giá P

P phải hơn B2 ở mấy chỗ này (cùng tập, cùng metric):

| Mốc (B2) | Giá trị |
|---|---|
| F1 EVAL tier_1 / tier_2 / tier_3 | .107 / .078 / .071 |
| IoU EVAL tier_1 / tier_2 / tier_3 | .057 / .040 / .037 |
| % mặt đường tô nhầm trong bóng tier_2 / tier_3 | 8.05 / 14.76 |
| Sai số % hư hỏng tier_1 / tier_2 / tier_3 | 2.54 / 9.40 / 19.88 |
| Bóng nhân tạo: F1 ở k = 1.0 -> 0.4 | .169 -> .039 |

- Đề không chấm số tuyệt đối -> cái cần là ***P tụt chậm hơn B2 khi bóng tăng***
