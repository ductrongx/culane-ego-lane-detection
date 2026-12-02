# Nguồn gốc dữ liệu CULane

Tài liệu này mô tả tập dữ liệu dùng cho bài toán phát hiện hai biên của làn xe đang chạy, theo năm nội dung ở mục **Dữ liệu ảnh thực tế** của đề bài. [Hướng dẫn bài tập lớn, trang 4–5](Computer_Vision%2032.pdf#page=4)

## 1. Nguồn dữ liệu và giấy phép

Nhóm dùng **CULane**, bộ dữ liệu ảnh giao thông công khai do nhóm nghiên cứu tại Multimedia Laboratory, The Chinese University of Hong Kong công bố [1], [2]. Ảnh được trích từ hơn 55 giờ video quay tại Bắc Kinh bằng camera gắn trên sáu xe do các tài xế khác nhau điều khiển. Bộ gốc có 133.235 ảnh, gồm 88.880 ảnh huấn luyện, 9.675 ảnh xác thực và 34.680 ảnh kiểm tra. Nhóm sử dụng một tập con cho bài tập. [Trang chính thức của CULane](https://xingangpan.github.io/projects/CULane.html)

Trang CULane cung cấp liên kết tải chính thức qua Google Drive và Baidu Cloud. Script của dự án đọc ảnh, nhãn và danh sách chia tập CULane từ bản lưu Kaggle `manideep1108/culane`, phiên bản 1. [Nguồn tải chính thức](https://xingangpan.github.io/projects/CULane.html#downloads) · [Bản lưu mà script sử dụng](https://www.kaggle.com/datasets/manideep1108/culane) · [Script chuẩn bị dữ liệu](../scripts/prepare_culane.py)

**Giấy phép sử dụng.** Điều khoản của SenseTime Group Limited cho phép dùng CULane cho mục đích phi thương mại, bao gồm nghiên cứu, giảng dạy và thử nghiệm cá nhân. Công trình sử dụng dữ liệu phải dẫn nguồn CULane. Điều khoản cấm phân phối lại dữ liệu gốc hoặc bản sửa đổi. Ngoại lệ áp dụng cho biểu diễn trừu tượng có thể chia sẻ nếu chúng không chứa dữ liệu gốc và không cho phép khôi phục dữ liệu hoặc bản tương tự. Vì vậy, khi đóng gói bài nộp, kèm liên kết tải và script chuẩn bị dữ liệu. Giữ ảnh, nhãn CULane, ảnh đã biến dạng và hình kết quả có chứa ảnh CULane trong môi trường làm việc cục bộ. [Điều khoản chính thức](https://xingangpan.github.io/projects/CULane.html#license)

## 2. Quy mô và cách chia DEV/EVAL

| Tập của dự án | Nguồn trong CULane | Ảnh | Clip nguồn | Vai trò |
|---|---|---:|---:|---|
| DEV | `train` và `val` | 502 | 187 | Phát triển phương pháp và chọn tham số trong E2 |
| EVAL | `Normal` và `Curve` của `test` | 502 | 174 | Đánh giá trong E1, E3 và E4 sau khi khóa cấu hình |

Hai tập tách biệt theo clip nguồn. Manifest hiện tại có 1.004 ảnh và không có clip xuất hiện ở cả DEV lẫn EVAL. Các số trong bảng là quy mô của hai tập dữ liệu. E2 và E4 lấy các tập con theo thiết kế của từng phép thử. [Kết quả và thiết lập E1–E4](../result/README.md)

## 3. Thách thức C và cách đo

**C là độ cong biểu kiến của làn xe trong mặt phẳng ảnh.** Trên đoạn đường cong, vị trí ngang của vạch thay đổi phi tuyến theo chiều dọc ảnh. Vạch có thể rời khỏi cửa sổ tìm điểm quanh đường dẫn thẳng của B0, và đường thẳng đã khớp có thể lệch ở đầu đoạn ngay cả khi biết đúng các điểm vạch.

Trên ảnh đã đổi kích thước về 640 × 360, script lấy mẫu hai biên tại 21 hàng từ `y = 200` đến `y = 300`, cách nhau 5 px. Với hàng chuẩn hóa `t` chạy từ −1 đến 1, script khớp riêng từng biên theo `x(t) = a·t² + b·t + c`. Chỉ số `sagitta_px` là `|(a_trái + a_phải)/2|`, tức độ võng ngang ở giữa đoạn của đường giữa hai biên đã khớp so với dây cung nối hai đầu. Đơn vị là pixel trên ảnh rộng 640 px. Đại lượng này đo hình dạng quan sát được trong ảnh. [Cách tính trong script](../scripts/prepare_culane.py)

## 4. Tiêu chí phân tầng và sàng lọc

| Tầng | Điều kiện độ võng `C` | DEV | EVAL |
|---|---|---:|---:|
| Gần thẳng (`near_straight`) | `C < 1,5 px` | 269 | 269 |
| Cong nhẹ (`mild_curve`) | `1,5 px ≤ C < 3,5 px` | 123 | 123 |
| Cua rõ (`clear_curve`) | `C ≥ 3,5 px`, hai biên uốn cùng chiều và trị tuyệt đối của mỗi hệ số `a` từ 2,5 px trở lên | 110 | 110 |

Các tầng của dự án được tính từ tọa độ nhãn; `Normal` và `Curve` là nhóm tình huống do CULane cung cấp để chọn nguồn EVAL. Dải hàng 200–300 giúp giảm phần ca-pô trong vùng chấm. Bộ gốc ưu tiên ảnh đủ sáng, có sơn trắng hoặc vàng ở ít nhất 32% số hàng trên mỗi biên và có tín hiệu ở ít nhất hai trong ba đoạn dọc. YOLOX-Nano chỉ được dùng để sàng lọc xe hoặc người che vùng đánh giá khi chuẩn bị dữ liệu. [Bộ lọc tín hiệu sơn](../scripts/lane_dataset_quality.py) · [YOLOX-Nano](https://github.com/Megvii-BaseDetection/YOLOX/releases/tag/0.1.1rc0)

Bộ ban đầu có 400 ảnh mỗi tập, trong đó có 8 ảnh cua rõ. Để tăng mỗi tập lên 110 ảnh cua rõ, script ưu tiên danh sách ứng viên chọn trước rồi xét thêm các ảnh CULane. Các ảnh bổ sung chưa được rà bằng mắt. Trong số đó, **27 ảnh DEV và 80 ảnh EVAL** bị gắn cờ về ánh sáng, tín hiệu sơn hoặc vật cản. Manifest ghi các trường hợp này bằng `supplement_needs_review` trong `visibility_status` và ghi lý do trong `screening_flags`. Vì nhóm cua rõ vẫn có các yếu tố gây nhiễu này, E1 dùng thêm phép ghép ảnh theo nhóm camera, độ sáng và tín hiệu sơn, cùng phép đối chứng tăng độ cong trên cùng ảnh. [Danh sách ảnh cua đã rà](../configs/culane_reviewed_curves.txt) · [Danh sách ứng viên bổ sung](../configs/culane_curve_sources.csv) · [Thiết kế E1](lane_curvature_assignment.md)

## 5. Nhãn tham chiếu

Nhóm công bố CULane gán nhãn thủ công bằng spline bậc ba và phát hành tệp tọa độ, mỗi dòng là các cặp `(x, y)` của một vạch. Khi vạch khuất hoặc không nhìn thấy, người gán nhãn CULane có thể suy ra vị trí theo ngữ cảnh. Nhóm làm bài tập dùng lại nhãn này và chuyển sang quy ước hai biên làn xe đang chạy. [Quy ước nhãn gốc của CULane](https://xingangpan.github.io/projects/CULane.html)

1. Đổi tọa độ nhãn theo ảnh từ 1640 × 590 về 640 × 360. Tại hàng `y = 300`, chọn vạch gần tâm ảnh nhất ở mỗi phía của `x = 320`.
2. Yêu cầu cả hai nhãn bao phủ dải 200–300. Nội suy tuyến tính tọa độ ngang tại 21 hàng lấy mẫu và lưu hai dòng theo thứ tự **biên trái, biên phải**.
3. Khi chạy thí nghiệm, ánh xạ tuyến tính dải dọc 200–300 của ảnh và nhãn lên lưới 22 hàng từ 215 đến 320. Tọa độ ngang giữ nguyên. Hai biên cho 44 điểm tham chiếu trên mỗi ảnh, dùng để tính Acc@5 theo ngưỡng sai số ngang 5 px.

[Mã chọn hai biên và xuất nhãn](../scripts/prepare_culane.py) · [Mã đọc nhãn để đánh giá](../src/lane_curvature/data.py)

## Tải và tái tạo tập dữ liệu

Từ thư mục gốc của dự án, sau khi cài thư viện theo README, chạy lệnh sau.

```powershell
.\.venv\Scripts\python.exe scripts\prepare_culane.py
```

Script lưu bộ nhớ đệm trong `data/.source/` và ghi tập dữ liệu đã chọn vào `data/`. Tệp `data/manifest.csv` ghi tập, tầng, độ võng, clip nguồn, đường dẫn ảnh, đường dẫn nhãn và cờ sàng lọc của từng mẫu. Bản metadata trong `configs/manifest.csv` ghi danh sách 1.004 mẫu đã dùng để báo cáo kết quả. Các đường dẫn `image`, `label` và `source_label` trong bản này tính từ thư mục `data/`. Tệp `data/summary.json` ghi quy mô, số clip và lưới lấy mẫu. Để tạo bộ dữ liệu trong thư mục riêng và dùng lại bộ nhớ đệm, thêm `--output data/.copy --cache-dir data/.source`. [Manifest phân tầng](../configs/manifest.csv) · [Hướng dẫn cài đặt và chạy E1–E4](../README.md)

## Tài liệu tham khảo

[1] Multimedia Laboratory, The Chinese University of Hong Kong, “CULane Dataset.” [Online]. Available: [Trang bộ dữ liệu và giấy phép CULane](https://xingangpan.github.io/projects/CULane.html).

[2] X. Pan, J. Shi, P. Luo, X. Wang, and X. Tang, “Spatial as Deep: Spatial CNN for Traffic Scene Understanding,” in *Proc. AAAI Conf. Artif. Intell.*, vol. 32, no. 1, 2018, pp. 7276–7283, doi: [10.1609/aaai.v32i1.12301](https://doi.org/10.1609/aaai.v32i1.12301).
