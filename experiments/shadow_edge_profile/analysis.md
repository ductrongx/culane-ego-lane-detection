# S-2 — Kết quả

`results/summary.csv`, `results/per_image.csv`, `results/fig_profile.png`.

| Nhóm | n | Độ rộng mép w₁₀₋₉₀ (px) | Độ đậm k̂ | Độ vụn (1/px) | % mặt đường có bóng |
|---|---|---|---|---|---|
| Thật · EVAL tier 2–3 | 14 | **11.2** | 0.43 | **0.037** | 16.7 |
| Thật · extra tier 2–3 | 8 | **13.5** | 0.64 | **0.037** | 12.9 |
| Nhân tạo · soft | 20 | 10.7 | 0.41 | 0.032 | 33.8 |
| Nhân tạo · sharp | 20 | 2.1 | 0.40 | 0.032 | 33.8 |
| Nhân tạo · dapple | 20 | 3.5 | 0.40 | 0.119 | 40.0 |

(trung vị theo ảnh)

## Kiểm tra phép đo: nhãn vẽ tay có làm mép trông mềm hơn không?
Bóng sharp nhân tạo, thay nhãn đúng bằng đa giác thô có lệch ngẫu nhiên (giả lập vẽ tay):

| Nhãn | w trung vị |
|---|---|
| đúng | 2.1 px |
| đa giác eps 3, lệch ±2 px | 2.0 px |
| đa giác eps 5, lệch ±3 px | 2.4 px |
| đa giác eps 8, lệch ±4 px | 2.4 px |

→ Lấy **trung vị** theo từng khoảng cách nên phép đo gần như không bị sai số nhãn ảnh hưởng.
Mép rộng ~11–13 px của bóng thật là **thật**, không phải do nhãn.

## Đối chiếu dự đoán
1. Mép bóng thật gần sharp hơn soft: **SAI**. w thật 11–13 px ≈ soft (10.7), xa sharp (2.1).
2. Độ vụn bóng thật nằm giữa soft và dapple: **SAI phần lớn**. Trung vị 0.037 ≈ soft (0.032);
   chỉ 4/22 ảnh có độ vụn ≥ 0.07 (gần dapple).
3. Nhãn vẽ tay làm w bị đo rộng hơn: **SAI** (kiểm tra ở trên).

## Diễn giải
- Bóng thật trong dữ liệu **giống loại "soft" nhất** (mép mềm σ ≈ 4–5 px, mảng lớn), độ đậm EVAL ≈ 0.43 ≈ k = 0.4.
- Vậy giả thuyết "bóng thật sắc/vụn hơn" **không giải thích được** vì sao P_row tụt trên EVAL tier_3
  (độ giữ F1 0.64) trong khi với bóng soft nhân tạo P_row giữ 0.92.
- Khác biệt còn lại giữa bóng thật và nhân tạo: bóng nhân tạo nhân ảnh với k nên **giữ nguyên kết cấu** (ln I chỉ dịch
  một hằng số). Bóng thật có nhiễu cảm biến, nén JPEG và dải động hạn chế → **kết cấu trong bóng có thể bị mất/biến
  dạng** (điểm gãy #2 trong docs: "nhiễu cảm biến trong bóng quá tối"). Giả thuyết kế tiếp, chưa kiểm tra.
- Cỡ mẫu nhỏ (EVAL tier_3 = 4 ảnh) vẫn là một lời giải thích khả dĩ.
