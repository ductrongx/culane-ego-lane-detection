# R-2 — Kết quả

`results/summary.csv`, `results/per_image.csv`, `results/fig_maps.png`. 99 ảnh DEV có ổ gà, k = 0.4.

| | không bóng | soft | sharp | dapple |
|---|---|---|---|---|
| **Độ phồng nền** σ_W | 1 | 1.04 | 1.13 | 3.23 |
| **Độ phồng nền** MAD | 1 | 1.09 | 1.12 | **1.39** |
| **AUC** σ_W | **.905** | **.896** | **.834** | .694 |
| **AUC** MAD | .858 | .830 | .822 | **.814** |
| **AUC vs đường trong bóng** σ_W | — | **.877** | **.790** | .670 |
| **AUC vs đường trong bóng** MAD | — | .778 | .767 | **.774** |
| **p** trung vị (đường lành trong bóng) | .018 | .027 | .039 | .193 |
| % pixel có p > 0.5 | 0 | 0 | 0 | 0.5% |

## Đối chiếu dự đoán
1. Không bóng, AUC chênh ≤ 0.03: **SAI** (.905 vs .858, chênh .047).
2. Dapple: phồng < ×2.5 và AUC > .72: **ĐÚNG** (×1.39; AUC .814, +.12 so với σ_W).
3. Soft/sharp, MAD ≥ σ_W − 0.01: **SAI** (soft .830 vs .896; sharp .822 vs .834).
4. Dapple, trung vị p < 0.3: **ĐÚNG** (.193; chỉ 0.5% pixel vượt 0.5).

## Đối chiếu công thức (suy ra sau khi khoá protocol, không phải dự đoán trước)
- MAD: σ̂/σ₀ = Φ⁻¹(½ + 1/(4(1−p))) / Φ⁻¹(¾). Với p = .193 → **×1.31**; đo được **×1.39**. Khớp tốt.
- σ_W: σ_W/σ₀ = sqrt(1 − p + p(A/σ₀)²). Đo ×3.23 với p = .193 ⇒ biên độ hiệu dụng A ≈ 7σ₀ ≈ 0.17
  (nhỏ hơn |ln 0.4| = 0.92 vì mép mờ + median retinex đã khử phần lớn bậc thang).
  Dù vậy ngưỡng báo nhầm của σ_W là p > 3/((A/σ₀)² − 1) ≈ 6% < 19% → σ_W phải hỏng; đúng như R-1.

## Vì sao MAD thua khi không có bóng
- **Vành và vết nứt của ổ gà cũng là "mép thưa".** σ_W sáng mạnh ở vành ổ gà (hình, hàng sharp); MAD gạt đi
  đúng những pixel đó, vì nó không phân biệt mép bóng với mép ổ gà. Thứ MAD loại bỏ là *mọi* biến thiên thưa.
- **Hiệu suất thống kê thấp hơn.** Với dữ liệu Gauss, MAD chỉ có ~37% hiệu suất của σ → bản đồ nhiễu hơn
  với cùng ô 31×31.
- Lưới bước 4 px + nội suy làm mượt thêm (ảnh hưởng nhỏ, chưa đo riêng).

## Kết luận
MAD **đổi** một điểm yếu lấy một điểm yếu khác: chịu được bóng lá (AUC .69 → .81) nhưng mất ~.05–.07 AUC
khi không bóng / bóng mềm. Lý do cùng gốc: MAD bỏ qua biến thiên thưa — cả mép bóng lẫn vành ổ gà.
Không thay σ_W bằng MAD trong P_row nếu chưa có bằng chứng bóng lá chiếm phần đáng kể của dữ liệu thật.
