# H-X1 — Kiểm tra trên bóng THẬT (split extra, 12 ảnh có mặt nạ bóng vẽ tay)

**Khoá:** 2026-11-28, trước khi chạy.

## Dữ liệu
extra có mặt nạ bóng: tier_3 = 5, tier_2 = 3, tier_1 = 4 (tham chiếu). Nguồn KRM (640²), TSU (400²), G7 (1920×1080).
⚠️ Nhiễu: camera/độ phân giải khác DNIT; ngưỡng (chọn trên DNIT dev) và w=31, k=15 tính theo pixel có thể không chuyển được.

## Phương pháp (tham số khoá từ H-M2, KHÔNG chỉnh trên extra)
log (σ_W > .09), hp2 (> .06), med15 (> .08), med31 (> .09) + baseline B2.

## Dự đoán
1. Trên tier_2+3: tỉ lệ bóng bị tô nhầm của med15 < log (như bóng giả: .03 vs .48 ở edge4).
2. Trên tier_2+3: F1 med15 ≥ F1 log.
3. Nếu mọi phương pháp ~0 kể cả tier_1 ⇒ lỗi chuyển camera/độ phân giải, không kết luận được về bóng.
n rất nhỏ (8 ảnh có bóng) — chỉ là kiểm tra hướng, không phải số liệu chính thức.
