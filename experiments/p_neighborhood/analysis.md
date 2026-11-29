# P-N — Kết quả

`results/summary.csv`, `results/recall_by_size.csv`, `results/per_image.csv`, `results/fig_gallery.png`.
DEV: 393 ảnh có ổ gà + 200 ảnh không ổ gà (seed 0), cùng tập với B2-T.

## Bảng tổng

| Phương pháp | P | R | F1 | IoU | Sai số % hư hỏng | % ảnh không ổ gà để trống | % mặt đường tô nhầm (ảnh không ổ gà) |
|---|---|---|---|---|---|---|---|
| Dự đoán rỗng | — | 0 | 0 | 0 | 3.54 | 100 | 0 |
| B2 (75, 5) | .194 | .170 | .181 | .099 | 3.22 | 9.0 | 1.86 |
| **P_row** | .376 | **.350** | **.363** | **.222** | 2.89 | 5.5 | 3.27 |
| P_sq75 | .358 | .077 | .127 | .068 | 3.10 | **25.0** | **0.54** |
| P_sq151 | **.418** | .230 | .296 | .174 | **2.70** | 12.5 | 1.45 |
| P_sq301 | .391 | .321 | .353 | .214 | 2.75 | 5.5 | 2.50 |

## Recall theo kích thước ổ gà (tam phân vị tổng pixel ổ gà mỗi ảnh)

| Nhóm | B2 | P_row | P_sq75 | P_sq151 | P_sq301 |
|---|---|---|---|---|---|
| nhỏ | .218 | .759 | .433 | .665 | .762 |
| vừa | .199 | .632 | .196 | .474 | .576 |
| lớn | .164 | .303 | .051 | .186 | .276 |

## Đối chiếu dự đoán
1. P_sq75 mất recall với ổ gà lớn: **ĐÚNG**. Recall nhóm lớn .051 (P_row .303); toàn bộ .077.
2. b càng lớn càng gần P_row: **ĐÚNG**. F1 .127 → .296 → .353 (P_row .363).
3. Không ô vuông nào thắng P_row quá 0.01 F1: **ĐÚNG**. Tốt nhất P_sq301 kém .010.
4. Mọi biến thể P có F1 > B2: **SAI một phần**. P_sq75 (.127) thua B2 (.181); các biến thể khác thắng.

## Diễn giải
- **P_row gấp đôi B2 về F1** (.363 so với .181) trên DEV không bóng, nhờ recall (.350 so với .170).
- **Lỗi ρ được xác nhận bằng số**: ô nhỏ làm ổ gà tự triệt tiêu, nặng nhất ở ổ gà lớn.
- **Đánh đổi của ô vuông**: ô vừa (151) cho precision và sai số % hư hỏng tốt nhất, nhiều ảnh sạch hơn,
  nhưng mất recall. Hàng ngang cho recall cao nhất nhưng tô nhầm nhiều nhất trên ảnh không ổ gà (3.27%, kém cả B2).
- **Ổ gà lớn vẫn khó với mọi cách** (recall ≤ .30): hình cho thấy chỉ phần viền và chỗ lởm chởm được tô,
  lòng ổ gà lớn khá phẳng nên σ_W thấp.
- **Bóng có mặt trong DEV dù DEV ghi tier_1**: hình hàng 1 (B2 tô cả dải bóng) và hàng 6
  (P_row tô 21% mặt đường ở vùng bóng cây trên ảnh không ổ gà). P_row chưa xử lý được bóng cây đốm.

## Bổ sung: P_col — trung vị theo cột (chạy lại cùng tập, 2026-11-29)

| Phương pháp | P | R | F1 | P nửa trên (xa) | R nửa trên (xa) | P nửa dưới (gần) | R nửa dưới (gần) | % ảnh sạch | % tô nhầm ảnh sạch |
|---|---|---|---|---|---|---|---|---|---|
| B2 | .194 | .170 | .181 | .145 | .185 | .230 | .163 | 9.0 | 1.86 |
| **P_row** | **.376** | **.350** | **.363** | .357 | **.400** | .387 | **.329** | 5.5 | 3.27 |
| P_col | .317 | .266 | .289 | .295 | .289 | .329 | .256 | 7.5 | 2.67 |

Recall theo cỡ ổ gà (nhỏ / vừa / lớn): P_row .759 / .632 / .303; P_col .678 / .526 / .221.

- Dự đoán 5 (F1 P_col < P_row): **ĐÚNG** (.289 so với .363, kém .074).
- Dự đoán 6 (P_col kém precision ở nửa gần và kém recall ở nửa xa): **ĐÚNG về số**, nhưng P_col kém ở **cả hai nửa**
  về cả precision lẫn recall. Khoảng cách recall ở nửa xa (−.111) lớn hơn nửa gần (−.073), khớp hướng phối cảnh;
  khoảng cách precision gần như bằng nhau hai nửa (−.062 / −.058) → bằng chứng riêng cho phối cảnh còn yếu.
- Dự đoán 7 (P_col > B2): **ĐÚNG** (.289 so với .181).
- P_col tô nhầm ít hơn P_row trên ảnh không ổ gà (2.67% so với 3.27%), chênh nhỏ.

Kết luận: chuẩn hoá theo hàng tốt hơn theo cột rõ rệt (+.074 F1); lợi thế lớn nhất ở recall vùng xa camera.

## Bổ sung 2: trộn hàng và cột (chạy lại cùng tập, 2026-11-29)

| Phương pháp | P | R | F1 | Sai số % hư hỏng | % ảnh sạch | % tô nhầm ảnh sạch | R nửa xa | R nửa gần |
|---|---|---|---|---|---|---|---|---|
| P_row | .376 | .350 | **.363** | 2.89 | 5.5 | 3.27 | .400 | .329 |
| P_col | .317 | .266 | .289 | 3.09 | 7.5 | 2.67 | .289 | .256 |
| P_cross (hàng ∪ cột) | .375 | .323 | .347 | 2.86 | 5.0 | 2.93 | .349 | .312 |
| P_and (hàng VÀ cột) | **.423** | .230 | .298 | **2.76** | **12.0** | **1.40** | .265 | .215 |
| P_or (hàng HOẶC cột) | .315 | **.386** | .347 | 3.35 | 4.5 | 4.53 | .424 | .370 |

- Dự đoán 8 (F1 P_cross nằm giữa P_col và P_row): **ĐÚNG** (.289 < .347 < .363). Recall nửa xa tụt (.400 → .349): phần cột mang lệch phối cảnh vào.
- Dự đoán 9 (P_and precision cao hơn, recall thấp hơn, ít tô nhầm hơn, F1 ≤ P_row): **ĐÚNG** cả 4 vế. Tô nhầm trên ảnh sạch giảm 3.27 → 1.40%.
- Dự đoán 10 (P_or recall cao hơn, precision thấp hơn, F1 ≤ P_row): **ĐÚNG**.

Kết luận: không cách trộn nào thắng P_row về F1. Trộn chỉ dịch điểm trên đường đánh đổi precision–recall:
P_and ≈ P_sq151 (ít tô nhầm, mất recall), P_or tăng recall nhưng tô nhầm nhiều nhất. P_cross là thoả hiệp nhẹ
(−.016 F1, tô nhầm ảnh sạch −0.34 điểm). Lợi ích kỳ vọng của cột (chống bóng/vật nằm ngang) chưa đo — cần bóng dapple.
