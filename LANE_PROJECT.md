# Phát hiện hai biên làn xe trên đường cong

Bài tập lớn Xử lý ảnh và Thị giác máy tính (121036). Đầu vào là ảnh camera 640×360 sau khi đổi kích thước. Đầu ra gồm vị trí ngang của hai biên làn ở 22 hàng từ 215 đến 320. B0 khớp hai đường thẳng, B1 khớp hai parabol và P tìm cặp biên cong từ bằng chứng ảnh. Chế độ video có thể theo dõi vạch qua các khung.

## Cài đặt và chạy demo

Chạy từ thư mục gốc bằng Python 3.11 trở lên có Tkinter.

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe scripts\run_lane_demo.py
```

Chọn **lane_curvature** trong danh sách Package. **Mở ảnh** hoặc **Mở video** hiển thị B0 ở bên trái và P ở bên phải. Mặc định video dùng cùng P với benchmark trên từng ảnh. Bật **Theo dõi video (bản mở rộng)** để quan sát chế độ bám vạch theo chuyển động.

Các mục **ha**, **hao_lane_detection** và **linh_** lần lượt mở cặp phương pháp của Hà, Hạo và selector thích ứng của Linh. Mỗi package có adapter riêng trong `src`.

Hướng dẫn tải CULane/TuSimple và dựng manifest sạch: [datasets_2.1/README.md](datasets_2.1/README.md). Kết quả và video so sánh của nhánh `linh_`: [experiments/linh/README.md](experiments/linh/README.md).

Bản ZIP kèm ảnh và clip mô phỏng để thử ngoại tuyến. Trong repo có thể tạo lại chúng bằng lệnh dưới đây.

```powershell
.\.venv\Scripts\python.exe scripts\make_lane_demo_sample.py
.\.venv\Scripts\python.exe scripts\run_lane_demo.py --image samples/cua_cong_mo_phong.png
.\.venv\Scripts\python.exe scripts\run_lane_demo.py --video samples/cua_cong_mo_phong.mp4 --tracking
```

Để demo ảnh thực, có thể mở clip của Udacity trực tiếp trong app. Các đoạn kiểm tra dùng giây 1–11 của clip bóng cầu, giây 2–12 của clip cua gắt và giây 35–45 của cùng clip cho tình huống cua tay áo ngược sáng. Các bảng E1–E4 dùng CULane. [Clip bóng cầu của Udacity](https://github.com/udacity/CarND-Advanced-Lane-Lines/blob/master/challenge_video.mp4) · [Clip cua gắt của Udacity](https://github.com/udacity/CarND-Advanced-Lane-Lines/blob/master/harder_challenge_video.mp4)

Dùng `scripts/render_lane_demo.py` để xử lý toàn bộ khung rồi phát kết quả ở FPS gốc. [Lệnh kết xuất video](docs/lane_demo.md#kết-xuất-video-trước-khi-demo)

## Chuẩn bị dữ liệu đánh giá

Tập ghi trong `data_2/split_metadata.csv` có 600 ảnh DEV và 400 ảnh EVAL, tách theo clip. Ba tầng EVAL gồm 134 ảnh gần thẳng, 133 ảnh cong nhẹ và 133 ảnh cong rõ. Cường độ C là độ vồng của đường giữa làn trong hệ tọa độ 640×360. Ngưỡng chia tầng là 1,5 px và 3,5 px. Bản ZIP chỉ chứa metadata phép chia, kết quả tổng hợp và mẫu tự tạo. [Nguồn và hướng dẫn CULane](https://xingangpan.github.io/projects/CULane.html)

Để tái tạo đúng phép chia, tải và giải nén CULane, cập nhật nhãn bằng `annotations_new.tar.gz`, rồi trỏ đến thư mục chứa các thư mục `driver_*`.

```powershell
.\.venv\Scripts\python.exe scripts\materialize_lane_split.py --split data_2/split_metadata.csv --source-root 'D:\datasets\CULane' --output data_2
```

Nếu `data_2/manifest.csv` và các thư mục ảnh tương ứng đã có trên máy, dùng trực tiếp. Cách chuẩn bị bộ tương tự từ nguồn trực tuyến được ghi trong tài liệu dữ liệu. [Chuẩn bị CULane](data_2/README.md)

## Tái lập E1–E4

Chạy lệnh ở thư mục gốc. Tệp E2 đầu vào cho phép tái lập nguyên trạng phiên bản P trước. E2 khóa cấu hình mới trên DEV trước khi E1, E3 và E4 đọc cấu hình đó.

```powershell
$base = 'experiments/outputs/lane_curvature'
$results = "$base/far_endpoint"
.\.venv\Scripts\python.exe experiments\lane_curvature\e2_far_curve.py --params "$base/direction_candidate/e2/selected_params.json" --output-dir "$results/e2"
$lock = "$results/e2/selected_params.json"
.\.venv\Scripts\python.exe experiments\lane_curvature\e1_diagnostic.py --params $lock --output-dir "$results/e1"
.\.venv\Scripts\python.exe experiments\lane_curvature\e3_ablation.py --params $lock --output-dir "$results/e3"
.\.venv\Scripts\python.exe experiments\lane_curvature\e4_breakpoint.py --params $lock --output-dir "$results/e4"
```

| Thí nghiệm | Kết quả để kiểm tra |
| --- | --- |
| E1 | `summary.csv`, ba ảnh lỗi trong `failure_cases.png`, đối chứng khi cấp điểm nhãn và kết quả ghép mức tín hiệu vạch |
| E2 | `ranking.csv`, `selected_params.json` và điểm theo độ cong trong `controlled_summary.csv` |
| E3 | `summary.csv`, `ablation.png`, `delta_from_p_pp.csv` |
| E4 | `controlled_summary.csv`, `real_summary.csv`, `breakpoint.json` và đồ thị `curvature_sweep.png` |

Acc@5 là tỷ lệ điểm dự đoán có sai lệch ngang tối đa 5 px trên 44 điểm mỗi ảnh. Lỗi đầu mút là sai số lớn nhất trên bốn đầu mút, chặn tại 50 px và lấy trung bình theo ảnh. Các ảnh trung gian CULane được tái tạo bằng script sau khi chuẩn bị dữ liệu.

Trên 400 ảnh EVAL, Acc@5 của P là **63,31%** ở gần thẳng, **64,25%** ở cong nhẹ và **53,06%** ở cong rõ. Trên 17 clip E4, điểm gãy là **+12 px** theo ngưỡng 75% ở hai mức liên tiếp. Ở mức +20 px, P đạt **63,37%** và B1 đạt **71,26%**. Trên clip cua phải ánh sáng đều, hiệu chỉnh cục bộ giảm sai số đầu xa **9,56 → 0,85 px** ở bốn điểm đánh dấu trong giây 4–8. [Chi tiết phương pháp và giới hạn](docs/lane_curvature_proposed.md)

## Trình tự demo

1. Mở ảnh cong thật và chỉ vị trí hai vạch ở đầu xa, giữa và gần. B0 và P xử lý cùng ảnh.
2. Mở video cua gắt và xem chế độ từng khung. Bật **Theo dõi video** để chạy lại clip với bộ theo dõi hai biên.
3. Mở E1 để đối chiếu Acc@5 theo tầng, E3 để xem tác dụng của phần khớp cong, và E4 để chỉ điểm gãy quan sát được.

[Mô tả phương pháp và nguồn nghiên cứu](docs/lane_curvature_proposed.md) · [Quy ước baseline](docs/lane_curvature_baselines.md) · [Hướng dẫn app](docs/lane_demo.md)
