# H-V1 — Kết quả (CONFIRMATORY) — phần lớn ÂM TÍNH

## Đặc trưng vùng trên TUNE (trung vị; 140 vùng ổ gà vs 1755 vùng không)
| | rough_contrast | darkness | solidity | elongation | area_pct |
|---|---|---|---|---|---|
| không ổ gà | 1.47 | −0.014 | 0.981 | 1.63 | 0.28 |
| ổ gà | **1.77** | +0.002 | 0.956 | 1.67 | **0.58** |

Dự đoán 1 (ổ gà đặc hơn, ít thuôn hơn, tối hơn): **SAI** cả ba. Chỉ độ nhám-so-với-vành và diện tích tách được.
Ổ gà DNIT KHÔNG tối hơn xung quanh (lại một lần nữa bác bỏ giả định "ổ gà tối"); sau morphology hầu hết vùng đều tròn đặc nên hình dạng không phân biệt.

## Quy tắc chọn trên TUNE
- main: rough_contrast ≥ 1.8 VÀ solidity ≥ .5 (TUNE F1 .273, sạch 24%)
- clean30: rough_contrast ≥ 2.0 VÀ solidity ≥ .6 (TUNE F1 .229, sạch 35%)

## TEST
| test | no_filter (ứng viên) | main | clean30 | H-D1 |
|---|---|---|---|---|
| A dev trộn: F1 | .191 | **.250** | .233 | .241 |
| A: % ảnh sạch | 0% | 10% | 21% | 4% |
| B dev edge4: F1 | .289 | .296 | .234 | **.312** |
| C extra bóng thật: micro-F1 | **.469** | .403 | .386 | **.494** |
| C: TB từng ảnh | **.33** | .14 | .14 | .28 |

- Dự đoán 2: main ≥ .241 **ĐÚNG** (chỉ +.009). clean30 trên TEST chỉ 21% sạch (TUNE 35%) → **SAI một phần**.
- Dự đoán 3: lấy lại ổ gà ở ≥2/4 ảnh extra: **SAI** với quy tắc. Bộ ứng viên ngưỡng thấp ĐÃ lấy lại được
  (img0080 .21, img0021 .12, TSU33 .22) nhưng quy tắc vùng (rough_contrast ≥ 1.8, chọn trên đường nhựa) xoá hết.

## Diễn giải
- Lọc vùng = thêm một ngưỡng độ-nhám-tương-đối ở mức vùng; lợi rất ít trên DNIT, hại trên miền khác.
- Thông tin duy nhất phân biệt được là độ nhám, và ngưỡng của nó phụ thuộc miền ⇒ trần của đặc trưng σ_W
  khoảng F1 ≈ .25 trên ảnh DNIT trộn. Cần đặc trưng KHÁC loại (không phải σ_W/độ tối/hình dạng) mới vượt được.
- EXPLORATORY: riêng bộ ứng viên (r>1.5 & σ_W>.04, không lọc) cho TB từng ảnh extra tốt nhất (.33).
