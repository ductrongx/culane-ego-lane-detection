# H-L1 — Kết quả (CONFIRMATORY)

| method | precision | recall | F1 |
|---|---|---|---|
| B2 | .195 | .154 | .172 |
| B2+Hough | .213 | .146 | .173 |
| P_log | .136 | .444 | .208 |
| P_log+Hough | .132 | .485 | .207 |

- Dự đoán 1 (precision tăng): ĐÚNG với B2 (+.018), SAI với P_log (−.004).
- Dự đoán 2 (recall giảm ≤ .02): ĐÚNG với B2 (−.008); P_log recall lại TĂNG (+.041).
- Dự đoán 3 (P được lợi hơn B2): SAI. F1 cả hai gần như không đổi.

## Diễn giải (giả thuyết, chưa kiểm chứng)
- Với P: bỏ vạch khỏi mặt đường → bỏ các giá trị σ_W cao nhất khỏi histogram → Otsu hạ ngưỡng →
  tô NHIỀU hơn ở chỗ khác (recall ↑, precision không đổi). Otsu luôn chia đôi nên gỡ một nguồn FP
  chỉ làm FP "dời chỗ". → Nút thắt precision có thể là việc Otsu bị ép chia, không phải vạch.
- Hough mặc định chỉ phủ một phần vạch (bỏ sót vạch đứt ngắn < 80 px) — chưa đo độ phủ.
- Nhận xét "FP dọc mép đường" từ gallery (3 ảnh) không đủ để thấy tác động lớn trên 99 ảnh.
