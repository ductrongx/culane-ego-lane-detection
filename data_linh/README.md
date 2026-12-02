# Video nguồn để chạy thử thuật toán làn

Các clip CULane trong `videos/` cắt từ chuỗi 5400 khung **liên tiếp** của **CULane video example** (`CULane/video_example/05081544_0305`), cảnh lái xe thật ở Bắc Kinh do xe của bộ dữ liệu ghi.

| Tệp | Khung nguồn | Số khung | Thời lượng | FPS | Kích thước |
| --- | --- | ---: | --- | --- | --- |
| `culane_thang_60f.mp4` | 000001–000060 | 60 | 2,0 s | 30 | 1640×590 |
| `culane_thang_90f.mp4` | 000001–000090 | 90 | 3,0 s | 30 | 1640×590 |
| `udacity_harder_challenge.mp4` | video gốc Udacity | 1199 | 47,96 s | 25 | 1280×720 |

`udacity_harder_challenge.mp4` là clip **cua gắt** của Udacity (MIT), dùng để kiểm tra P khi vào cua. Đoạn CULane quanh giây 105–116 của chuỗi example đã thử và loại: `bend` nhảy 22 → 0 → −3 → 18 px, median toàn clip 2 px — nhiễu detector trên đường gần thẳng, không phải cua thật.

Nguồn gốc quay 30 fps, nên `60f` / `90f` ở đây là **60 và 90 khung** (2 s và 3 s), không phải 60/90 fps. Muốn video 60 fps thật thì phải nội suy từ 30 fps, không thêm thông tin; không làm mặc định.

Muốn đoạn dài hơn thì dựng trực tiếp, không cần lưu sẵn — chuỗi nguồn có 180 s:

```powershell
.\.venv\Scripts\python.exe scripts\fetch_lane_videos.py --clip dai_90s:1:90
.\.venv\Scripts\python.exe scripts\fetch_lane_videos.py --clip dai_180s:1:180
```

Mọi đoạn cắt từ chuỗi này đều liền mạch (cùng một cảnh), nên nối lại không bị nhảy hình.

## Cách dựng lại

Script đọc trực tiếp các khung cần thiết từ ZIP CULane trên Kaggle bằng HTTP range, không tải toàn bộ 45 GB; mặc định tạo đúng hai tệp ở trên:

```powershell
.\.venv\Scripts\python.exe scripts\fetch_lane_videos.py
```

Cú pháp `--clip TEN:KHUNG_DAU:DO_DAI`, độ dài tính bằng giây (`90`) hoặc bằng khung (`90f`).

## Nối nhiều clip

Cùng codec (H.264, yuv420p, 1640×590, 30 fps) nên nối bằng concat demuxer, không mã hoá lại:

```powershell
ffmpeg -f concat -safe 0 -i danh_sach.txt -c copy noi_lai.mp4
```

`danh_sach.txt` mỗi dòng `file 'duong_dan_tuyet_doi.mp4'`. Chỉ nên nối các đoạn cùng chuỗi liền mạch; nối cảnh khác sẽ nhảy hình và làm bộ theo dõi mất dấu.

## Chạy không cần GUI

Không hộp thoại chọn tệp, không Tkinter. Script dùng đúng detector của app (package `lane_curvature`) và ghi video so sánh B0 | P:

```powershell
.\.venv\Scripts\python.exe scripts\run_lane_video.py data_linh\videos\culane_thang_60f.mp4
.\.venv\Scripts\python.exe scripts\run_lane_video.py --tracking data_linh\videos\culane_thang_90f.mp4
```

- Mặc định: **P từng khung** (cấu hình P đang triển khai, giống app). `--tracking`: P bám vạch theo chuyển động.
- Kết quả: `output/<ten>_framewise.mp4` hoặc `output/<ten>_tracking.mp4`, khung 1280×392 (B0 trái, P phải, kèm nhãn).
- In số khung và ms/khung; không tự chọn tham số DEV.

## Chạy thử (GUI)

```powershell
.\.venv\Scripts\python.exe scripts\run_lane_demo.py --video data_linh\videos\culane_thang_60f.mp4 --tracking
```

Chạy toàn bộ clip và xuất video so sánh + `stability.csv` (tất cả biến thể P):

```powershell
.\.venv\Scripts\python.exe experiments\lane_curvature\video_diagnostic.py data_linh\videos\culane_thang_90f.mp4 --tracking
```

## Nguồn và giấy phép

- Nguồn: CULane, CUHK và SenseTime, <https://xingangpan.github.io/projects/CULane.html>; mirror Kaggle `manideep1108/culane`.
- Trích dẫn: X. Pan, J. Shi, P. Luo, X. Wang, and X. Tang, "Spatial As Deep: Spatial CNN for Traffic Scene Understanding," AAAI 2018.
- Giấy phép CULane cho phép dùng phi thương mại, **cấm phân phối lại dữ liệu**. Vì vậy `videos/` và `output/` không đưa lên Git; chỉ giữ script và README.
- `udacity_harder_challenge.mp4`: repo [CarND-Advanced-Lane-Lines](https://github.com/udacity/CarND-Advanced-Lane-Lines), giấy phép MIT.
- Chuỗi video example **không có nhãn** vạch làn; chỉ dùng kiểm tra định tính/chế độ theo dõi. Các bảng E1–E4 vẫn dùng ảnh CULane có nhãn trong `data_2/`.

## Kết quả trên clip cua gắt

1199 khung, đo dịch chuyển thân làn giữa các khung:

| Phương pháp | p95 dịch chuyển | Số lần nhảy >15 px | Dòng làn thiếu |
|---|---:|---:|---:|
| B0 | 82,5 px | 718/1198 | 0,13 % |
| P từng khung | 57,3 px | 701/1198 | 0,00 % |
| P video (bám vạch) | **8,6 px** | **108/1198** | 0,61 % |

Video so sánh: `output/udacity_harder_challenge_tracking.mp4` (B0 trái, P video phải).
