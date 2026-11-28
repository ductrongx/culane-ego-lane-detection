# H-O1 — Precision thấp vì Otsu bị ép chia đôi mọi ảnh

**Khoá:** 2026-11-28, trước khi chạy.

## Giả thuyết
Otsu luôn tô ~một phần mặt đường kể cả khi không có ổ gà / khi histogram σ_W chỉ có 1 nhóm
⇒ FP cao. Thay bằng (A) ngưỡng tuyệt đối trên σ_W(ln I), hoặc (B) Otsu + cổng η (η < min_eta ⇒ không tô)
sẽ làm precision tăng.

## Thiết kế (P_log, w=31, không bóng)
- TUNE (chọn tham số): dev có ổ gà i%4==2 + dev không ổ gà j%8==2.
- TEST (chấm): dev có ổ gà i%4==0 (99 ảnh như các lần trước) + dev không ổ gà j%8==0.
- Lưới: fixed_thr ∈ {.05,.06,.07,.08,.09,.10,.12}; min_eta ∈ {.3,.4,.5,.6,.7}. Chọn theo micro-F1 trên TUNE.
- Báo cáo trên TEST: tập trộn (có + không ổ gà) và riêng ảnh có ổ gà.

## Dự đoán
1. (A) ngưỡng cố định: precision tập trộn tăng ≥ +0.05 so với Otsu, F1 tăng.
2. (B) cổng η: precision tăng chủ yếu nhờ ảnh không ổ gà; trên ảnh có ổ gà gần như không đổi.
3. Nếu cả hai không tăng precision ≥ +0.03 ⇒ bác bỏ; giới hạn nằm ở chính đặc trưng σ_W.
