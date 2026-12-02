# Phát hiện hai biên làn xe trên CULane

Nghiên cứu thuật toán phát hiện hai biên của làn xe đang chạy từ ảnh camera trước, tập trung vào những đoạn đường cong. Dự án so sánh phương pháp khớp đường thẳng **B0** với phương pháp đề xuất **P**, dùng tín hiệu vạch sơn và mô hình cặp biên cong. Trên 502 ảnh EVAL chọn từ CULane, Acc@5 tăng từ **52,47% lên 65,13%**. [Kết quả E1–E4](result/README.md)

## Video mô phỏng

| Baseline (B0) | Phương pháp đề xuất (P) |
| --- | --- |
| [![Kết quả phát hiện làn đường của Baseline trên clip mô phỏng](web_demo/assets/cua_cong_mo_phong_b0.gif)](web_demo/assets/cua_cong_mo_phong_b0.mp4) | [![Kết quả phát hiện làn đường của P trên cùng clip mô phỏng](web_demo/assets/cua_cong_mo_phong_p.gif)](web_demo/assets/cua_cong_mo_phong_p.mp4) |
| [Mở video B0 (MP4)](web_demo/assets/cua_cong_mo_phong_b0.mp4) | [Mở video P (MP4)](web_demo/assets/cua_cong_mo_phong_p.mp4) |

Cả hai bản xem trước phát lặp cùng một đoạn đường mô phỏng. Để dừng và xem lại hai kết quả đồng bộ, dùng trình phát trên web demo. [Cách chạy web demo](#chạy-web-demo)

## Bài toán và phương pháp

Trên ảnh chuẩn hóa về **640 × 360 px**, thuật toán dự đoán tọa độ ngang của biên trái và biên phải tại **22 hàng** từ `y = 215` đến `y = 320`. Khi làn uốn cong, vạch có thể nằm ngoài vùng tìm kiếm quanh đường dẫn thẳng, và phép khớp thẳng có thể lệch nhiều ở hai đầu đoạn.

- **B0 (baseline)** tìm điểm vạch ứng viên quanh đường dẫn thẳng rồi khớp từng biên bằng hàm mất mát Huber. [Mô tả baseline](docs/lane_curvature_baselines.md)
- **P (đề xuất)** tìm cặp biên bậc hai và chấm ứng viên theo tín hiệu vạch sơn, hướng tiếp tuyến, bề rộng và vị trí làn. Thuật toán tinh chỉnh cặp đã chọn và có thể hiệu chỉnh riêng đoạn biên ở đầu xa. [Mô tả thuật toán](docs/lane_curvature_proposed.md) · [Mã nguồn](src/lane_curvature/)

## Dữ liệu và quy trình đánh giá

Dự án dùng một tập con của CULane với **502 ảnh DEV** từ `train` và `val` để chọn tham số, cùng **502 ảnh EVAL** từ các nhóm `Normal` và `Curve` của `test` để đánh giá. Hai tập tách biệt theo clip nguồn. Mỗi tập có 269 ảnh gần thẳng, 123 ảnh cong nhẹ và 110 ảnh cua rõ. Các tầng được xác định theo độ võng của đường giữa làn trong mặt phẳng ảnh. [Nguồn dữ liệu và cách chọn mẫu](docs/culane_data.md)

**Acc@5** là tỷ lệ trong 44 điểm nhãn của hai biên có sai số ngang tối đa 5 px, tính điểm thiếu là sai. Đây là chỉ số theo quy ước đánh giá hai biên của dự án. E2 khóa tham số trên DEV trước khi E1, E3 và E4 chấm EVAL. [Giao thức E1–E4](docs/lane_curvature_assignment.md) · [Mã tính chỉ số](src/lane_curvature/metrics.py)

## Kết quả

| Tầng EVAL | Số ảnh | B0 Acc@5 | P Acc@5 |
| --- | ---: | ---: | ---: |
| Gần thẳng | 269 | 57,57% | 73,55% |
| Cong nhẹ | 123 | 56,61% | 64,02% |
| Cua rõ | 110 | 35,37% | 45,81% |
| **Toàn tập** | **502** | **52,47%** | **65,13%** |

- **E1–E2** đo lỗi theo từng tầng và khảo sát tham số trên DEV. Cấu hình được chọn giới hạn độ cong ở 16 px. [Điểm theo tầng](result/e1/summary.csv) · [Cấu hình đã khóa](result/e2/selected_params.json)
- **E3** giữ phần hiệu chỉnh đầu xa ở trạng thái tắt trong cả hai cấu hình đối chứng. Trên nhóm cua rõ, Acc@5 giảm từ 45,29% xuống 44,34% khi bỏ khớp cong. [Bảng đối chứng](result/e3/summary.csv)
- **E4** tăng độ võng có kiểm soát trên 20 cảnh. B0 chạm điểm gãy ở mức tăng **+8 px**, còn P ở **+20 px**, theo tiêu chí Acc@5 dưới 75% ở hai mức liên tiếp. [Đồ thị](result/e4/curvature_sweep.png) · [Số liệu điểm gãy](result/e4/breakpoint.json)

Trong nhóm cua rõ của EVAL, 80/110 ảnh bị gắn cờ về ánh sáng, tín hiệu sơn hoặc vật cản. E1 dùng thêm các nhóm ảnh ghép theo đặc tính cảnh, cùng phép tăng độ cong có kiểm soát để kiểm tra ảnh hưởng của độ cong. [Phân tích E1](docs/lane_curvature_assignment.md#e1-b0-thất-bại-ở-đâu-và-vì-sao)

## Cài đặt và tái lập

Chạy từ thư mục gốc với Python 3.11 trở lên. Các lệnh dưới đây dùng PowerShell. Trên macOS hoặc Linux, tạo môi trường bằng `python3 -m venv .venv` và dùng `.venv/bin/python` để chạy các lệnh Python.

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe scripts/prepare_culane.py
.\.venv\Scripts\python.exe experiments/lane_curvature/assignment.py
```

Script chuẩn bị tải và lọc dữ liệu vào `data/`, lưu danh sách mẫu tại `data/manifest.csv` và dùng lại bộ nhớ đệm tại `data/.source/`. Bộ chạy thí nghiệm ghi bảng, hình và cấu hình vào `result/e1` đến `result/e4`. [Hướng dẫn tái lập](docs/lane_curvature_assignment.md#quy-trình-tái-lập) · [Notebook so sánh B0 và P trên ảnh EVAL](notebooks/test_b0_vs_p.ipynb)

## Chạy web demo

Sau khi cài thư viện, chạy lệnh sau để mở server. Hai video có sẵn trong repo và phát được ngay trên web demo. [Mở web demo tại cổng 8765](http://127.0.0.1:8765/#video-panel)

```powershell
.\.venv\Scripts\python.exe web_demo/server.py
```

Để thêm ảnh CULane EVAL vào thư viện web demo, chạy lệnh sau rồi khởi động lại server. Script ghép `data/manifest.csv` với điểm từng ảnh trong `result/e1/per_image.csv`.

```powershell
.\.venv\Scripts\python.exe scripts/build_web_demo_culane_library.py
```

[Hướng dẫn app desktop và chế độ theo dõi video](LANE_PROJECT.md)

## Trích dẫn và điều khoản dữ liệu

CULane được giới thiệu trong *Spatial As Deep: Spatial CNN for Traffic Scene Understanding*, Pan và cộng sự, AAAI 2018. Dữ liệu được cung cấp cho mục đích phi thương mại theo điều khoản của CULane. [Bài báo](https://arxiv.org/abs/1712.06080) · [Trang CULane và điều khoản sử dụng](https://xingangpan.github.io/projects/CULane.html#license)
