# R-1 — Kết quả

`results/summary.csv`, `results/inflation_per_image.csv`, `results/fig_maps.png`. 99 ảnh DEV có ổ gà, k = 0.4.

| | không bóng | soft | sharp | dapple |
|---|---|---|---|---|
| **Độ phồng nền** σ_W | 1 | 1.04 | 1.13 | **3.23** |
| **Độ phồng nền** √λ_min | 1 | 1.02 | 1.10 | **2.70** |
| **AUC** σ_W | **.905** | **.896** | **.834** | .694 |
| **AUC** √λ_min | .888 | .886 | .821 | **.699** |
| **AUC vs đường trong bóng** σ_W | — | **.877** | **.790** | **.670** |
| **AUC vs đường trong bóng** √λ_min | — | .872 | .778 | .667 |

## Đối chiếu dự đoán
1. Không bóng, AUC chênh ≤ 0.03: **ĐÚNG** (.905 so với .888).
2. Dapple: √λ_min phồng ít hơn rõ và AUC cao hơn: **SAI**. Phồng ít hơn một chút (×2.70 so với ×3.23) nhưng AUC gần như bằng (.699 so với .694).
3. Sharp: √λ_min tốt hơn σ_W: **SAI** (.821 so với .834).
4. Hình: bản đồ √λ_min gần như trùng σ_W; dưới bóng lá cả hai đều lốm đốm khắp mặt đường.

## Vì sao lập luận "mép bóng có một hướng" không đúng ở đây
- **Cửa sổ lớn hơn đốm lá.** "Mép bóng chỉ có một hướng" chỉ đúng **cục bộ**. Ô 31×31 chứa nhiều đốm lá
  (đốm cỡ ~10–20 px), mép của chúng cong và có đủ mọi hướng → trong ô, gradient trông **đẳng hướng** giống kết cấu
  → λ_min lớn. Cơ sở của Shi–Tomasi chỉ đúng khi ô tích phân nhỏ hơn bán kính cong của mép.
- **Median retinex đã xoá phần mép thẳng trước đó.** Đầu vào g = ln I − median₁₅(ln I) gần như bằng 0 ở mép thẳng;
  phần còn sót lại chủ yếu là **góc và chỗ cong** — đúng chỗ λ_min cũng phản ứng mạnh. Hai cách đo vì thế nhìn cùng một thứ.
- Vấn đề của bóng lá là **trùng thang đo**: đốm lá và kết cấu ổ gà có kích thước gần nhau, nên mọi cách đo
  kết cấu trong ô cỡ ổ gà đều thấy cả hai. Muốn tách cần một đặc trưng khác kích thước/độ tương phản, không phải hướng.
