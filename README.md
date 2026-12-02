# Phát hiện hai biên làn xe trên CULane

Nghiên cứu thuật toán thị giác máy tính phát hiện hai biên của làn xe đang chạy từ ảnh camera trước. Dự án khảo sát câu hỏi liệu tín hiệu vạch sơn và mô hình cặp biên cong có cải thiện khả năng định vị biên khi làn uốn cong hay không. Trên 502 ảnh EVAL chọn từ CULane, phương pháp đề xuất **P** đạt Acc@5 **65,13%**, tăng **12,66 điểm phần trăm** so với baseline **B0**. [Kết quả E1–E4](result/README.md)

## Video mô phỏng

| Baseline (B0) | Phương pháp đề xuất (P) |
| --- | --- |
| [![Kết quả phát hiện làn đường của Baseline trên clip mô phỏng](web_demo/assets/cua_cong_mo_phong_b0.gif)](web_demo/assets/cua_cong_mo_phong_b0.mp4) | [![Kết quả phát hiện làn đường của P trên cùng clip mô phỏng](web_demo/assets/cua_cong_mo_phong_p.gif)](web_demo/assets/cua_cong_mo_phong_p.mp4) |
| [Mở video B0 (MP4)](web_demo/assets/cua_cong_mo_phong_b0.mp4) | [Mở video P (MP4)](web_demo/assets/cua_cong_mo_phong_p.mp4) |

Cả hai bản xem trước dùng cùng một đoạn đường mô phỏng. Web demo phát đồng bộ hai kết quả. [Clip mô phỏng gốc (MP4)](web_demo/assets/cua_cong_mo_phong.mp4) · [Cách chạy web demo](#chạy-web-demo)

## Bài toán và phương pháp

Trên ảnh chuẩn hóa về **640 × 360 px**, thuật toán dự đoán tọa độ ngang của biên trái và biên phải tại **22 hàng** từ `y = 215` đến `y = 320`. Khi làn uốn cong, vạch có thể nằm ngoài vùng tìm kiếm quanh đường dẫn thẳng, và phép khớp thẳng có thể lệch nhiều ở hai đầu đoạn.

- **B0 (baseline)** tìm điểm vạch ứng viên quanh đường dẫn thẳng rồi khớp từng biên bằng hàm mất mát Huber. [Mô tả baseline](docs/lane_curvature_baselines.md) · [Mã B0](src/lane_curvature/baselines.py)
- **P (đề xuất)** tìm cặp biên bậc hai và chấm ứng viên theo tín hiệu vạch sơn, hướng tiếp tuyến, bề rộng và vị trí làn. Thuật toán tinh chỉnh cặp đã chọn và có thể hiệu chỉnh đoạn biên ở đầu xa. [Mô tả thuật toán](docs/lane_curvature_proposed.md) · [Mã P](src/lane_curvature/proposed.py)

## Dữ liệu và quy trình đánh giá

Dự án dùng **502 ảnh DEV** từ `train` và `val` để chọn tham số, cùng **502 ảnh EVAL** từ các nhóm `Normal` và `Curve` của `test` để đánh giá. Hai tập tách biệt theo clip nguồn. Mỗi tập có 269 ảnh gần thẳng, 123 ảnh cong nhẹ và 110 ảnh cua rõ, phân tầng theo độ võng của đường giữa làn trong mặt phẳng ảnh. Manifest kèm dự án ghi mã ảnh, clip nguồn, tập, tầng, độ võng và cờ sàng lọc. [Manifest phân tầng](configs/manifest.csv) · [Nguồn dữ liệu và tiêu chí phân tầng](docs/culane_data.md)

**Acc@5** là tỷ lệ trong 44 điểm nhãn của hai biên có sai số ngang tối đa 5 px, tính điểm thiếu là sai. Đây là chỉ số theo quy ước đánh giá hai biên của dự án. E2 khóa tham số trên DEV trước khi E1, E3 và E4 chấm EVAL. [Giao thức E1–E4](docs/lane_curvature_assignment.md) · [Mã tính chỉ số](src/lane_curvature/metrics.py)

## Kết quả

| Tầng EVAL | Số ảnh | B0 Acc@5 | P Acc@5 |
| --- | ---: | ---: | ---: |
| Gần thẳng | 269 | 57,57% | 73,55% |
| Cong nhẹ | 123 | 56,61% | 64,02% |
| Cua rõ | 110 | 35,37% | 45,81% |
| **Toàn tập** | **502** | **52,47%** | **65,13%** |

- **E1** phân tích lỗi theo từng tầng EVAL và dùng các cảnh đối chứng để khảo sát ảnh hưởng của độ cong. [Điểm theo tầng](result/e1/summary.csv)
- **E2** khảo sát tham số trên DEV và chọn giới hạn độ cong 16 px. [Cấu hình đã khóa](result/e2/selected_params.json)
- **E3** giữ phần hiệu chỉnh đầu xa ở trạng thái tắt trong cả hai cấu hình đối chứng. Trên nhóm cua rõ, Acc@5 giảm từ 45,29% xuống 44,34% khi bỏ khớp cong. [Bảng đối chứng](result/e3/summary.csv)
- **E4** tăng độ võng có kiểm soát trên 20 cảnh. B0 chạm điểm gãy ở mức tăng **+8 px**, còn P ở **+20 px**, theo tiêu chí Acc@5 dưới 75% ở hai mức liên tiếp. [Đồ thị](result/e4/curvature_sweep.png) · [Số liệu điểm gãy](result/e4/breakpoint.json)

Trong nhóm cua rõ của EVAL, 80/110 ảnh bị gắn cờ về ánh sáng, tín hiệu sơn hoặc vật cản. E1 dùng thêm các nhóm ảnh ghép theo đặc tính cảnh, cùng phép tăng độ cong có kiểm soát để kiểm tra ảnh hưởng của độ cong. [Phân tích E1](docs/lane_curvature_assignment.md#e1-b0-thất-bại-ở-đâu-và-vì-sao)

## Cài đặt và tái lập

Chạy từ thư mục gốc với Python 3.11 trở lên. Bạn có thể chạy web demo ngay sau khi cài thư viện.

### Windows (PowerShell)

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe scripts/prepare_culane.py
.\.venv\Scripts\python.exe experiments/lane_curvature/assignment.py
```

### Linux và macOS

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python scripts/prepare_culane.py
.venv/bin/python experiments/lane_curvature/assignment.py
```

### Dung lượng và thời gian tải

Script đọc các phần cần thiết từ bản lưu CULane trên Kaggle. Trong lần chuẩn bị dữ liệu của dự án, tập 1.004 mẫu chiếm khoảng **336 MB**, còn bộ nhớ đệm `data/.source/` chiếm khoảng **2,9 GB**. Nên chừa **ít nhất 4 GB** cho dữ liệu và bộ nhớ đệm. Với khoảng 2,9 GB dữ liệu, riêng thời gian truyền lý tưởng là khoảng **8 phút ở 50 Mb/s** hoặc **4 phút ở 100 Mb/s**. Lần chuẩn bị đầu thường lâu hơn do có nhiều yêu cầu tải riêng và bước sàng lọc ảnh. Chạy lại có thể dùng các tệp đã lưu trong bộ nhớ đệm. [Cách chuẩn bị CULane](docs/culane_data.md#tải-và-tái-tạo-tập-dữ-liệu)

Script tạo `data/manifest.csv` để bộ chạy thí nghiệm tìm ảnh và nhãn cục bộ. Bản trong `configs/` dùng để tra cứu mẫu và phân tầng. Bộ chạy lưu bảng, hình và cấu hình vào `result/e1/` đến `result/e4/`. Thêm `--output-dir result/recheck` nếu muốn lưu lượt chạy riêng. [Hướng dẫn tái lập](docs/lane_curvature_assignment.md#quy-trình-tái-lập)

### Mã nguồn và tài liệu

| Thành phần | Nội dung |
| --- | --- |
| [`src/lane_curvature/`](src/lane_curvature/) | B0, P, xử lý dữ liệu và thước đo |
| [`experiments/lane_curvature/assignment.py`](experiments/lane_curvature/assignment.py) | Chạy E1–E4, chọn tham số trên DEV và đánh giá trên EVAL |
| [`result/`](result/) | Bảng tổng hợp, điểm theo ảnh và đồ thị |
| [Notebook B0 và P](notebooks/test_b0_vs_p.ipynb) | Kiểm tra trực quan trên ảnh EVAL sau khi chuẩn bị dữ liệu. Cần Jupyter với kernel dùng môi trường đã cài thư viện |
| [`report/`](report/) | Khung báo cáo LaTeX đang hoàn thiện |

## Chạy web demo

Sau khi cài thư viện, chạy lệnh cho hệ điều hành của bạn rồi mở demo trong trình duyệt. Video B0 và P có sẵn trong `web_demo/assets/` và chạy được trước khi tải CULane. [Mở web demo tại cổng 8765](http://127.0.0.1:8765/#video-panel)

```powershell
.\.venv\Scripts\python.exe web_demo/server.py
```

```bash
.venv/bin/python web_demo/server.py
```

Sau khi chuẩn bị dữ liệu, có thể thêm ảnh CULane EVAL vào thư viện demo. Chạy lệnh sau cho hệ điều hành của bạn rồi khởi động lại server.

```powershell
.\.venv\Scripts\python.exe scripts/build_web_demo_culane_library.py
```

```bash
.venv/bin/python scripts/build_web_demo_culane_library.py
```

[Hướng dẫn app desktop và chế độ theo dõi video](LANE_PROJECT.md)

## Trích dẫn và điều khoản dữ liệu

CULane được giới thiệu trong *Spatial As Deep: Spatial CNN for Traffic Scene Understanding*, Pan và cộng sự, AAAI 2018. Dữ liệu được cung cấp cho mục đích phi thương mại theo điều khoản của CULane. [Bài báo](https://arxiv.org/abs/1712.06080) · [Trang CULane và điều khoản sử dụng](https://xingangpan.github.io/projects/CULane.html#license)
