# H-X1 — Kết quả (CONFIRMATORY về hướng; n rất nhỏ)

Ảnh: `to_human/figs/hx1_real_shadow.png`. Tham số khoá từ H-M2, không chỉnh trên extra.

| method | tier_2+3 F1 | P | R | bóng bị tô nhầm | tier_1 F1 |
|---|---|---|---|---|---|
| B2 | .119 | .077 | .260 | .354 | .142 |
| log | .179 | .099 | .938 | .637 | .125 |
| hp2 | **.309** | **.189** | .845 | **.297** | .184 |
| med15 | .264 | .155 | .897 | .396 | .150 |
| med31 | .238 | .137 | .908 | .453 | .137 |

- Dự đoán 1 (med15 tô nhầm bóng ít hơn log): **ĐÚNG** (.396 vs .637).
- Dự đoán 2 (F1 med15 ≥ log): **ĐÚNG** (.264 vs .179; 7/8 ảnh med15 ≥ log... trừ img0021).
- Dự đoán 3 (mọi phương pháp ~0): **KHÔNG xảy ra** — ổ gà được tìm thấy (recall ~.9).
- EXPLORATORY: hp2 (Gauss σ=2) tốt nhất trên bóng thật, khác với bóng giả (nơi med15 trội hơn).

## Diễn giải (từ ảnh)
1. **Lệch miền chiếm ưu thế**: ảnh extra (đặc biệt KRM) là đường đất/đá chụp cận, mặt đường nhám khắp nơi →
   ngưỡng tuyệt đối chọn trên đường nhựa DNIT tô đỏ gần hết ảnh (recall ~.9, precision ≤ .19).
   ⇒ Không dùng được extra để so sánh định lượng các bước khử bóng.
2. **Mặt nạ bóng vẽ tay không đầy đủ** (vd TSU33, img0045 có nhiều bóng lá chưa được vẽ) → "tỉ lệ bóng bị tô nhầm" không đáng tin.
3. Định tính vẫn khớp cơ chế: med15 gỡ được dải bóng thân cây (TSU33: .16 → .38; img0029); bóng lá lốm đốm (img0045, 0080)
   vẫn bị tô — đúng điểm gãy đã dự đoán.
4. img0021: bên trong bóng rất tối bị tô nhầm với cả log và med15 → có thể là điểm gãy #3 (nhiễu cảm biến ở bóng quá tối). Chưa kiểm chứng.

⇒ Kết luận: hướng đúng nhưng chưa có số liệu sạch trên bóng thật CÙNG camera. Cần bóng thật trên DNIT
(eval tier_2/3 khi chấm cuối, hoặc gán nhãn bóng cho dev).
