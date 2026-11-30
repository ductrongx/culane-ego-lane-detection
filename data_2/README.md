# CULane cho bài toán tìm hai biên làn xe trên đường cong

Nguồn ảnh camera xe và nhãn tọa độ `.lines.txt` là [CULane của CUHK và SenseTime](https://xingangpan.github.io/projects/CULane.html). Giấy phép cho phép dùng miễn phí cho mục đích phi thương mại, yêu cầu trích dẫn và cấm phân phối lại dữ liệu. Trích dẫn Pan et al., *Spatial As Deep: Spatial CNN for Traffic Scene Understanding*, AAAI 2018.

## Chuẩn bị dữ liệu

Chạy ở thư mục gốc dự án. Script mặc định đọc danh sách, nhãn và ảnh cần thiết theo từng đoạn của ZIP trên [Kaggle](https://www.kaggle.com/datasets/manideep1108/culane). Bản sao này giữ dữ liệu CULane gốc và đã được dùng trong bài [GraphLane](https://pmc.ncbi.nlm.nih.gov/articles/PMC13731314/). Script ghi kết quả vào `data_2/` khi chọn đủ hai tập.

```powershell
.\.venv\Scripts\python.exe scripts\06_prepare_culane.py
```

Dùng `--source drive` để tải các gói từ nguồn chính thức vào `data_2/.archives/`.

Nếu đã có các gói `.tar.gz` từ [Google Drive chính thức](https://drive.google.com/drive/folders/1mSLgwVTiaUMAb4AVOWwlCD5JcWdrwpvu), đặt chúng cùng thư mục rồi chạy ở chế độ offline. Mặc định script cần `list.tar.gz`, `annotations_new.tar.gz`, hai gói DEV `driver_161_90frame`, `driver_182_30frame` và các gói test có ảnh trong danh sách ứng viên. Tùy chọn `--all-dev-drivers` bổ sung gói `driver_23_30frame` vào DEV.

```powershell
.\.venv\Scripts\python.exe scripts\06_prepare_culane.py --offline --archive-dir 'D:\datasets\culane-archives'
```

Nếu đã giải nén dữ liệu từ Google Drive hoặc [Baidu Cloud chính thức](https://pan.baidu.com/s/1KUtzC24cH20n6BtU5D0oyw), trỏ đến thư mục chứa `list/` và các thư mục `driver_*`. Với bản nhãn cũ, giải nén `annotations_new.tar.gz` sau cùng để cập nhật nhãn train và validation theo hướng dẫn của CULane.

```powershell
.\.venv\Scripts\python.exe scripts\06_prepare_culane.py --offline --source-root 'D:\datasets\CULane'
```

## Cách chọn ảnh

- **DEV 600 ảnh** từ danh sách train và validation chính thức. **EVAL 400 ảnh** từ danh sách Normal và Curve chính thức. Hai tập dùng các nhóm video tách biệt.
- Chọn hai biên gần tâm ảnh ở hàng cuối của ROI từ nhãn. Đo độ cong bằng độ lệch của đường giữa hai biên so với dây cung của đường bậc hai fit trên các hàng 215–320 ở hệ tọa độ 640×360. EVAL đặt mục tiêu 134 ảnh gần thẳng dưới 1,5 px, 133 ảnh cong nhẹ từ 1,5 đến dưới 3,5 px và 133 ảnh cong rõ từ 3,5 px trở lên.
- Lọc sơ bộ ảnh bằng tín hiệu vạch trắng hoặc vàng gần từng biên có nhãn. Khi tầng EVAL còn thiếu, script ưu tiên ảnh có tín hiệu mạnh nhất trong nhóm sát ngưỡng, vẫn yêu cầu bằng chứng ở hai đoạn của mỗi biên, và đánh dấu `weak_support_needs_review`. Cả nhóm sát ngưỡng và nhóm `auto_pass_needs_review` đều nên được rà bằng mắt trước khi chốt EVAL.
- `manifest.csv` ghi các cặp ảnh và nhãn được chọn, nhóm video, danh mục gốc và độ cong. Ảnh JPG và nhãn gốc được giữ theo đường dẫn nguồn dưới `dev/` và `eval/`.

## Bộ ảnh đã tải

| Tập | Gần thẳng | Cong nhẹ | Cong rõ | Tổng | Video |
| --- | ---: | ---: | ---: | ---: | ---: |
| DEV | 150 | 200 | 250 | 600 | 269 |
| EVAL | 134 | 133 | 133 | 400 | 188 |

Hai tập không trùng video. Trong manifest hiện tại, 11 ảnh EVAL cong rõ mang trạng thái `reviewed_weak_or_occluded` sau khi rà ảnh và nhãn. Các ảnh này có vạch mờ, vạch bị che hoặc biên được gán dọc theo lề, vì vậy cần loại khỏi phép đo giới hạn ở hai vạch sơn nhìn rõ. Trạng thái này ghi nhận lần rà thủ công trên bản đã tải.
