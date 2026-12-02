# Baseline phát hiện hai biên làn xe trên CULane

Đầu vào là một khung ảnh camera trước xe. Đầu ra là hai dãy vị trí ngang của biên làn xe đang đi trên 22 hàng từ 215 đến 320, cách nhau 5 px, sau khi chuẩn hóa ảnh về 640×360. Các phương pháp chỉ nhận ảnh để dự đoán. Nhãn CULane phục vụ phân tầng, chấm điểm và chẩn đoán hình học. [Nguồn và cách lọc CULane](culane_data.md)

**Thách thức C** là độ cong biểu kiến của đường giữa hai biên. Khớp đường giữa làn theo `x = at² + bt + c`, trong đó `t` chạy đều từ −1 đến 1. `C = |a|` đo độ võng theo pixel trong vùng chấm. Ngưỡng giữa gần thẳng, cong nhẹ và cua rõ lần lượt là 1,5 px và 3,5 px. Tầng cua rõ còn yêu cầu hai biên cong cùng chiều.

**Failure mode F** là một mô hình thẳng giữ được một phần biên nhưng lệch khỏi nhãn ở đầu hoặc cuối đoạn cong. Với mẫu parabol đều ở 22 hàng, bình phương tối thiểu cho phần dư `a(t² − mean(t²))`, xấp xỉ `0,635|a|` tại hai đầu. Ngưỡng sai số 5 px tương ứng độ vồng một biên khoảng 7,9 px trong mô hình lý tưởng. Đây là dự đoán trước khi đo, còn chẩn đoán thực tế dùng trực tiếp điểm nhãn và cùng bộ khớp robust.

## Khâu chung và hai đối chứng

1. Chuẩn hóa BGR về 640×360, làm mượt kênh xám bằng Gaussian 3×3 và xác định ứng viên trắng/vàng trong HSV. Lấy đáp ứng dải sáng bằng độ sáng giữa trừ độ sáng lớn hơn ở hai bên, trên bốn khoảng cách 2, 4, 7, 10 px. Giữ đáp ứng dương lớn nhất rồi làm mượt theo chiều ngang.
2. Quét lưới các giả thuyết thẳng trên hai nửa làn. Cộng đáp ứng dải sáng gần đường giả thuyết và giữ mỗi bên một đường dẫn. Trên từng hàng, chọn đỉnh đáp ứng trong ±13 px quanh đường dẫn. Đỉnh yếu dưới 6 bị loại. B0 và B1 dùng cùng ứng viên và cùng trọng số ban đầu. P dùng chung phép lọc dải sáng và tự tìm ứng viên cong.
3. **B0**, baseline chính, khớp đường thẳng riêng cho mỗi biên. **B1**, đối chứng cong, thay bậc 1 bằng bậc 2 cho mỗi biên. Cả hai dùng bảy vòng bình phương tối thiểu có trọng số lặp, với chuyển tiếp Huber 3 px. Một biên cần ứng viên từ ít nhất hai dải hàng cho B0 và ba dải cho B1. Thiếu hỗ trợ thì biên đó trả `NaN`.

Trong benchmark, ánh xạ dải 200–300 của `data/` lên lưới 215–320 của bộ dò. B0 và P đọc cùng ảnh và cùng vùng chấm. P dùng thêm bằng chứng vùng gần khi xác minh ứng viên cong. [Cơ chế của P](lane_curvature_proposed.md)

Việc dùng đáp ứng định hướng để tìm vạch và dùng đường thẳng làm giả thuyết khởi đầu có tiền lệ ở [1]. Hai baseline ở đây làm việc trực tiếp trong tọa độ ảnh với lưới đường dẫn và khớp Huber. [1] M. Aly, *Real Time Detection of Lane Markers in Urban Streets*, IEEE IV, 2008. [Bản tác giả](https://arxiv.org/abs/1411.7113)

## Chấm điểm

- **Acc@5** là tỷ lệ trong 44 điểm tham chiếu mỗi ảnh có sai số ngang không quá 5 px. Điểm thiếu được tính sai. Báo riêng trái, phải, số ảnh và số clip.
- **MAE@50** lấy trung bình sai số ngang sau khi chặn trên ở 50 px. Điểm thiếu nhận phạt 50 px.
- E1 khớp thêm đường thẳng và đường bậc hai trực tiếp lên điểm nhãn để kiểm tra giới hạn hình học. Kết quả chính của B0 và P chấm từ ảnh.
- EVAL có 400 ảnh, trong đó 8 ảnh từ 6 video thuộc tầng cua rõ. [Benchmark E1–E4](lane_curvature_assignment.md)
