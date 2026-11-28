# H1.1 — Kết quả (CONFIRMATORY)

k=0.4, 99 ảnh dev, w=31. `results/edge_test_summary.csv`.

| cond | P_none | P_log | P_homo(σ=30) |  micro-F1 (k=1: .205/.208/.206)
|---|---|---|---|
| uniform (không mép) | .137 | **.193** | .182 |
| edge_sigma 0 | .001 | .027 | .033 |
| edge_sigma 4 | .005 | .040 | .049 |
| edge_sigma 16 | .024 | .079 | .101 |
| edge_sigma 48 | .089 | .148 | **.194** |

- Dự đoán 1: P_log uniform giảm ≤0.02 → **ĐÚNG** (−0.015). P_none ≈ 0 → **SAI** (.137):
  vì σ_W được chuẩn hoá theo phân vị 99.5 của CHÍNH ảnh đó trước Otsu, tối đều cả ảnh chỉ co giãn
  thang đo nên Otsu không đổi. P_none chỉ sụp khi trong CÙNG ảnh có vùng sáng và vùng bóng.
- Dự đoán 2: F1 tăng đơn điệu theo độ mềm mép → **ĐÚNG** cho cả 3 biến thể.
- EXPLORATORY: homomorphic chỉ thắng log rõ khi mép rộng ≳ σ lọc (edge48: .194 vs .148) —
  lọc thông cao gỡ được biến thiên chậm, đúng như lý thuyết, nhưng bóng thật có mép hẹp.

## Kết luận cơ chế
Thất bại của P dưới bóng = **mép bóng sắc** làm σ_W phồng lên (bước nhảy ln(1/k) trong cửa sổ),
không phải độ tối hay nhiễu trong bóng (ít nhất tới k=0.4). Điểm gãy #1 (TOPIC §9.3) là điểm gãy CHÍNH.
