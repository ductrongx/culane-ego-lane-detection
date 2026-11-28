# H-R1 — Kết quả (CONFIRMATORY)

Chọn trên TUNE: rel_thr = 2.0. TEST như H-O1.

| method | trộn P | trộn F1 | có ổ gà P | có ổ gà R | có ổ gà F1 | ảnh không ổ gà sạch | median FP % mặt đường |
|---|---|---|---|---|---|---|---|
| Otsu | .069 | .120 | .136 | .444 | .208 | 0% | 8.0 |
| fixed 0.09 | .102 | .163 | .204 | .404 | .271 | 7% | 7.9 |
| **rel 2.0** | **.114** | **.182** | **.230** | .444 | **.303** | **0%** | 7.1 |

- Dự đoán 1 (precision trộn ≥ .13): **SAI** (.114, +.012 so với fixed).
- Dự đoán 2 (≥ 25% ảnh không ổ gà sạch): **SAI rõ** — 0%, còn tệ hơn fixed (7%).
- Dự đoán 3 (F1 có ổ gà ≥ .271): **ĐÚNG** — .303, tốt nhất tới giờ, recall giữ nguyên như Otsu.

## Diễn giải
- Chuẩn hoá theo hàng đúng là gỡ được hiệu ứng khoảng cách (ảnh có ổ gà: precision ↑, recall không mất).
- Nhưng mọi ngưỡng TƯƠNG ĐỐI (Otsu, rel) đều "luôn tìm thấy gì đó": mặt đường lành nào cũng có chỗ nhám gấp 2
  lần trung vị của chính nó (vết nứt, vạch, mảng vá). Chỉ ngưỡng TUYỆT ĐỐI mới có thể nói "ảnh này không có gì".
- ⇒ Hai việc khác nhau cần hai tiêu chí: (1) ảnh/vùng có bất thường không → tiêu chí tuyệt đối;
  (2) bất thường nằm ở đâu → tiêu chí tương đối. Giả thuyết kế tiếp (chưa chạy): r > 2 VÀ σ_W > ngưỡng tuyệt đối.
