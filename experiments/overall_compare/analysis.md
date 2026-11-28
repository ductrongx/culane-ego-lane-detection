# O-1 — Kết quả (CONFIRMATORY)

`results/summary.csv`, `results/per_image.csv`. Micro-F1 theo pixel trong mặt đường.

| Tập | B2 (độ tối) | P gốc (tài liệu) | P tối ưu |
|---|---|---|---|
| A dev trộn, không bóng (198) | .138 | .086 | **.241** |
| B bóng giả viền mềm (99) | .069 | .078 | **.312** |
| B bóng giả viền sắc (99) | .065 | .041 | **.180** |
| B bóng lá (99) | .077 | .080 | **.099** (recall .06, chỉ 50% ảnh bắt được ổ gà) |
| C extra bóng thật (50) | .163 | .287 | **.337** |
| D EVAL trộn (1055) | .035 | .014 | **.054** |
| D EVAL tier 1 (157) | .107 | .106 | **.216** |
| D EVAL tier 2 (10) | .078 | .043 | **.157** |
| D EVAL tier 3 (4) | .071 | .096 | **.139** |
| % ảnh EVAL không ổ gà để trống | **15.3%** | 0% | 4.6% |

- Dự đoán 1 (P tối ưu > P gốc về F1 trên mọi tập có bóng): **ĐÚNG** (B, C, D tier 2/3).
- Dự đoán 2 (P tối ưu > P gốc về % ảnh sạch): **ĐÚNG** (4.6% vs 0%), nhưng vẫn thua B2 (15.3%).
- Dự đoán 3 (P gốc ≥ B2 trên A): **SAI** — P gốc .086 < B2 .138. Theo đúng tài liệu (Otsu + γL=.5),
  phương pháp độ nhám còn kém baseline độ tối khi không có bóng.
- Dự đoán 4 (mọi F1 trên EVAL < .15): **SAI một phần** — EVAL tier 1 P tối ưu đạt .216.
  Bản thử 4 ảnh/tier (.055) không đại diện.

## Diễn giải
- Tối ưu nâng F1 gấp ~2.8 lần so với tài liệu trên dev, ~4 lần trên EVAL trộn, ~2–4 lần dưới bóng.
- EVAL trộn vẫn chỉ .054: 884 ảnh không ổ gà, 95% vẫn bị tô ít nhất một vùng → FP dồn lại áp đảo.
  Nút thắt là tô nhầm trên ảnh không có ổ gà, không còn là bóng.
- Bóng lá: P tối ưu "bền" chỉ vì tô rất ít (recall .06); không giải quyết.
