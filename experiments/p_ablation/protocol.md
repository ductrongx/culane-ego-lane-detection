# H1 — Khử chiếu sáng giữ σ_W ổn định dưới bóng (E3 ablation + E4 stress)

**Ngày khoá:** 2026-11-28 (trước khi chạy phần có bóng)

## Giả thuyết
Bóng nhân ảnh với L=k. σ_W trên cường độ I bị nhân k ⇒ ổ gà trong bóng "mịn" đi (FN).
Trên ln I, nếu L gần hằng trong cửa sổ w thì σ_W(ln I) ≈ σ_W(ln R) ⇒ bất biến với k.

## Biến thể (giữ nguyên hậu xử lý, w=31 chọn trên dev)
- P_none: σ_W trên I · P_log: σ_W trên ln I · P_homo: σ_W trên homomorphic(ln I), σ=30, γL=.5, γH=1.5
- Đối chứng: B2_adaptive_local, B3_relative_median

## Thiết kế
- E4: ~100 ảnh dev tier_1, bóng nhân tạo `synthetic_shadow(cover=0.3, blob_sigma=40, edge_sigma=4)` seed cố định,
  k ∈ {1.0, 0.8, 0.6, 0.4, 0.3, 0.2}. Metric: micro-F1, recall trong vùng bóng, FP trong bóng.
- E3 trên bóng thật: eval+extra tier_2/3 (22 ảnh) — chỉ mang tính tham khảo (n nhỏ).

## Dự đoán
1. B2/B3 và P_none: F1 giảm đơn điệu khi k giảm; P_none mất recall trong bóng.
2. P_log ≈ P_homo, F1 gần như phẳng tới k≈0.3, gãy ở k≤0.2 (nhiễu lượng tử ở I thấp, eps=1).
3. FP dọc mép bóng tăng ở P_log/P_homo khi edge_sigma nhỏ (chưa test lần này).
