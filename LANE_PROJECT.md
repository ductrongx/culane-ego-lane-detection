# Phát hiện hai biên làn xe trên đường cong

Bài tập lớn Xử lý ảnh và Thị giác máy tính (121036). Đầu vào là ảnh camera 640×360 sau khi đổi kích thước. Đầu ra gồm vị trí ngang của hai biên làn ở 22 hàng từ 215 đến 320. B0 khớp hai đường thẳng, còn P tìm cặp biên cong từ bằng chứng ảnh. Chế độ video có thể theo dõi vạch qua các khung.

## Cài đặt và chạy demo

Chạy từ thư mục gốc bằng Python 3.11 trở lên có Tkinter.

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe scripts\run_lane_demo.py
```

Chọn **lane_curvature** trong danh sách Package. **Mở ảnh** hoặc **Mở video** hiển thị B0 ở bên trái và P ở bên phải. Mặc định app xử lý từng khung độc lập. Bật **Theo dõi video (bản mở rộng)** để quan sát chế độ bám vạch theo chuyển động.

Bản ZIP kèm ảnh và clip mô phỏng để thử ngoại tuyến. Trong repo có thể tạo lại chúng bằng lệnh dưới đây.

```powershell
.\.venv\Scripts\python.exe scripts\make_lane_demo_sample.py
.\.venv\Scripts\python.exe scripts\run_lane_demo.py --image samples/cua_cong_mo_phong.png
.\.venv\Scripts\python.exe scripts\run_lane_demo.py --video samples/cua_cong_mo_phong.mp4 --tracking
```

Để demo ảnh thực, có thể mở clip của Udacity trực tiếp trong app. Các đoạn kiểm tra dùng giây 1–11 của clip bóng cầu, giây 2–12 của clip cua gắt và giây 35–45 của cùng clip cho tình huống cua tay áo ngược sáng. [Clip bóng cầu của Udacity](https://github.com/udacity/CarND-Advanced-Lane-Lines/blob/master/challenge_video.mp4) · [Clip cua gắt của Udacity](https://github.com/udacity/CarND-Advanced-Lane-Lines/blob/master/harder_challenge_video.mp4)

Dùng `scripts/render_lane_demo.py` để xử lý toàn bộ khung rồi phát kết quả ở FPS gốc. [Lệnh kết xuất video](docs/lane_demo.md#kết-xuất-video-trước-khi-demo)

## Chuẩn bị dữ liệu đánh giá

Benchmark chính dùng CULane trong `data/`, với 502 ảnh DEV và 502 ảnh EVAL từ các video tách biệt. Script lưu ảnh tải về trong `data/.source/`. [Nguồn và cách lọc dữ liệu](docs/culane_data.md)

```powershell
.\.venv\Scripts\python.exe scripts\prepare_culane.py
```

Khi đã có `data/manifest.csv`, dải nguồn `200–300` được ánh xạ tuyến tính vào 22 hàng dò của thuật toán cho cả ảnh và nhãn. Tọa độ ngang giữ nguyên.

## Tái lập E1–E4

Chạy từ thư mục gốc. E2 khóa cấu hình trên DEV. E1, E3 và E4 dùng cùng cấu hình khi đánh giá EVAL. Các kết quả được ghi dưới `result/`.

```powershell
.\.venv\Scripts\python.exe experiments\lane_curvature\assignment.py
```

[Thiết kế thí nghiệm, hướng dẫn tái lập và kết quả CULane](docs/lane_curvature_assignment.md)

## Trình tự demo

1. Mở ảnh cong thật và chỉ vị trí hai vạch ở đầu xa, giữa và gần. B0 và P xử lý cùng ảnh.
2. Mở video cua gắt và xem chế độ từng khung. Bật **Theo dõi video** để chạy lại clip với bộ theo dõi hai biên.
3. Mở E1 để đối chiếu Acc@5 theo tầng, E3 để xem tác dụng của phần khớp cong, và E4 để chỉ điểm gãy quan sát được.

[Mô tả phương pháp và nguồn nghiên cứu](docs/lane_curvature_proposed.md) · [Quy ước baseline](docs/lane_curvature_baselines.md) · [Hướng dẫn app](docs/lane_demo.md)
