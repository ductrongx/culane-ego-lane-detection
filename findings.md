# Findings — Shadow-robust pothole segmentation

## Current Understanding
- **(Cập nhật H-M2, quan trọng nhất)** Khi dùng ngưỡng σ_W cố định thay Otsu: lấy log giữ nguyên recall dưới bóng; mọi thiệt hại
  do bóng là FP ở viền bóng. Khử chiếu sáng bằng median k=15 gỡ gần hết FP viền: F1 không bóng .265, bóng viền mềm .262,
  viền sắc .175 (log: .271/.085/.087). Bóng lá lốm đốm vẫn chưa giải quyết (F1 ≤ .09).
- Một số kết luận cũ dựa trên Otsu (H1 "ổ gà trong bóng bị bỏ sót", H-M1 "điểm lạ") là ảo giác do Otsu đổi ngưỡng.
- Không bóng (dev): P (σ_W trên ln I, w=31) đạt F1 .208, nhỉnh hơn baseline tốt nhất B2 (.172). Mọi phương pháp vẫn thấp
  tuyệt đối → dataset khó ngay cả khi không bóng (ổ gà không nhất thiết tối/nhám hơn hẳn).
- Lấy log là thứ tạo ra bất biến chiếu sáng; lọc đồng hình (σ=30) thêm rất ít (+0.01).
- **Cơ chế gãy chính là MÉP bóng sắc**, không phải độ tối: làm tối đều toàn mặt đường (k=0.4) thì P_log gần như
  giữ nguyên F1 (.193); bóng có mép sắc thì F1 còn .027. Mép càng mềm F1 càng hồi phục.

- High-pass σ nhỏ (σ=2, γL=0) gần bất biến với bóng mép mềm (F1 .134→.130) nhưng mất .074 F1 khi không bóng → σ là núm đánh đổi.

## Patterns and Insights
- σ_W cục bộ = "mọi biến thiên trong cửa sổ". Mép bóng là biến thiên lớn nhất trên mặt đường (ln(1/k) ≈ 0.9 ở k=.4),
  nên Otsu tách "mép bóng" chứ không tách "ổ gà".
- Chuẩn hoá σ_W theo từng ảnh làm phương pháp bất biến với tối ĐỀU; chỉ tối KHÔNG ĐỀU trong ảnh mới gây hại.
- Homomorphic chỉ có ích khi bề rộng mép ≳ σ lọc → bóng thật (mép hẹp) gần như không được lợi.

## Lessons and Constraints
- Otsu làm nhiễu so sánh: viền bóng đẩy ngưỡng Otsu lên/xuống, nên một bước khử chiếu sáng có thể trông tốt/xấu chỉ vì ngưỡng đổi (H-M1: med15 'tốt lên' dưới bóng là ảo). So sánh bước ② phải dùng ngưỡng cố định chọn trên TUNE.
- Đừng dùng F1 một mình khi bóng đè sát ổ gà: phương pháp tô cả mảng bóng (B3) được F1 cao giả. Luôn báo kèm shadow_fp_rate.
- data/metadata.csv của người dùng thiếu 50 mẫu extra → dùng data/metadata_full.csv.
- 1 lần chạy 99 ảnh × 3 phương pháp × 1 điều kiện ≈ 40 s.

## Open Questions
- Triệt mép bóng thế nào mà không xoá ổ gà (cũng có mép)? Mép bóng: dài, trơn, chỉ đổi độ sáng; mép ổ gà: ngắn, gồ ghề, đổi kết cấu.
- Bóng thật trong eval/extra có mép sắc cỡ nào?
