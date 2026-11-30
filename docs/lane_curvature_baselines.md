# Baseline phát hiện hai biên làn xe trên CULane

Đầu vào là một khung ảnh camera trước xe. Đầu ra là hai dãy vị trí ngang của biên làn xe đang đi trên 22 hàng từ 215 đến 320, cách nhau 5 px, sau khi chuẩn hóa ảnh về 640×360. Các phương pháp chỉ nhận ảnh để dự đoán. Nhãn CULane phục vụ phân tầng, chấm điểm và chẩn đoán hình học. [Pan và cộng sự, CULane, AAAI 2018](https://xingangpan.github.io/projects/CULane.html)

**Thách thức C** là độ cong biểu kiến của đường giữa hai biên. Khớp trung điểm các cặp nhãn theo `x = at² + bt + c`, trong đó `t` chạy đều từ −1 đến 1. `C = |a|` đo độ vồng theo pixel trong ROI. Ba tầng là gần thẳng dưới 1,5 px, cong nhẹ từ 1,5 đến dưới 3,5 px và cong rõ từ 3,5 px trở lên.

**Failure mode F** là một mô hình thẳng giữ được một phần biên nhưng lệch khỏi nhãn ở đầu hoặc cuối đoạn cong. Với mẫu parabol đều ở 22 hàng, bình phương tối thiểu cho phần dư `a(t² − mean(t²))`, xấp xỉ `0,635|a|` tại hai đầu. Ngưỡng sai số 5 px tương ứng độ vồng một biên khoảng 7,9 px trong mô hình lý tưởng. Đây là dự đoán trước khi đo, còn chẩn đoán thực tế dùng trực tiếp điểm nhãn và cùng bộ khớp robust.

## Khâu chung và hai đối chứng

1. Chuẩn hóa BGR về 640×360, làm mượt kênh xám bằng Gaussian 3×3 và xác định ứng viên trắng/vàng trong HSV. Lấy đáp ứng dải sáng bằng độ sáng giữa trừ độ sáng lớn hơn ở hai bên, trên bốn khoảng cách 2, 4, 7, 10 px. Giữ đáp ứng dương lớn nhất rồi làm mượt theo chiều ngang.
2. Quét lưới các giả thuyết thẳng trên hai nửa làn. Cộng đáp ứng dải sáng gần đường giả thuyết và giữ mỗi bên một đường dẫn. Trên từng hàng, chọn đỉnh đáp ứng trong ±13 px quanh đường dẫn. Đỉnh yếu dưới 6 bị loại. Mọi mô hình dùng cùng ứng viên và cùng trọng số ban đầu.
3. **B0**, baseline chính, khớp đường thẳng riêng cho mỗi biên. **B1**, đối chứng cong, thay bậc 1 bằng bậc 2 cho mỗi biên. Cả hai dùng bảy vòng bình phương tối thiểu có trọng số lặp, với chuyển tiếp Huber 3 px. Một biên cần ứng viên từ ít nhất hai dải hàng cho B0 và ba dải cho B1. Thiếu hỗ trợ thì biên đó trả `NaN`.

Nắp xe chiếm nhiều hàng ở đáy ROI trên CULane. Giới hạn vùng thu tín hiệu đến `y=270` cho cả ba phương pháp, đồng thời giữ nguyên 22 hàng dự đoán và chấm điểm. Đối chiếu trên 600 DEV của B0 cho Acc@5 gần thẳng 32,9% khi dùng hết ảnh, 41,0% khi dừng ở 280 và 47,1% khi dừng ở 270. Mô hình vẫn phải ngoại suy đến hàng 320, kể cả các đoạn nhãn đi qua vùng khuất.

Việc dùng đáp ứng định hướng để tìm vạch và dùng đường thẳng làm giả thuyết khởi đầu có tiền lệ ở [1]. Hai baseline ở đây làm việc trực tiếp trong tọa độ ảnh với lưới đường dẫn và khớp Huber. [1] M. Aly, *Real Time Detection of Lane Markers in Urban Streets*, IEEE IV, 2008. [Bản tác giả](https://arxiv.org/abs/1411.7113)

## Chấm điểm

- **Acc@5** là tỷ lệ trong 44 điểm tham chiếu mỗi ảnh có sai số ngang không quá 5 px. Điểm thiếu được tính sai. Báo riêng trái, phải, số ảnh và số clip.
- **MAE@50** lấy trung bình sai số ngang sau khi chặn trên ở 50 px. Điểm thiếu nhận phạt 50 px.
- E1 cho B0 và B1 khớp thêm trực tiếp vào điểm nhãn để tách lỗi biểu diễn hình học khỏi lỗi tìm vạch. Các dòng `oracle_*` chỉ dùng chẩn đoán. Kết quả chính chấm từ ảnh.
- EVAL báo cả 400 ảnh và nhóm 389 ảnh qua lọc tự động sau khi loại 11 ảnh đã rà có vạch yếu hoặc khuất. Nhóm 389 vẫn là tập sàng lọc tự động. Nhãn có thể đi qua chỗ khuất, lề đường và phần gần nắp xe ở một số cảnh. Các yếu tố này giới hạn việc quy toàn bộ mức giảm điểm cho độ cong.

## Kết quả E1 ngày 01/12/2026

| Tầng EVAL | Ảnh | Clip trong tầng | B0 Acc@5 | B0 MAE@50 | B1 Acc@5 | B1 MAE@50 | B0 khớp nhãn Acc@5 | B1 khớp nhãn Acc@5 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Gần thẳng | 134 | 134 | 52,87% | 15,61 px | 42,50% | 19,43 px | 100,00% | 100,00% |
| Cong nhẹ | 133 | 88 | 57,66% | 15,79 px | 48,46% | 18,71 px | 99,54% | 99,76% |
| Cong rõ | 133 | 49 | 38,89% | 21,24 px | 38,04% | 22,70 px | 92,69% | 99,08% |

Ở tầng cong rõ, B1 khớp nhãn cao hơn B0 khớp nhãn 6,39 điểm phần trăm. Ba ca lỗi minh họa có độ vồng 26,60, 18,91 và 16,03 px. Khi B0 khớp trực tiếp trên nhãn, sai số đầu mút lớn nhất của ba ca lần lượt là ≥50 px, 31,96 px và 19,66 px. Ca đầu chạm mức chặn 50 px của thước đo. Kết quả xác nhận có ảnh mà đường thẳng lệch biên ngay cả khi được cấp đúng điểm nhãn. [Ba ảnh lỗi](../experiments/outputs/lane_curvature/e1/failure_cases.png) · [Số liệu từng ca](../experiments/outputs/lane_curvature/e1/failure_cases.csv) · [Đồ thị sai số đầu mút](../experiments/outputs/lane_curvature/e1/oracle_geometry.png)

Ở tầng gần thẳng, B0 đạt 52,87% từ ảnh và 100,00% từ nhãn. Khoảng cách này cho thấy bước tìm điểm vạch đã tạo sai số lớn ngay ở tầng ít cong. Trên 122 ảnh cong rõ qua sàng lọc tự động, B0 và B1 lần lượt đạt 41,19% và 40,46%. [Bảng E1 đầy đủ và qua sàng lọc](../experiments/outputs/lane_curvature/e1/summary.csv)

[Dữ liệu và cách tạo manifest](../data_2/README.md) · [Mã B0 và B1](../src/lane_curvature/baselines.py) · [P và cách chạy E1–E4](lane_curvature_proposed.md)
