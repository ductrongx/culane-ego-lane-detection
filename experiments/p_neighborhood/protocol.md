# P-N — Vùng lân cận cho ngưỡng tương đối của P: hàng ngang vs ô vuông

**Khoá:** 2026-11-29, trước khi chạy.

## Câu hỏi
P_toiuu chuẩn hoá σ_W theo trung vị của **hàng** (row_relative). Nếu thay bằng trung vị của **ô vuông b×b**
(đúng ý tưởng ngưỡng cục bộ của B2, áp lên σ_W) thì tốt hơn hay kém hơn?

## Cấu hình (mọi thứ khác giữ nguyên)
| Tên | Luật |
|---|---|
| empty | không tô gì |
| B2 | adaptive_local(b = 75, c = 5) — baseline, theo độ tối |
| P_row | median k = 15 → σ_W(w = 31) → σ_W / median_hàng > 2 VÀ σ_W > 0.05 (= P_toiuu) |
| P_sq75 / P_sq151 / P_sq301 | như P_row nhưng σ_W / median_ô(b×b) > 2 VÀ σ_W > 0.05 |

Hậu xử lý chung: mở 7, đóng 7, bỏ vùng < 300 px.

## Dữ liệu và metric
Giống B2-T: DEV, 393 ảnh có ổ gà + 200 ảnh không ổ gà (seed 0), không bóng. Không chạm EVAL.
Micro P/R/F1/IoU, sai số % hư hỏng (ảnh có ổ gà); % ảnh sạch, % mặt đường tô nhầm (ảnh không ổ gà).
Kèm hình so sánh trực quan trên vài ảnh.

## Dự đoán
1. P_sq75 mất recall với ổ gà lớn (vùng nhám của ổ gà lớn hơn ô → lỗi ρ): recall P_sq75 < P_row.
2. b càng lớn, kết quả ô vuông càng gần P_row.
3. Không cấu hình ô vuông nào thắng P_row quá 0.01 F1.
4. Mọi biến thể P có F1 > B2 (75, 5) khi không có bóng.

## Bổ sung (2026-11-29, trước khi chạy): P_col — trung vị theo cột
| P_col | như P_row nhưng σ_W / median_cột > 2 VÀ σ_W > 0.05 |

Dự đoán:
5. F1 của P_col thấp hơn P_row (cột trộn xa/gần → không khử phối cảnh; vạch sơn, vệt bánh xe chạy dọc cột).
6. So với P_row: P_col có precision nửa dưới ảnh (gần camera) thấp hơn và recall nửa trên ảnh (xa camera) thấp hơn.
7. P_col vẫn có F1 cao hơn B2.

## Bổ sung 2 (2026-11-29, trước khi chạy): trộn hàng và cột
| P_cross | σ_W / median(hàng ∪ cột qua x) > 2 VÀ σ_W > 0.05 (vùng lân cận chữ thập) |
| P_and | (σ_W / m_hàng > 2) VÀ (σ_W / m_cột > 2) VÀ σ_W > 0.05 |
| P_or | (σ_W / m_hàng > 2 HOẶC σ_W / m_cột > 2) VÀ σ_W > 0.05 |

Dự đoán:
8. F1 P_cross nằm giữa P_col và P_row (phần cột mang lệch phối cảnh vào).
9. P_and: precision ≥ P_row, recall < P_row, tô nhầm trên ảnh không ổ gà ít hơn P_row; F1 ≤ P_row.
10. P_or: recall ≥ P_row, precision < P_row; F1 ≤ P_row.
