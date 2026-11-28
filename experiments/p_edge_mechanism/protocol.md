# H1.1 — P_log gãy do MÉP bóng, không do độ tối

**Khoá:** 2026-11-28, trước khi chạy.

## Giả thuyết
Ở H1, σ_W(ln I) tụt vì mép bóng (bước nhảy ln(1/k)) chiếm ngưỡng Otsu, không phải vì ảnh tối đi.

## Thiết kế (99 ảnh dev tier_1, k=0.4 cố định, w=31)
- A "uniform": làm tối TOÀN mặt đường với k (không có mép).
- B "edge_sigma" ∈ {0, 4, 16, 48}: bóng như H1, chỉ đổi độ mềm mép.
Phương pháp: P_none, P_log, P_homo.

## Dự đoán
1. A: P_log ≈ P_homo ≈ F1 lúc k=1 (≈0.21, giảm ≤ 0.02 do lượng tử hoá); P_none sụp (≈0).
2. B: F1 của P_log tăng đơn điệu khi edge_sigma tăng; P_none ≈ 0 ở mọi edge_sigma.
Nếu A cũng sụp với P_log ⇒ cơ chế là lượng tử hoá/nhiễu ở I thấp, không phải mép.
