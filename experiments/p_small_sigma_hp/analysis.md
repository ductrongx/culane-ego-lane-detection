# H2 — Kết quả (CONFIRMATORY)

99 ảnh dev, w=31, γL=0, γH=1. `results/h2_summary.csv`.

| method | noshadow | edge4 (k=.4) | edge0 (k=.4) |  micro-F1
|---|---|---|---|
| P_log | **.208** | .040 | .027 |
| P_hp16 | .190 | .074 | .043 |
| P_hp8 | .173 | .095 | .047 |
| P_hp4 | .151 | .122 | .058 |
| P_hp2 | .134 | **.130** | **.069** |

- Dự đoán 1 (F1 dưới bóng tăng khi σ giảm, σ=2–4 ≥ .12 ở edge4): **ĐÚNG**. P_hp2 gần như bất biến ở edge4
  (.134 → .130); recall dưới bóng hồi phục hoàn toàn (.543 → .525).
- Dự đoán 2 (noshadow mất ≤ .03): **SAI** — σ=4 mất .057, σ=2 mất .074.
- Dự đoán 3 (σ nhỏ làm giảm precision noshadow): **ĐÚNG** (.136 → .076).
- Mép sắc tuyệt đối (edge0) vẫn làm mất ~½ F1 kể cả với σ=2.

## Diễn giải
σ của bộ lọc là một **núm đánh đổi giữa độ bền với bóng và độ chính xác khi không bóng**:
σ nhỏ loại luôn kết cấu tần số thấp của ổ gà (lòng ổ gà, vùng sụt) → precision giảm khi không bóng;
σ lớn để mép bóng lọt vào σ_W. Không có σ nào thắng ở cả hai điều kiện ⇒ cần cơ chế triệt mép
KHÔNG dựa trên tần số (ví dụ: dựa trên hướng/độ dài/độ trơn của mép, hoặc sắc độ).
Precision là nút thắt ở mọi điều kiện (≤ .14) — giới hạn chung của đặc trưng "độ nhám" trên dataset này.
