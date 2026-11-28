# Findings — Shadow-robust pothole segmentation

Bản cho nhóm (đầy đủ, có hình): `docs/RESEARCH_NOTES.md`. File này là bộ nhớ ngắn gọn.

## Current Understanding (sau 12 bước, 2026-11-28)
- Cấu hình tốt nhất: median k=15 retinex → σ_W (w=31) → (σ_W/median_hàng > 2) AND (σ_W > .05) → hậu xử lý.
  Dev trộn F1 .241 · dev + bóng giả viền mềm .312 · extra bóng thật .494 (micro; 4/8 ảnh mất ổ gà).
- Log giữ recall bên trong bóng (với ngưỡng cố định). Thiệt hại do bóng = FP ở viền bóng (σ_W ≈ ln(1/k)/2).
- Median (giữ viền) gỡ FP viền tốt hơn mọi Gauss high-pass; hỏng ở viền cong / đốm < k/2 → bóng lá chưa giải quyết.
- Trần σ_W ≈ .25 F1 trên DNIT trộn: chỉ độ nhám-tương-đối và diện tích phân biệt ổ gà; độ tối và hình dạng thì không.

## Patterns and Insights
- Ngưỡng tuyệt đối trả lời "có gì không", ngưỡng tương đối trả lời "ở đâu"; cần cả hai.
- Mọi ngưỡng chuẩn hoá theo chính ảnh (Otsu, tương đối) đều "luôn tìm thấy gì đó".
- Ngưỡng độ nhám phụ thuộc miền (đường nhựa DNIT vs đường đất extra).

## Lessons and Constraints
- Otsu làm nhiễu so sánh: viền bóng đẩy ngưỡng Otsu lên/xuống. So bước ② phải dùng ngưỡng cố định chọn trên TUNE.
- Đừng dùng F1 một mình khi bóng đè sát ổ gà (B3 "bền giả"); báo kèm % bóng bị tô nhầm.
- Precision trên tập trộn ≈ ½ tập chỉ-ảnh-có-ổ-gà; không so chéo hai loại tập.
- Bóng giả nhân luôn nhiễu với k → không tái hiện điểm gãy "bóng quá tối".
- dev chưa gán nhãn bóng (tier_1 = mặc định); extra chỉ 12/50 có mặt nạ bóng, mặt nạ thiếu.
- Dùng data/metadata_full.csv. Một lần chạy 99 ảnh × vài phương pháp ≈ 1–5 phút CPU.

## Open Questions
- Kết quả có giữ trên EVAL (bóng thật, cùng camera)? — bước tiếp theo bắt buộc (E1–E4).
- Bóng lá: sắc độ có tách được? Bóng quá tối: ε lớn hơn có đỡ?
- Đặc trưng nào khác loại σ_W vượt được trần .25?
