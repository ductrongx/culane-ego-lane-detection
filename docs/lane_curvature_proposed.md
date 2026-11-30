# P cho bài toán hai biên làn xe trên đường cong

P dùng cùng tín hiệu dải sáng, đường dẫn, điểm ứng viên và bộ khớp robust như B0 và B1. Trên mỗi ảnh, P chọn giữa hai đường thẳng, hai parabol độc lập và hai parabol ghép mềm. [Phạm vi, C, F và các baseline](lane_curvature_baselines.md)

## Cơ chế

1. Hai vạch của một đoạn đường cong thường chia sẻ hướng uốn biểu kiến. P giảm khác biệt giữa hai hệ số bậc hai bằng phạt `λ(a_trái − a_phải)²`. Hai hệ số dốc và vị trí vẫn tự do để phù hợp phối cảnh. Ghép hai vạch bằng ràng buộc hình học có tiền lệ ở [1]. Phần triển khai ở đây dùng hình phạt mềm cho hệ số bậc hai trong tọa độ ảnh, kèm quy tắc chọn mô hình ở bước sau. [1] A. M. López và cộng sự, *Robust lane markings detection and road geometry computation*, IJAT, 2010. [Bài báo](https://doi.org/10.1007/s12239-010-0049-6)
2. Chia vùng quan sát thành dải ba hàng. Ở mỗi lượt, bỏ cùng một dải khỏi **bộ khớp** của cả hai biên. Tại các hàng bỏ lại, lấy đáp ứng dải sáng dưới vị trí dự đoán và trừ trung bình đáp ứng ở hai phía cách 10 px. Chuẩn hóa bằng 22 rồi chặn trong `[−0,4; 1]`. Điểm lấy trực tiếp trên toàn chiều ngang ở hàng đó, kể cả vị trí ngoài cửa sổ quanh đường dẫn. Đường dẫn và bản đồ đặc trưng được tạo một lần từ vùng ảnh đến hàng 270. Đây là phép kiểm chứng ngoài dải của bước khớp trong cùng ảnh.
3. Chọn mô hình cong có mức tăng bằng chứng trung bình cao nhất nếu vượt `min_gain`, không làm một bên giảm hơn 0,03 và hai biên dự đoán còn nằm trong ảnh, cách nhau ít nhất 20 px tại mọi hàng. Cổng chỉ hoạt động khi mỗi biên có điểm ở ít nhất bốn dải. Nếu chưa đủ bằng chứng, P dùng kết quả B0. Sau khi chọn, trả dự đoán của mô hình đó khớp trên toàn bộ điểm ứng viên.

**Dự đoán trước E4.** Trong trường hợp lý tưởng, độ lệch đầu đoạn của đường dẫn thẳng gần `0,635C`. Cửa sổ ±13 px có thể bắt đầu bỏ sót điểm thật ở khoảng `C ≈ 20 px`. Đường dẫn quét lưới, phối cảnh, vạch đứt và che khuất có thể làm P gãy sớm hơn. E4 kiểm tra cả Acc@5, tỷ lệ điểm nhãn ngoài cửa sổ và số dải còn hỗ trợ ở biên yếu hơn. Mốc 20 px là dự đoán có điều kiện trong ảnh.

## Bốn thí nghiệm

| Mã | Dữ liệu | Câu hỏi và đầu ra |
| --- | --- | --- |
| E1 | EVAL thật | So B0, B1, P theo ba tầng. Khớp thêm trên điểm nhãn để chẩn đoán lỗi hình học. Xuất bảng, ảnh ca lỗi từ các clip khác nhau và đồ thị phần dư ở hai đầu. |
| E2 | DEV thật | Lưới `λ ∈ {0, 2, 8}` và `min_gain ∈ {0,010; 0,018; 0,030}`. Kiểm tra thêm ba mức nhân khoảng cách ridge và ba ngưỡng Huber khi giữ các tham số khác. Xuất bảng, overlay tham số và ảnh trung gian từ đầu vào đến kết quả. |
| E3 | Cùng EVAL của E1 | Tắt cổng kiểm chứng ngoài dải, đặt `λ=0` hoặc bỏ mô hình cong. Mỗi biến thể giữ chung đầu vào và thước đo. `P_no_gate` nhận mô hình cong hợp lệ, ưu tiên ghép mềm khi `λ>0`. `P_no_curves` tương ứng B0. |
| E4 | EVAL thật và đối chứng có kiểm soát | Báo theo khoảng C trên ảnh thật và đánh dấu khoảng có dưới 10 clip. Trên tối đa 20 ảnh gần thẳng từ các clip khác nhau có tín hiệu vạch tốt, dịch ngang từng hàng `Δx = ±d(t²−1)` cho cả ảnh và nhãn, với `d ∈ {0, 4, 8, 12, 16, 20, 24, 32}` px. Giữ dấu cùng hướng độ cong nhãn ban đầu. |

E2 ưu tiên kết quả gần thẳng không kém B0 quá 2 điểm phần trăm. Trong các cấu hình đạt điều kiện, chọn Acc@5 cao nhất trên cong rõ rồi đến trung bình ba tầng. Nếu tất cả cấu hình vi phạm, chọn kết quả gần thẳng cao nhất và ghi `guard_satisfied=false`. Hai khảo sát phụ về ridge và Huber phục vụ phân tích độ nhạy. Cấu hình dùng trong EVAL chỉ khóa `λ` và `min_gain` trên DEV. Khâu chung và ngưỡng Huber mặc định được giữ cố định cho các phép so sánh EVAL.

Điểm gãy có kiểm soát trong E4 là mức `d` đầu tiên trong hai mức liên tiếp mà Acc@5 của P dưới 75%. Nếu P đã dưới chuẩn tại `d=0` và mức kế tiếp cũng dưới chuẩn, kết quả là `0`. Biến dạng giữ cùng ảnh gốc qua mọi mức, đồng thời dịch cả vật cản, phản xạ và phần nắp xe nằm trong ROI. Báo đường cong có kiểm soát riêng với dữ liệu thật.

## Chạy từ thư mục gốc repo

Cài thư viện theo `requirements.txt` và chuẩn bị [dữ liệu CULane trong `data_2`](../data_2/README.md). Bắt đầu bằng DEV để khóa tham số rồi mới chạy ba lệnh EVAL.

```powershell
.\.venv\Scripts\python.exe experiments\lane_curvature\e2_parameters.py
$laneParams = 'experiments/outputs/lane_curvature/e2/selected_params.json'
.\.venv\Scripts\python.exe experiments\lane_curvature\e1_diagnostic.py --params $laneParams
.\.venv\Scripts\python.exe experiments\lane_curvature\e3_ablation.py --params $laneParams
.\.venv\Scripts\python.exe experiments\lane_curvature\e4_breakpoint.py --params $laneParams
```

Kết quả nằm trong `experiments/outputs/lane_curvature/`. Các script có `--manifest`, `--output-dir` và `--limit` để kiểm tra nhanh. Khi bỏ `--params`, E1, E3 và E4 dùng cấu hình pilot `λ=2, min_gain=0,018`. Các lệnh báo cáo dùng tệp khóa từ lần E2 chạy đủ DEV.

## Kết quả lần chạy lại ngày 01/12/2026

Chạy E2 trước trên 600 ảnh DEV với số ảnh gần thẳng, cong nhẹ, cong rõ lần lượt là 150, 200 và 250. E1 và E3 chấm đủ 400 ảnh EVAL, đồng thời xuất bảng riêng cho nhóm 389 ảnh qua sàng lọc tự động. E4 dùng nhóm 389 ảnh cho phép đo thật và 20 ảnh gốc thuộc 20 clip cho phép đo có kiểm soát. [Manifest CULane](../data_2/manifest.csv)

### E1 · So sánh trên EVAL

| EVAL đầy đủ | Số ảnh | B0 | B1 | P | B0 trên nhãn |
| --- | ---: | ---: | ---: | ---: | ---: |
| Gần thẳng | 134 | 52,87% | 42,50% | 51,87% | 100,00% |
| Cong nhẹ | 133 | 57,66% | 48,46% | 57,02% | 99,54% |
| Cong rõ | 133 | 38,89% | 38,04% | 39,87% | 92,69% |

P tăng 0,98 điểm phần trăm so với B0 ở tầng cong rõ, giảm 1,00 điểm ở tầng gần thẳng và giảm 0,63 điểm ở tầng cong nhẹ. Tính trên cả 400 ảnh, P đạt 49,59% và B0 đạt 49,81%. P chọn đường thẳng ở 317 ảnh, parabol độc lập ở 51 ảnh và parabol ghép ở 32 ảnh. [Bảng E1](../experiments/outputs/lane_curvature/e1/summary.csv) · [Ba ảnh lỗi](../experiments/outputs/lane_curvature/e1/failure_cases.png) · [Chẩn đoán baseline](lane_curvature_baselines.md#kết-quả-e1-ngày-01122026)

### E2 · Khóa tham số trên DEV

E2 khóa `λ=2` và `min_gain=0,018`. Cấu hình được chọn đạt 45,68% ở tầng gần thẳng, cao hơn mức sàn 45,14% đặt từ B0 trên DEV. Acc@5 của hai tầng cong nhẹ và cong rõ lần lượt là 46,15% và 37,70%. Ở khảo sát phụ, giảm hệ số khoảng cách lấy đáp ứng ridge từ `1` xuống `0,75` nâng Acc@5 cong rõ lên 38,69%. Hệ số `1,5` giảm còn 35,13%. Ngưỡng Huber 5 px làm giảm điểm gần thẳng so với 2 và 3 px, phù hợp với việc bộ khớp giữ ảnh hưởng của các điểm lệch lớn lâu hơn. [Cấu hình đã khóa](../experiments/outputs/lane_curvature/e2/selected_params.json) · [Bảng xếp hạng DEV](../experiments/outputs/lane_curvature/e2/ranking.csv) · [Ảnh từng bước](../experiments/outputs/lane_curvature/e2/pipeline_stages.png) · [Overlay tham số](../experiments/outputs/lane_curvature/e2/parameters.png)

### E3 · Đóng góp của từng thành phần

Mỗi ô là chênh lệch Acc@5 so với P đầy đủ, tính bằng điểm phần trăm trên 389 ảnh EVAL qua sàng lọc tự động.

| Biến thể | Gần thẳng · 134 ảnh | Cong nhẹ · 133 ảnh | Cong rõ · 122 ảnh |
| --- | ---: | ---: | ---: |
| Bỏ kiểm chứng ngoài dải | −7,60 | −3,67 | −1,10 |
| Bỏ phạt ghép hai biên | −0,08 | −0,17 | +0,22 |
| Bỏ mô hình cong | +1,00 | +0,63 | −1,12 |

Cổng kiểm chứng giúp tránh chọn mô hình cong kém ở tầng gần thẳng. Mức đóng góp riêng của phạt ghép còn nhỏ và thay đổi theo tầng. [Bảng chênh lệch E3](../experiments/outputs/lane_curvature/e3/delta_from_p_pp.csv) · [Biểu đồ ablation](../experiments/outputs/lane_curvature/e3/ablation.png)

### E4 · Điểm gãy và giới hạn phép đo

| Độ vồng thêm | B0 Acc@5 | B1 Acc@5 | P Acc@5 | Điểm nhãn ngoài cửa sổ tìm kiếm |
| --- | ---: | ---: | ---: | ---: |
| 0 px | 60,68% | 51,02% | 57,73% | 24,4% |
| 4 px | 53,07% | 52,61% | 54,66% | 23,5% |
| 8 px | 49,32% | 53,41% | 53,18% | 23,1% |
| 12 px | 42,27% | 51,36% | 48,75% | 26,3% |
| 16 px | 36,70% | 47,95% | 43,52% | 31,0% |
| 20 px | 32,84% | 46,25% | 41,02% | 33,3% |
| 24 px | 29,66% | 45,11% | 39,43% | 36,5% |
| 32 px | 28,30% | 42,84% | 38,41% | 39,8% |

P đã dưới chuẩn 75% ở cả hai mức đầu nên script trả `0 px`. Điều đó cho biết P chưa đạt chuẩn ngay trên ảnh gốc của phép đối chứng. Lần chạy này chưa xác định được mức độ cong làm P bắt đầu gãy và chưa xác nhận dự đoán lý tưởng khoảng 20 px. Trong nhóm ảnh thật qua sàng lọc, mỗi khoảng từ 8 px trở lên đều có dưới 10 clip. [Đồ thị E4](../experiments/outputs/lane_curvature/e4/curvature_sweep.png) · [Số liệu có kiểm soát](../experiments/outputs/lane_curvature/e4/controlled_summary.csv) · [Số liệu ảnh thật](../experiments/outputs/lane_curvature/e4/real_summary.csv)

[Mã nguồn P](../src/lane_curvature/proposed.py) · [Mã bốn thí nghiệm](../experiments/lane_curvature/)
