# H-L1 — Loại vạch sơn/mép lề bằng Hough trước khi phân đoạn

**Khoá:** 2026-11-28, trước khi đo (đã chỉ xem trực quan mặt nạ Hough trên 6 ảnh dev để kiểm tra).
Ý tưởng của người dùng: vạch kẻ đường bị tô nhầm → loại chúng trước.

## Thiết kế
99 ảnh dev tier_1 (mỗi ảnh thứ 4), KHÔNG bóng nhân tạo. Hough mặc định: Canny 50/150, thr 60,
min_len 80, gap 10, dày 15 px. So: B2 vs B2+Hough; P_log vs P_log+Hough (w=31).

## Dự đoán
1. Precision tăng ở cả hai (vạch là nguồn FP).
2. Recall giảm ≤ 0.02 (Hough che ≤1% GT trong 6 ảnh đã xem).
3. P_log được lợi nhiều hơn B2: với P, vạch còn làm lệch ngưỡng Otsu trên σ_W.
