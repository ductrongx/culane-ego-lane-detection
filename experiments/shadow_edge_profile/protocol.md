# S-2 — Bóng thật giống loại bóng nhân tạo nào? (độ sắc mép + độ vụn)

**Khoá:** 2026-11-29, trước khi chạy.

## Câu hỏi
S-1: P_row giữ 92% F1 với bóng mép mềm nhưng chỉ 53% (mép sắc) và 29% (đốm lá).
EVAL thật: P_row tụt tương đối ngang B2 (0.64 so với 0.66). Giả thuyết: bóng thật **sắc** và/hoặc **vụn** hơn bóng "soft".

## Đo gì (chỉ đo dữ liệu, không chạy phương pháp nào)
Trên mỗi ảnh, dùng mặt nạ bóng (trong mặt đường):
1. **Độ rộng mép bóng w₁₀₋₉₀ (px)**: lấy khoảng cách có dấu d tới mép bóng (âm = trong bóng), gom ln I theo d
   (|d| ≤ 15 px), lấy trung vị mỗi d → hồ sơ mép trung bình. w = khoảng cách giữa điểm hồ sơ đạt 10% và 90%
   của bậc nhảy. Mép Gauss σ cho w ≈ 2.56σ.
2. **Độ đậm k̂** = exp(ln I trong − ln I ngoài) (trung vị vành 8–15 px hai phía).
3. **Độ vụn** = chiều dài mép bóng / diện tích bóng (1/px): mảng lớn → nhỏ, đốm lá → lớn.

## Dữ liệu
- Bóng thật: EVAL tier_2 (10) + tier_3 (4); extra có nhãn bóng tier_2/3 (8). Nhãn bóng vẽ tay.
- Mốc hiệu chuẩn: 20 ảnh DEV (mỗi 20 ảnh lấy 1) phủ bóng nhân tạo soft / sharp / dapple ở k = 0.4 bằng đúng hàm của S-1.
  Đo bằng cùng hàm → so sánh trực tiếp.
- Chạm EVAL chỉ để đo tính chất bóng (không đo phương pháp); kết quả có thể dẫn tới sửa P, nên mọi thay đổi sau đó
  phải kiểm lại trên DEV/extra trước.

## Dự đoán
1. Mép bóng thật có w gần sharp (nhỏ) hơn soft.
2. Độ vụn bóng thật nằm giữa soft và dapple.
3. Hạn chế đã biết: nhãn vẽ tay lệch vài px làm hồ sơ mép bị nhoè → w bóng thật bị đo **rộng hơn** thực tế.
