# Thí nghiệm E3 — Ablation bước ② (khử chiếu sáng) của P_row

Script: [`experiments/e3_ablation.py`](../experiments/e3_ablation.py) · Đầu ra: `experiments/outputs/e3/` (không đưa lên git; 4 hình chép sang `report/figures/`) · Định nghĩa metric: [`METRICS.md`](./METRICS.md)

## Tóm tắt

![E3 — có / không có bước ②](../report/figures/fig1_e3_summary.png)

*`report/figures/fig1_e3_summary.png` — (a) F1 trên cùng 59 ảnh khi thêm bóng nhân tạo; (b) tô nhầm nằm trong hay ngoài bóng; (c, d) bóng thật EVAL tier_2.*

**A. Bóng thật, EVAL tier_2 (10 ảnh)**

| | B2 | Có ② (P_row) | Không ② |
|---|---|---|---|
| F1 | .078 | **.157** | .128 |
| % mặt đường tô nhầm trong bóng | 8.05 | **1.83** | 3.78 |
| Sai số % hư hỏng | 9.40 | **4.45** | 8.92 |

**B. Bóng nhân tạo k = 0.4 trên cùng 59 ảnh EVAL (ảnh, nhãn, tham số giữ nguyên, chỉ thêm bóng) — F1**

| | Không bóng | Bóng mép mềm | Bóng mép sắc |
|---|---|---|---|
| B2 | .169 | .045 (giữ 27%) | .043 (giữ 26%) |
| **Có ② (P_row)** | .217 | **.210 (giữ 97%)** | **.152 (giữ 70%)** |
| Không ② | .204 | .038 (giữ 18%) | .039 (giữ 19%) |

- **Không có bóng:** bỏ ② chỉ mất 6–14% F1.
- **Có bóng:** bỏ ② thì P tụt ngang hoặc thấp hơn B2.
- **Vì sao:** không có ②, P tô nhầm một vòng ôm hai phía mép bóng (hình b: phần gạch chéo ngoài bóng 14.5% mặt đường, so với 1.0% của B2 và 5.1% của P_row).
- **Kết luận:** đúng dự đoán trên bóng có kiểm soát; đúng một phần trên bóng thật; tier_3 (4 ảnh) không đủ để kết luận.

## 1. Câu hỏi

`TOPIC.md` §10: gỡ bước ② (khử chiếu sáng), giữ nguyên phần còn lại → ở điều kiện có bóng, kết quả phải tụt về gần baseline.

## 2. Thiết lập

| | Bước ② | Các bước còn lại |
|---|---|---|
| **B2** (mốc) | — | `adaptive_local(block 75, offset 5)` |
| **P_row** — CÓ ② | `ln(I+1) − ln(median₁₅(I)+1)` | ① Gauss 3 · ③ σ_W ô 31 · ④ σ_W/m(y) > 2 VÀ σ_W > 0.05 · ⑤ mở 7, đóng 7, bỏ < 300 px |
| **P-②** — KHÔNG ② | `ln(I+1)` (bỏ trừ nền median) | giống hệt P_row |
| P-②-ln (tham khảo) | `I` (bỏ cả ln) | giống hệt; vế σ_W > 0.05 khi đó luôn đúng |

- Tham số khoá từ DEV, không chỉnh trên EVAL. P-② giữ ln vì bỏ ln thì σ_W đổi thang đo và ngưỡng 0.05 mất nghĩa.
- Kiểm tra: `p_row` và bản dùng cho ablation (`texture_segment(illum="median")`) cho mask trùng 100% → P-② khác P_row **đúng một bước**.
- **A — bóng thật:** EVAL có ổ gà, 171 ảnh theo tier bóng vẽ tay (tier_1: 157, tier_2: 10, tier_3: 4). Số của B2 trùng E1 → cùng pipeline đánh giá.
- **B — bóng nhân tạo:** 59 ảnh EVAL tier_1 có ổ gà tối rõ (darkness ≤ 0.9); cùng ảnh ở 3 điều kiện: không bóng / bóng mép mềm (σ = 4 px) / bóng mép sắc. Bóng đè ổ gà và ~30% mặt đường, độ sáng trong bóng còn k = 0.4, seed cố định. Ảnh, nhãn, tham số giữ nguyên → khác biệt chỉ do bóng. Chạy cả B2, có ②, không ② và P-②-ln.

## 3. Kết quả A — bóng thật (EVAL)

| Phương pháp | Tier | n | Precision | Recall | **F1** | IoU | Obj-P | Obj-R | Sai số % hư hỏng | **% đường tô nhầm trong bóng** |
|---|---|---|---|---|---|---|---|---|---|---|
| B2 | 1 | 157 | .083 | .151 | .107 | .057 | .035 | .146 | 2.54 | 0.07 |
| B2 | 2 | 10 | .043 | .369 | .078 | .040 | .018 | .158 | 9.40 | 8.05 |
| B2 | 3 | 4 | .042 | .223 | .071 | .037 | .000 | .000 | 19.88 | 14.76 |
| **P_row (có ②)** | 1 | 157 | .139 | .490 | **.216** | .121 | .035 | .102 | 4.68 | 0.02 |
| **P_row (có ②)** | 2 | 10 | .096 | .436 | **.157** | .085 | .000 | .000 | 4.45 | **1.83** |
| **P_row (có ②)** | 3 | 4 | .089 | .325 | .139 | .075 | .000 | .000 | 10.12 | 5.59 |
| **P-② (không ②)** | 1 | 157 | .111 | .542 | .185 | .102 | .040 | .137 | 6.45 | 0.03 |
| **P-② (không ②)** | 2 | 10 | .072 | .581 | .128 | .069 | .012 | .053 | 8.92 | 3.78 |
| **P-② (không ②)** | 3 | 4 | .122 | .525 | .198 | .110 | .028 | .111 | 12.49 | 6.97 |
| P-②-ln | 1 | 157 | .105 | .466 | .171 | .094 | .044 | .143 | 5.90 | 0.02 |
| P-②-ln | 2 | 10 | .075 | .516 | .131 | .070 | .000 | .000 | 7.41 | 2.76 |
| P-②-ln | 3 | 4 | .115 | .352 | .173 | .095 | .000 | .000 | 7.91 | 3.82 |

Theo từng ảnh (F1): có ② thắng không ② ở **8/10** ảnh tier_2 và **3/4** ảnh tier_3.

![Ví dụ bóng thật](../report/figures/fig2_e3a_examples.png)

*`fig2_e3a_examples.png` — 6 ảnh chọn theo tier/độ bóng, không theo kết quả.*

![Ảnh trung gian có / không có bước ②](../report/figures/fig3_e3a_intermediate.png)

*`fig3_e3a_intermediate.png` — đầu ra bước ② và bản đồ σ_W, có vs không ②, ảnh tier_3 bóng 28%.*

## 4. Kết quả B — bóng nhân tạo, cùng 59 ảnh

| Phương pháp | Điều kiện | Precision | Recall | **F1** | IoU | Sai số % hư hỏng | **% đường tô nhầm trong bóng** | **F1 giữ được** |
|---|---|---|---|---|---|---|---|---|
| B2 | không bóng | .125 | .261 | .169 | .092 | 2.21 | 0.06 | 1.00 |
| B2 | mép mềm | .024 | .402 | .045 | .023 | 21.75 | 21.37 | 0.27 |
| B2 | mép sắc | .023 | .391 | .043 | .022 | 21.93 | 21.75 | 0.26 |
| **P_row (có ②)** | không bóng | .129 | .683 | **.217** | .122 | 6.18 | 0.01 | 1.00 |
| **P_row (có ②)** | mép mềm | .124 | .664 | **.210** | .117 | 6.22 | **2.37** | **0.97** |
| **P_row (có ②)** | mép sắc | .087 | .620 | **.152** | .082 | 8.54 | **3.85** | **0.70** |
| **P-② (không ②)** | không bóng | .117 | .799 | .204 | .114 | 8.03 | 0.02 | 1.00 |
| **P-② (không ②)** | mép mềm | .020 | .394 | .038 | .019 | 26.04 | 13.84 | 0.18 |
| **P-② (không ②)** | mép sắc | .020 | .420 | .039 | .020 | 27.16 | 13.42 | 0.19 |
| P-②-ln | không bóng | .115 | .685 | .198 | .110 | 6.88 | 0.01 | 1.00 |
| P-②-ln | mép mềm | .003 | .056 | .006 | .003 | 23.76 | 11.42 | 0.03 |
| P-②-ln | mép sắc | .003 | .057 | .006 | .003 | 25.22 | 11.82 | 0.03 |

![Cùng ảnh, không bóng vs bóng nhân tạo](../report/figures/fig4_e3b_examples.png)

*`fig4_e3b_examples.png` — 2 ảnh chọn theo diện tích ổ gà, mỗi ảnh không bóng / mép sắc.*

## 5. Nhận xét

1. **Không có bóng, bỏ ② mất ít.** F1 giảm 6% ở phần B (.217 → .204) và 14% ở tier_1 phần A (.216 → .185); sai số % hư hỏng tăng (A tier_1: 4.68 → 6.45; B: 6.18 → 8.03). So với mức mất ~80% F1 khi có bóng (nhận xét 2), đóng góp của ② khi không có bóng nhỏ hơn nhiều.
2. **Có bóng nhân tạo, bỏ ② thì P tụt ngang hoặc thấp hơn B2.** F1 không ② .038–.039 so với B2 .043–.045; F1 giữ được chỉ 18–19% (B2: 26–27%). Có ② giữ 97% (mép mềm) và 70% (mép sắc). Sai số % hư hỏng của P-② (26–27 điểm %) còn **cao hơn** B2 (22). Bỏ hẳn ln + median (P-②-ln) còn sụp mạnh hơn: F1 .006, giữ 3% → dù hiểu "bước ②" là chỉ median hay cả ln + median, kết luận như nhau.
3. **Cơ chế (fig3, fig5):** không có ②, bậc sáng–tối ở mép bóng nằm gọn trong ô đo 31×31 nên σ_W vọt lên → P-② tô một **vòng ôm hai phía mép bóng** (đỏ phía trong, vàng phía ngoài). Vì vậy tô nhầm *trong* bóng của P-② (13–14% mặt đường) thấp hơn B2 (21–22%), nhưng tô nhầm *ngoài* bóng là 13–15% (B2: ~1%, P_row: 4–5%), nên tổng tô nhầm của P-② (27–28%) còn cao hơn B2 (23%). Có ②, median giữ nguyên bậc thang ở mép nên phần dư ≈ 0, vòng tô nhầm gần như biến mất; ổ gà (chi tiết nhỏ hơn 15 px) vẫn còn lại sau khi trừ nền.
4. **Bóng thật (A) cùng chiều nhưng yếu hơn.** Tier_2: bỏ ② làm tô nhầm trong bóng tăng 1.83 → 3.78 và sai số % hư hỏng tăng 4.45 → 8.92 (gần B2 9.40); F1 giảm .157 → .128 nhưng vẫn trên B2 (.078). Lý do **không phải** bóng thật nhạt hơn: tỉ số độ sáng trong/ngoài bóng (`TOPIC.md` §3.4) đo được có trung vị 0.45 (tier_2, khoảng 0.34–0.54) và 0.44 (tier_3), gần bằng k = 0.4. Khác biệt đo được là diện tích và vị trí: bóng thật tier_2 phủ 5–21% mặt đường và theo định nghĩa không chạm ổ gà, còn bóng nhân tạo phủ ≥ 30% và luôn đè ổ gà (giả thuyết, chưa tách riêng từng yếu tố).
5. **Tier_3 (4 ảnh) không dùng làm căn cứ.** Micro F1 không ② (.198) > có ② (.139) chủ yếu do 1 ảnh ổ gà rất lớn (`1025778_..._08630`, 53 471 px); xét từng ảnh, có ② thắng 3/4 nhưng chênh nhỏ. Tô nhầm trong bóng vẫn đúng thứ tự: có ② 5.59 < không ② 6.97 < B2 14.76. Biến thể bỏ cả ln ở tier_3 tô nhầm trong bóng ít hơn cả P_row (3.82) — vì không có ln, σ_W trong bóng bị thu nhỏ theo k nên bóng trông "mịn", đổi lại recall thấp hơn (.352 so với .525 của P-②).
6. **Mức đối tượng gần 0 với mọi phương pháp khi có bóng** (tier_2–3: 28 ổ gà thật, số khớp box IoU ≥ 0.5: B2 3, P-② 2, P_row 0) → không đủ để xếp hạng; chỉ dùng metric mức pixel cho kết luận.

## 6. Kết luận

Bước ② (trừ nền median trong miền log) **là bước giúp P chống bóng**. Trên cùng 59 ảnh có bóng nhân tạo, bỏ bước ② thì P tụt ngang hoặc thấp hơn baseline B2 (F1 ≈ .04 so với B2 ≈ .044; bỏ cả ln: .006), còn P đầy đủ giữ 70–97% F1; khi không có bóng, bỏ ② chỉ mất 6–14% F1. Trên bóng thật, xu hướng cùng chiều (tier_2: tô nhầm trong bóng và sai số % hư hỏng tăng ~2 lần khi bỏ ②), nhưng P bỏ ② chưa tụt hẳn về B2; tier_3 quá ít ảnh để kết luận. **Dự đoán của E3 đúng trên bóng có kiểm soát, đúng một phần trên bóng thật.**

## 7. Hạn chế

- Tier_2/3 bóng thật chỉ 10 / 4 ảnh; phần B bù bằng bóng nhân tạo nhưng chỉ ở k = 0.4 (nhiều mức k là phạm vi E4).
- Tham số P theo cấu hình hiện tại; khi E2 chốt cấu hình mới, sửa `P_PARAMS` trong script và chạy lại.
- Chạy script cần `data/metadata.csv` có cột `shadow_tier` (hoặc truyền `--metadata`).
