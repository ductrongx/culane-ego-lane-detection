# Baseline B0 cho bài toán phát hiện hai biên làn xe

**B0 dùng tín hiệu dải sơn sáng để tìm ứng viên rồi khớp một đường thẳng cho mỗi biên làn.** Từ một khung hình camera trước, B0 trả về tọa độ ngang của hai biên tại 22 hàng từ 215 đến 320, bước 5 px, trên ảnh 640 × 360. B0 dự đoán từ ảnh. Nhãn CULane dùng để phân tầng, chấm điểm và chẩn đoán lỗi hình học. [Nguồn và quy ước dữ liệu CULane](culane_data.md)

## Vì sao chọn B0

Đường thẳng là mô hình tham chiếu có cơ sở cho các đoạn làn gần thẳng. Aly [1] cũng dùng đường thẳng làm giả thuyết ban đầu khi phát hiện vạch làn. B0 làm rõ giả định mà đề tài muốn kiểm tra. Khi độ cong biểu kiến **C** tăng, vạch có thể rời khỏi cửa sổ tìm quanh đường dẫn, và mô hình bậc một có thể lệch ở hai đầu ngay cả khi đã có đúng điểm vạch. Nhờ hai biểu hiện này, có thể dùng B0 để chẩn đoán lỗi trong E1. [Bài báo của Aly, mục III-C và III-D](https://arxiv.org/pdf/1411.7113)

B0 đồng thời là mốc định lượng cho phương pháp đề xuất P. Hai phương pháp nhận cùng ảnh, dùng cùng vùng chấm và được đo bằng cùng thước đo theo từng tầng C. Cách dùng này đáp ứng hai vai trò của baseline trong mục **Phương pháp thực nghiệm** của đề. [Hướng dẫn bài tập lớn, trang 6–7](Computer_Vision%2032.pdf#page=6) · [Cơ chế của P](lane_curvature_proposed.md)

## Các bước cài đặt và nguồn tham khảo

| Bước | Ý tưởng từ tài liệu | Cách nhóm cài đặt trong B0 |
|---|---|---|
| **1. Tìm tín hiệu vạch** | López và cộng sự [2] dùng đặc trưng dải sáng (*ridge*) để tìm vạch làn. | Đưa ảnh về 640 × 360, làm mượt ảnh xám bằng Gaussian 3 × 3 và dùng HSV để giữ vùng trắng hoặc vàng. Với các khoảng cách 2, 4, 7 và 10 px, lấy độ sáng ở giữa trừ giá trị lớn hơn trong hai phía. Giữ đáp ứng dương cao nhất và làm mượt theo chiều ngang. |
| **2. Chọn đường dẫn và ứng viên** | Aly [1] lọc tín hiệu vạch, tìm đường thẳng bằng Hough giản lược trong ảnh nhìn từ trên xuống, rồi khớp đường bằng RANSAC trong cửa sổ quanh đường tìm được. | Quét lưới các đường thẳng trong tọa độ ảnh camera, chấm tín hiệu dải sáng quanh từng đường và giữ một đường dẫn mỗi bên. Trên mỗi hàng, chọn đỉnh trong cửa sổ ±13 px, ưu tiên đỉnh gần đường dẫn. Giữ đỉnh có đáp ứng từ 6 trở lên và lấy trọng số ban đầu theo độ mạnh tín hiệu. |
| **3. Khớp hai biên** | Huber [3] đưa ra hàm mất mát bậc hai với sai số nhỏ và tuyến tính với sai số lớn để giảm ảnh hưởng của ngoại lai. | Khớp riêng từng biên theo `x = b·t + c` với `t` là hàng chuẩn hóa. B0 chạy 7 vòng bình phương tối thiểu tái trọng số, dùng ngưỡng Huber 3 px. Một biên cần ứng viên ở ít nhất hai nhóm hàng, mỗi nhóm gồm tối đa ba hàng liên tiếp. Thiếu hỗ trợ thì trả `NaN` cho biên đó. |

Cách tính đáp ứng, lưới đường dẫn, cửa sổ lấy điểm và các giá trị mặc định là phần cài đặt của nhóm. E2 khảo sát `ridge_scale` ở ba mức 0,75 / 1 / 1,5 và `huber_px` ở ba mức 1,5 / 3 / 6 px trên DEV. B0 trong E1, E3 và E4 dùng `ridge_scale = 1` và `huber_px = 3`. [Mã tìm ứng viên](../src/lane_curvature/features.py) · [Mã B0 và phép khớp Huber](../src/lane_curvature/baselines.py) · [Khảo sát E2](../result/e2/summary.csv)

## E1 dùng B0 để chẩn đoán thách thức

Trong trường hợp lý tưởng, với vạch có dạng `x = a·t² + b·t + c` và 22 điểm đúng cách đều trên `t ∈ [−1, 1]`, khớp đường thẳng bằng bình phương tối thiểu đều trọng số để lại phần dư `a·(t² − mean(t²))`. Sai số tuyệt đối ở hai đầu đoạn xấp xỉ 0,635 lần độ lớn của hệ số `a`. Khi độ võng của **một biên** vào khoảng 7,9 px, sai số đầu mút lý tưởng chạm ngưỡng 5 px. Phép tính này giải thích giới hạn hình học của đường thẳng. B0 chạy trên ảnh còn phụ thuộc vào việc tìm đúng điểm vạch.

E1 lưu ba ca lỗi từ ba clip khác nhau. Khi khớp trực tiếp trên nhãn ở các ca này, đường thẳng vẫn lệch lớn nhất ở một đầu mút từ **5,50 đến 8,58 px**, trong khi đường bậc hai đạt **100% Acc@5** ở cả ba ảnh. Trong đối chứng trên cùng 20 cảnh, tăng độ võng thêm 16 px làm Acc@5 của B0 giảm từ **92,95% xuống 57,95%**. Phép biến dạng cũng dịch chi tiết nền theo từng hàng. E1 còn ghép 50 bộ ba ảnh theo nhóm camera, độ sáng và tín hiệu sơn để giảm ảnh hưởng của các yếu tố này. [Ba ca lỗi thật](../result/e1/real_failure_examples.png) · [Số liệu ba ca lỗi](../result/e1/real_failure_examples.csv) · [Đối chứng tăng độ cong](../result/e1/controlled_summary.csv) · [Kết quả ghép ảnh](../result/e1/matched_summary.csv)

## So sánh B0 với phương pháp đề xuất P

B0 và P dự đoán trên cùng 502 ảnh EVAL. Dải nguồn 200–300 của ảnh và nhãn được ánh xạ tuyến tính lên lưới chấm 215–320. **Acc@5** là tỷ lệ trong 44 điểm tham chiếu mỗi ảnh có sai số ngang tối đa 5 px. Điểm thiếu được tính sai. **MAE@50** là sai số ngang trung bình với sai số mỗi điểm chặn ở 50 px và điểm thiếu chịu phạt 50 px. [Mã chấm điểm](../src/lane_curvature/metrics.py)

| Tầng EVAL | Ảnh | Clip trong tầng | B0 Acc@5 | P Acc@5 |
|---|---:|---:|---:|---:|
| Gần thẳng | 269 | 157 | 57,57% | 73,55% |
| Cong nhẹ | 123 | 50 | 56,61% | 64,02% |
| Cua rõ | 110 | 43 | 35,37% | 45,81% |

B0 giảm mạnh nhất ở tầng cua rõ. Tầng này còn có ảnh bị gắn cờ về ánh sáng, tín hiệu sơn hoặc vật cản, nên E1 dùng bảng trên cùng ba ca lỗi và các phép đối chứng khi lập luận về độ cong. [Bảng số liệu E1](../result/e1/summary.csv) · [Kết quả E1–E4](../result/README.md)

**B1** là biến thể trong mã dùng cùng ứng viên và bộ khớp Huber của B0 rồi đổi bậc khớp thành 2. B1 cần ít nhất ba nhóm hàng có điểm hỗ trợ. E1–E4 hiện dùng **B0** làm baseline chính. Hai phép khớp trực tiếp trên nhãn trong E1 dùng để chẩn đoán khả năng biểu diễn hình học. [Mã biến thể B1](../src/lane_curvature/baselines.py) · [Script E1–E4](../experiments/lane_curvature/assignment.py)

## Tài liệu tham khảo

[1] M. Aly, “Real time detection of lane markers in urban streets,” in *Proc. IEEE Intell. Veh. Symp.*, 2008, pp. 7–12, doi: [10.1109/IVS.2008.4621152](https://doi.org/10.1109/IVS.2008.4621152). [Bản tác giả](https://arxiv.org/abs/1411.7113)

[2] A. López, J. Serrat, C. Cañero, F. Lumbreras, and T. Graf, “Robust lane markings detection and road geometry computation,” *Int. J. Automot. Technol.*, vol. 11, pp. 395–407, 2010, doi: [10.1007/s12239-010-0049-6](https://doi.org/10.1007/s12239-010-0049-6).

[3] P. J. Huber, “Robust estimation of a location parameter,” *Ann. Math. Statist.*, vol. 35, no. 1, pp. 73–101, 1964, doi: [10.1214/aoms/1177703732](https://doi.org/10.1214/aoms/1177703732).
