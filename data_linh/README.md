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

## Clip nhân tạo: một cảnh, ánh sáng liên tục

`videos/lane_nhan_tao_60s.mp4` — 60 s, 25 fps, 640×360, một khung cảnh nhưng độ sáng thay đổi liên tục (chu kỳ 10 s, biên độ 35% cộng mảng mây quét ngang). Dựng bằng:

```powershell
.venv\Scripts\python.exe scripts\make_lane_demo_sample.py --output-dir data_linh\videos --name lane_nhan_tao_60s --frames 1500 --light-amp .35 --light-period 250 --cloud-amp .18
```

## 10 clip nhân tạo: thẳng + cong, đa dạng nền

`scripts/make_lane_variants.py` tạo 10 clip 60 s, 25 fps, 640×360, **cùng một lịch hình học** để so sánh công bằng:

| Giây | Đoạn |
| --- | --- |
| 0–15, 30–45 | thẳng |
| 15–30 | cong trái |
| 45–60 | cong phải |

Khác nhau ở foreground/background: màu trời/nền, màu nhựa, màu và trọng lượng vạch (trắng/vàng), nhiễu hạt, bóng cây, sáng thay đổi liên tục, mây quét ngang. Biên độ cong 45–60 px, đủ để B0 (khớp hai đường thẳng) gãy rõ. Mỗi clip có **nhãn hình học biết trước** (`lane_truth` trong script), nên đo được acc@5 thẳng/cong. Danh sách và mô tả: `videos/nhan_tao_10.csv`.

```powershell
.venv\Scripts\python.exe scripts\make_lane_variants.py --output-dir data_linh\videos
```

Đo riêng đoạn thẳng và đoạn cong (p95 dịch chuyển, số nhảy >15 px, % dòng làn thiếu) cho B0 / P từng khung / P video:

```powershell
.venv\Scripts\python.exe scripts\eval_lane_variants.py --workers 4
# → data_linh/output/nhan_tao_straight_vs_curve.csv (p95, nhảy, thiếu dòng, acc@5)
```

Chạy 6 clip một lần — trong UI bấm **Chọn nhiều video…**, danh sách mở ra với 6 clip đầu được chọn sẵn, chọn thêm/bớt rồi bấm **Chạy**. Trạng thái hiện ở thanh dưới; kết quả ghi vào `output/batch/`.

Hoặc chạy bằng dòng lệnh (video so sánh + bảng tổng hợp):

```powershell
.venv\Scripts\python.exe scripts\run_lane_batch.py --count 6
# → data_linh/output/batch/*.mp4 + batch_summary.csv
```

Đây là dữ liệu tổng hợp để kiểm tra độ bền và demo, **không dùng** cho E1–E4 (đề yêu cầu ảnh thật).

## Kết quả trên clip cua gắt

1199 khung, đo dịch chuyển thân làn giữa các khung:

| Phương pháp | p95 dịch chuyển | Số lần nhảy >15 px | Dòng làn thiếu |
|---|---:|---:|---:|
| B0 | 82,5 px | 718/1198 | 0,13 % |
| P từng khung | 57,3 px | 701/1198 | 0,00 % |
| P video (bám vạch) | **8,6 px** | **108/1198** | 0,61 % |

Video so sánh: `output/udacity_harder_challenge_tracking.mp4` (B0 trái, P video phải).

## Clean demo video

`videos/culane_clean_eval.mp4` — 357 frame EVAL của `datasets_2.1/culane_clean`, 640×360, 5 FPS. Dựng bằng:

```bash
.venv/bin/python scripts/linh/make_clean_demo_video.py --manifest datasets_2.1/culane_clean/manifest.csv --split eval --output data_linh/videos/culane_clean_eval.mp4
```

Chọn package `linh_` và video này trong Lane Demo để xem B0 | Linh selector.
