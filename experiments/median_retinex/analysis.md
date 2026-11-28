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

## Chẩn đoán edge0 (EXPLORATORY) — `code/diagnose_edge0.py`, `code/plot_edge0_cases.py`, `to_human/figs/hm1_edge0_cases.png`

| k_med | cond | ngưỡng Otsu hiệu dụng (σ_W) | % FP nằm trong dải ±15px quanh viền bóng (dải = 34% mặt đường) |
|---|---|---|---|
| 31 | noshadow | .059 | 34% |
| 31 | edge4 | .070 | 71% |
| 31 | edge0 | **.109** | **92%** |
| 15 | noshadow | .043 | 34% |
| 15 | edge4 | .045 | 41% |
| 15 | edge0 | .062 | 70% |

1. Median KHÔNG giữ được viền sắc ở chỗ CONG và đốm bóng nhỏ hơn k/2 (median vuông bo tròn góc) → phần dư
   là một đường mảnh bám theo viền → σ_W thành dải sáng. Viền mềm thì sai lệch ở góc nhỏ (ramp) nên ít hại.
2. Dải viền đó đẩy ngưỡng Otsu lên: med31 edge0 → .109 > σ_W ổ gà (~.10) → ổ gà bị bỏ sót (TP 678k → 305k).
3. "Điểm lạ" med15 edge0 > noshadow là ẢO do Otsu: ngưỡng không bóng của med15 quá thấp (.043, tô cả mảng
   đường lành — ca idx 44 F1 .03); viền bóng vô tình đẩy ngưỡng lên (.062) → FP giảm một nửa → F1 tăng. Không phải bền hơn.

⇒ Bài học phương pháp: khi so các bước khử chiếu sáng mà vẫn dùng Otsu, kết quả bị trộn với hành vi của ngưỡng.
Muốn cô lập bước ②, phải dùng ngưỡng cố định/tương đối đã chọn trên TUNE.
