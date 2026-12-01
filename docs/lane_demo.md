# Lane Demo

App desktop mở ảnh hoặc video từ máy và hiển thị kết quả của hai phương pháp cạnh nhau. Chọn `lane_curvature` để xem B0 và P của Đức, hoặc `ha` để xem baseline Hough với RANSAC dự phòng và P hyperbol của Hà. Adapter `ha` dùng cấu hình E2 trên DEV của `data_2` và chạy cùng thuật toán cho ảnh đơn và từng khung video. [Adapter của Hà](../src/ha/demo_plugin.py) · [Thí nghiệm của Hà](ha_lane_curvature.md)

Chọn `hao_lane_detection` để xem B0 và P v0.2 của Hạo. Hai ô dùng cùng điểm vạch được bộ nối sợi của Hạo chọn. P khớp mô hình cong và dùng tiếp tuyến dưới hàng 270. Adapter đọc tham số E2 đã khóa. Khi phát video, app lấy tối đa 15 khung mỗi giây và dùng cùng khung nguồn cho hai ô. [Adapter của Hạo](../src/hao_lane_detection/demo_plugin.py) · [Cấu trúc package](hao_lane_detection/README.md)

## Chạy app

Chạy từ thư mục gốc repo trong môi trường đã cài `requirements.txt`. App dùng Tkinter đi kèm bản Python desktop và Pillow để hiển thị ảnh.

```powershell
.\.venv\Scripts\python.exe scripts\run_lane_demo.py
```

- **Mở ảnh** chạy hai phương pháp một lần và vẽ kết quả.
- **Mở video** đọc và xử lý trong lúc phát. Mặc định app chạy hai phương pháp trên từng khung, cùng cấu hình với chế độ ảnh. Với `lane_curvature`, đây là P từng ảnh trong E1–E4. Có thể tạm dừng, tiếp tục hoặc phát lại.
- **Theo dõi video (bản mở rộng)** là tùy chọn cho package có hỗ trợ. Bật hoặc tắt sẽ phát lại video từ đầu. Khi mở tệp khác hoặc đổi package, app trở về chế độ từng khung. Nếu máy xử lý chậm hơn tốc độ nguồn, app bỏ qua cùng một số khung của cả hai phương pháp để hạn chế trễ. Âm thanh không được phát.
- **Package** đổi cặp phương pháp và chạy lại tệp đang mở. Hai ô luôn hiển thị kết quả của cùng một khung đầu vào. Thời gian hiển thị là tổng thời gian xử lý của cặp phương pháp, không gồm đọc file hay hiển thị.

Có thể mở thẳng video mẫu bằng `scripts/run_lane_demo.py --video experiments/outputs/lane_demo/duong_cong_10s.mp4`.

Để mở clip cua gắt với chế độ bám vạch theo chuyển động đang bật:

```powershell
.\.venv\Scripts\python.exe scripts\run_lane_demo.py --video experiments/outputs/lane_demo/duong_cong_kho_cua_lien_tiep_10s.mp4 --tracking
```

Khi bật **Theo dõi video (bản mở rộng)**, ô bên phải có nhãn **P video · Bám vạch theo chuyển động**. Ảnh đơn và chế độ từng khung dùng P của benchmark. [Kiểm tra chất lượng trên các clip khó](lane_curvature_proposed.md#p-video--bám-vạch-theo-chuyển-động)

Clip cua tay áo ngược sáng cho thấy bước tìm lại vạch của P video ở giây 4 đến 6. Bản kết xuất so sánh giữ đủ 250 khung nguồn ở 25 fps. [B0 và P video](../experiments/outputs/lane_demo/oriented_cua_tay_ao/B0_vs_P_video_25fps.mp4)

## Kết xuất video trước khi demo

Lệnh dưới đây chạy cả hai phương pháp trên toàn bộ khung gốc và ghi kết quả vào một MP4 cạnh nhau. MP4 giữ FPS nguồn. Mở kết quả bằng trình phát video để phát lại phần đã xử lý.

```powershell
.\.venv\Scripts\python.exe scripts\render_lane_demo.py experiments/outputs/lane_demo/duong_cong_kho_cua_lien_tiep_10s.mp4 --package hao_lane_detection --output experiments/outputs/lane_demo/hao_cua_gat_25fps_offline.mp4
```

Đổi tệp đầu vào và tên package để kết xuất clip khác. Tùy chọn `--tracking` dùng chế độ theo dõi khi package có hỗ trợ.

## Thêm package của thành viên

Tạo thư mục `src/ten_package/` với `__init__.py` và `demo_plugin.py`. Giữ file thuật toán trong thư mục đó. Khởi động lại app và chọn `ten_package` trong danh sách **Package**. Không cần sửa UI.

```text
src/
  ten_package/
    __init__.py
    demo_plugin.py
    baseline.py
    proposed.py
```

Adapter tối thiểu. Hai hàm `draw_baseline` và `draw_proposed` là ví dụ cho phần chuyển dự đoán của nhóm thành ảnh có vẽ kết quả.

```python
from lane_demo import Comparison, Detector

from .baseline import draw_baseline
from .proposed import draw_proposed


def compare(frame):
    baseline_image = draw_baseline(frame.copy())
    proposed_image = draw_proposed(frame.copy())
    return Comparison(baseline=baseline_image, proposed=proposed_image)


def create_detector():
    return Detector(
        baseline_label="Tên baseline của nhóm",
        proposed_label="Tên phương pháp P của nhóm",
        compare=compare,
    )
```

`compare(frame)` nhận mảng NumPy BGR `uint8`, hình dạng `(height, width, 3)`. Trả về hai ảnh BGR `uint8` dạng tương tự, với overlay đã được vẽ. Hai đầu ra nên dùng cùng kích thước và cùng hệ tọa độ để có thể so bằng mắt.

`create_detector()` được gọi một lần khi mở mỗi ảnh hoặc video. Nếu thuật toán cần tải model hoặc giữ trạng thái giữa các khung, tạo đối tượng đó trong factory và trả về một callback dùng chung đối tượng trong lượt chạy. Có thể truyền thêm `compare_video` và `video_proposed_label` vào `Detector` để có pipeline và nhãn riêng khi người dùng bật **Theo dõi video (bản mở rộng)**. Mặc định app dùng `compare` trên cả ảnh và video. App gọi callback tuần tự ở luồng xử lý riêng. Package chỉ được import khi mở media với package đó. [Adapter B0/P hiện có](../src/lane_curvature/demo_plugin.py)
