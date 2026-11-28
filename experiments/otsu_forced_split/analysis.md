# H-O1 — Kết quả (CONFIRMATORY)

Chọn trên TUNE: fixed_thr=0.09, min_eta=0.6. Chấm trên TEST (198 ảnh dev, không bóng).

| method | trộn: P | trộn: R | trộn: F1 | có ổ gà: P | có ổ gà: F1 | ảnh không ổ gà bị tô |
|---|---|---|---|---|---|---|
| Otsu | .069 | .444 | .120 | .136 | .208 | 100% |
| η ≥ 0.6 | .076 | .383 | .127 | .152 | .218 | 83% |
| **fixed σ_W > 0.09** | **.102** | .404 | **.163** | **.204** | **.271** | 93% |

- Dự đoán 1 (fixed: precision trộn ≥ +.05): **SAI một phần** — +.033 (trộn), +.068 (chỉ ảnh có ổ gà). F1 tăng rõ (.120→.163; .208→.271, tốt nhất tới giờ).
- Dự đoán 2 (η tăng precision nhờ ảnh không ổ gà): **SAI** — η tăng rất ít (+.007), và cắt recall.
- Dự đoán 3 (bác bỏ nếu < +.03): **không bị bác bỏ** — việc Otsu bị ép chia là MỘT nguyên nhân thật.

## Diễn giải
- Otsu tô gì đó trên 100% ảnh không ổ gà; ngưỡng cố định vẫn tô trên 93% → phần lớn FP còn lại KHÔNG do Otsu
  mà do chính đặc trưng σ_W: mặt đường lành cũng có chỗ σ_W > 0.09 (vết nứt, mảng vá, vạch, mép lề).
- Precision trên tập trộn (.10) thấp hơn nhiều so với chỉ ảnh có ổ gà (.20) → báo cáo cũ (chỉ ảnh có ổ gà)
  đánh giá P quá lạc quan so với ứng dụng thật (đa số ảnh không có ổ gà).
- Lưu ý: ngưỡng tuyệt đối trên σ_W(ln I) bất biến với tối đều, nhưng có thể phụ thuộc camera/độ nét
  (chưa kiểm tra trên split extra, camera khác).
