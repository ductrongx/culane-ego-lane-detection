# H-M1 — Kết quả (CONFIRMATORY)

99 ảnh dev, w=31, Otsu (giữ như H2). `results/median_summary.csv`, hình `to_human/figs/hm1_tradeoff.png`.

| method | noshadow | edge4 | edge0 | dapple |  micro-F1
|---|---|---|---|---|
| P_log | **.208** | .040 | .027 | .080 |
| P_hp2 (H2) | .134 | .130 | .069 | .087 |
| P_med15 | .151 | .151 | **.173** | **.099** |
| **P_med31** | .182 | **.191** | .096 | .083 |
| P_med61 | .197 | .100 | .048 | .080 |

- Dự đoán 1 (P_med31 ≥ .15 ở edge4 & edge0): **ĐÚNG ở edge4** (.191), **SAI ở edge0** (.096).
- Dự đoán 2 (noshadow mất ≤ .02): **suýt đạt** — mất .026 (.208 → .182).
- Dự đoán 3 (dapple: lợi ít; k nhỏ tốt hơn): **ĐÚNG** — mọi phương pháp ≤ .10, FP-trong-bóng .43–.85;
  med15 > med31 > med61.

## Diễn giải
- Median đẩy đường đánh đổi ra ngoài: P_med31 (.182 / .191) tốt hơn MỌI điểm Gauss high-pass ở cả hai trục.
  Ở viền mềm 4px, P_med31 gần như bất biến với bóng (dưới bóng còn cao hơn không bóng một chút).
- Viền sắc tuyệt đối (edge0) với k=31 vẫn còn gãy; k=15 xử lý được (.173). Chưa rõ vì sao k=31 kém ở edge0 —
  nghi do góc/khúc hẹp của mảng bóng nhỏ hơn k/2. EXPLORATORY, cần xem ảnh.
- Bất thường: P_med15 ở edge0 (.173) > noshadow (.151). Chưa giải thích — có thể vì Otsu; KHÔNG diễn giải thêm khi chưa kiểm tra.
- Bóng lá lốm đốm KHÔNG được median giải quyết (đúng lý thuyết: đốm < k/2 bị coi là chi tiết) → cần hướng B (sắc độ).
