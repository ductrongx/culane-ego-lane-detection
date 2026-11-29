# S-1 — Kết quả

`results/summary.csv`, `results/per_image.csv`, `results/fig_curves.png`, `results/fig_gallery.png`.
DEV, 99 ảnh có ổ gà, 3 loại bóng × k ∈ {1, .8, .6, .4, .2}.

## Bảng chính ở k = 0.4 (bóng đậm, cùng mức với E1)

| Loại bóng | | F1 | Độ giữ F1 | Precision | Recall | % mặt đường tô nhầm trong bóng | Sai số % hư hỏng |
|---|---|---|---|---|---|---|---|
| (không bóng, k = 1) | B2 | .172 | 1 | .195 | .154 | 1.0 | 3.60 |
| | P_row | .339 | 1 | .362 | .318 | 1.1 | 3.22 |
| soft | B2 | .069 | .40 | .040 | .232 | 21.1 | 19.42 |
| | P_row | **.312** | **.92** | .333 | .294 | **1.2** | **3.42** |
| sharp | B2 | .065 | .38 | .038 | .220 | 21.5 | 19.68 |
| | P_row | **.180** | **.53** | .142 | .244 | **3.0** | **5.34** |
| dapple | B2 | .077 | .45 | .042 | .409 | 36.6 | 35.06 |
| | P_row | **.099** | .29 | .258 | .061 | **0.3** | **3.56** |

Mốc empty: sai số % hư hỏng 4.09.

## Đối chiếu dự đoán
1. B2 tụt với cả 3 loại bóng, tô nhầm trong bóng tăng mạnh: **ĐÚNG**. Tụt ngay từ k = 0.8; tô nhầm 21–37% mặt đường.
2. P_row bóng soft giữ F1 ≥ 0.8 ở k = 0.4: **ĐÚNG** (0.92).
3. P_row bóng sharp tụt nhiều hơn soft: **ĐÚNG** (0.53 so với 0.92).
4. P_row bóng dapple tụt nhiều nhất: **ĐÚNG** (0.29), **nhưng cơ chế khác dự đoán**:
   không phải do tô nhầm (chỉ 0.3%) mà do **bỏ sót** (recall .318 → .061).
5. Độ giữ F1 của P_row > B2 với soft và sharp ở k = 0.4: **ĐÚNG** (.92 so với .40; .53 so với .38).

## Diễn giải
- **Cơ chế chính được xác nhận**: B2 tô cả dải mép bóng (hình: viền đỏ dày bám theo mép bóng, đúng "Gãy 2");
  P_row gần như không tô gì trong bóng mềm. Đây là bằng chứng nhân quả cho luận điểm "đo độ nhám chịu được bóng".
- **Bóng sắc**: P_row tô nhầm thành **ô vuông nhỏ ở các góc cong của mép bóng** (median không giữ được mép cong,
  khớp kết quả H-M1 trên nhánh research). Recall vẫn giữ, precision giảm.
- **Bóng lá (dapple)**: mép bóng dày đặc làm σ_W **cả hàng** tăng → trung vị hàng m(y) tăng → ổ gà không còn
  "nhám gấp 2 lần hàng" → bỏ sót. Đây là dạng khác của lỗi ρ: ước lượng "mức nhám bình thường" bị nhiễm.
- **Sai số % hư hỏng**: P_row nằm dưới mốc empty với soft, dapple và sharp k ≥ 0.6; B2 vọt 20–35 điểm.
- **Mâu thuẫn với EVAL thật** (độ giữ F1 tier_3/tier_1: P_row 0.64 ≈ B2 0.66). Giả thuyết lúc viết: bóng thật giống
  sharp/dapple hơn soft. **Đã bị S-2 bác bỏ** (`experiments/shadow_edge_profile`): bóng thật giống soft. Mâu thuẫn còn mở;
  tier_3 chỉ có 4 ảnh.

# S-3 — Bóng lá: trộn hàng/cột (2026-11-29)

`results/dapple_mix_summary.csv`, `results/dapple_mix_per_image.csv`. 99 ảnh DEV, bóng dapple, k ∈ {1, .6, .4}.

| k = 0.4 | B2 | P_row | P_col | P_cross | P_and | P_or |
|---|---|---|---|---|---|---|
| F1 | .077 | .099 | .092 | .103 | .087 | .103 |
| Precision | .042 | .258 | .245 | .306 | **.438** | .194 |
| Recall | **.409** | .061 | .057 | .062 | .048 | .070 |
| % mặt đường tô nhầm trong bóng | 36.6 | .29 | .28 | .23 | **.11** | .46 |

Độ phồng trung vị σ_W so với không bóng (trung vị theo ảnh): k = 0.6 → hàng ×2.21, cột ×1.95; k = 0.4 → hàng **×3.55**, cột **×3.10**.

- Dự đoán 6 (trung vị hàng phồng ≥ 2 lần ở k = 0.4): **ĐÚNG** (×3.55). Cơ chế S-1 được xác nhận bằng đo trực tiếp.
- Dự đoán 7 (cột phồng gần như hàng; trộn không cứu được recall, P_and kém hơn): **ĐÚNG**. Cột ×3.10 so với hàng ×3.55;
  recall mọi cách trộn ∈ [.048, .070], P_or nhiều nhất chỉ hơn P_row .009.

Diễn giải: đốm lá tạo mép bóng dày đặc theo **mọi hướng** → σ_W của **đường lành** tăng thật (không chỉ bị nhiễm vài pixel),
nên mọi trung vị (hàng, cột, chữ thập) đều phồng. Đổi vùng lân cận không sửa được; muốn sửa phải tác động trước bước σ_W
(loại phần biến thiên do mép bóng khỏi ảnh trước khi đo độ nhám). B2 có recall cao chỉ vì tô gần hết vùng bóng (precision .042).
Ghi chú: S-2 cho thấy bóng thật kiểu đốm lá hiếm (4/22 ảnh có bóng trong EVAL/extra).
