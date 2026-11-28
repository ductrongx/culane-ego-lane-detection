# H-G1 — Kết quả (CONFIRMATORY)

99 ảnh dev, ngưỡng σ_W cố định chọn trên TUNE (doc .11, γL=0 .07, med15 .08). `results/test_summary.csv`.

| F1 | không bóng | viền mềm (edge4) | viền sắc (edge0) | bóng lá |
|---|---|---|---|---|
| hp3.3 γL=.5 γH=1.5 (đúng tài liệu) | **.272** | .084 | .075 | .080 |
| hp3.3 γL=0 | .258 | .241 | .064 | .081 |
| med15 | .265 | **.262** | **.175** | **.090** |

% vùng bóng bị tô nhầm ở edge4: tài liệu 37% · γL=0 4% · med15 3%.

- Dự đoán 1 (γL=.5 kém hơn γL=0 dưới bóng): **ĐÚNG ở viền mềm** (.084 vs .241, rất rõ). Ở viền sắc thì cả hai đều hỏng (.075 / .064), coi như hoà.
- Dự đoán 2 (không bóng chênh ≤ .02): **ĐÚNG** (.272 vs .258).
- Dự đoán 3 (cả hai thua med15): **ĐÚNG dưới bóng**; khi không bóng thì gần bằng nhau.

## Diễn giải
γL > 0 giữ lại một phần ánh sáng đã làm mờ (γL·G*f). Ở viền bóng phần này là một con dốc, nên σ_W lại tăng vọt
dọc viền bóng. Muốn σ_W bền với bóng thì phải đặt γL = 0. Còn γH chỉ phóng to σ_W, ngưỡng cố định sẽ tự bù lại.
γL < 1 rất hợp để *nhìn ảnh cho đẹp* (bóng nhạt đi nhưng vẫn thấy), nhưng *không hợp để đo độ nhám*.
