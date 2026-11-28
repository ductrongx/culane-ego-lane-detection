# H-G1 — Tham số homomorphic đúng như docs/proposed_method_theory.md (CONFIRMATORY)

**Câu hỏi:** Bộ lọc trong tài liệu (D0=25, M=512 → σ≈3.3; γL=0.5 < 1, γH=1.5 > 1) có bền với bóng không,
và γL > 0 có hại không?

**Lập luận:** g = γH·f − (γH−γL)·G*f = γH·(f − G*f) + γL·(G*f).
- γH chỉ nhân cả σ_W lên một hằng số → bị ngưỡng cố định (chọn trên TUNE) hấp thụ, không đổi kết quả.
- Phần γL·(G*f) là ánh sáng đã làm mờ. Trong lòng bóng nó là hằng số (không ảnh hưởng σ_W),
  nhưng ở viền bóng nó là một dốc cao γL·ln(1/k) → đưa viền bóng quay lại σ_W.

**Dự đoán:**
1. hp3.3 γL=0.5 kém hơn hp3.3 γL=0 ở edge4/edge0 (F1 thấp hơn, shadow_fp_rate cao hơn).
2. Khi không bóng (noshadow) hai biến thể chênh ≤ .02.
3. Cả hai vẫn thua med15 (.265/.262/.175 ở H-M2).

**Cách làm:** y hệt H-M2 (experiments/illum_fixed_thr): ngưỡng σ_W cố định chọn trên TUNE cho từng biến thể,
chấm trên 99 ảnh dev dưới noshadow / edge4 / edge0 / dapple.
