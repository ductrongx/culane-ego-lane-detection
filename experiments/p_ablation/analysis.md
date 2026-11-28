# H1 — Kết quả (CONFIRMATORY theo protocol.md)

Dữ liệu: 99 ảnh dev tier_1 + bóng nhân tạo đè lên ổ gà (cover 0.3 ∪ ổ gà nới 20px, edge_sigma=4).
File: `results/e4_synthetic_summary.csv`, `results/e4_synthetic_per_image.csv`.

| k | B2 | B3 | P_none | P_log | P_homo |  (micro-F1)
|---|---|---|---|---|---|
| 1.0 | .172 | .122 | .205 | .208 | .206 |
| 0.8 | .091 | .167 | .109 | .138 | .152 |
| 0.6 | .072 | .172 | .039 | .078 | .093 |
| 0.4 | .069 | .171 | .005 | .040 | .049 |
| 0.2 | .067 | .177 | .002 | .020 | .024 |

- Dự đoán 1 (P_none sụp vì σ_W ∝ k): **ĐÚNG** — recall .40 → .007.
- Dự đoán 2 (P_log/P_homo phẳng tới k≈0.3): **SAI** — chỉ chậm hơn P_none, vẫn mất ~55% F1 ở k=0.6.
  Log có giúp (k=0.4: .040 vs .005) nhưng không bất biến.
- P_homo ≈ P_log (+0.01): bước lọc đồng hình gần như không thêm gì so với chỉ lấy log.
- B3 "bền" là ẢO: recall .95 nhưng 87% FP nằm trong bóng — nó tô cả mảng bóng, và vì bóng
  bao quanh ổ gà nên vẫn được điểm F1. → Thiết kế bóng đè sát ổ gà thưởng cho "phát hiện bóng". Cần
  báo cáo kèm shadow_fp_rate, không dùng F1 một mình.

## Cơ chế nghi ngờ (cần test — H1.1)
Trong miền log, MÉP bóng là bước nhảy cao ln(1/k) (k=0.4 → 0.92, lớn hơn nhiều so với độ nhám
mặt đường). σ_W trong cửa sổ 31px chứa mép bóng bị thổi phồng ⇒ Otsu chọn ngưỡng theo mép bóng
⇒ ổ gà thật rơi xuống lớp "mịn" (recall giảm), FP trong bóng tăng (0.11 → 0.37). Khớp điểm gãy #1
trong TOPIC §9.3, nhưng xảy ra sớm hơn nhiều so với dự đoán.
