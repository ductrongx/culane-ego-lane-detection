# R-2 — Độ nhám bền: σ_W vs MAD

**Khoá:** 2026-11-29, trước khi chạy. Nối tiếp R-1 (`experiments/roughness_measure`).

## Câu hỏi
R-1: dưới bóng lá σ_W phồng ×3.23, AUC .694. Giả thuyết mới: phần dư của bóng lá sau median retinex là
**vệt mép mảnh, thưa** (ít pixel nhưng biên độ rất lớn), còn kết cấu ổ gà **dày khắp ô**.
σ_W bình phương độ lệch → vài pixel mép kéo lệch cả ô (điểm gãy 0%).
MAD lấy giá trị đứng giữa → bỏ qua mép miễn là mép chiếm < 50% ô (điểm gãy 50%).

## Hai cách đo (cùng g = ln I − median₁₅(ln I), cùng ô 31×31, chỉ pixel mặt đường)
- σ_W = sqrt(E_W[g²] − E_W[g]²)  (P_row hiện tại)
- σ̂_MAD = 1.4826 · median_W |g − median_W(g)|   (1.4826 = 1/Φ⁻¹(0.75) để σ̂ = σ khi g Gauss)
  shortcut: tính trên lưới bước 4 px rồi nội suy tuyến tính lên ảnh đầy đủ (median ô 31×31 từng pixel quá chậm).

## Đo gì (giống R-1, không cần ngưỡng)
99 ảnh DEV có ổ gà (mỗi ảnh thứ 4), k = 0.4, cùng bóng và seed với S-1/R-1; 4 điều kiện none/soft/sharp/dapple.
1. **Độ phồng nền**: trung vị đặc trưng trên đường lành có bóng / không bóng (trung vị theo ảnh). Lý tưởng = 1.
2. **AUC** ổ gà vs đường lành, trên đặc trưng **đã chia trung vị hàng** (như P_row).
3. **AUC trong bóng**: ổ gà vs đường lành nằm trong bóng.
4. **p — tỉ lệ pixel mép trong ô** (kiểm tra giả thuyết trực tiếp): σ₀ = 1.4826·MAD(g) trên đường lành của ảnh
   không bóng; pixel "mép" = |g| > 3σ₀; p = tỉ lệ pixel mép trong ô 31×31. Báo trung vị p trên đường lành trong
   bóng, và % ô có p > 0.5 (vượt điểm gãy MAD).

## Dự đoán
1. Không bóng: AUC hai cách chênh ≤ 0.03.
2. Dapple: độ phồng nền MAD < ×2.5 (σ_W ×3.23) và AUC MAD > 0.72.
3. Soft/sharp: MAD ≥ σ_W − 0.01 (không tệ hơn).
4. p dapple: trung vị p < 0.3. Nếu p > 0.5 thì dự đoán 2 phải sai (vượt điểm gãy) — khi đó kết luận
   "bóng lá dày vượt điểm gãy của mọi thống kê bền", không phải "MAD cài sai".
