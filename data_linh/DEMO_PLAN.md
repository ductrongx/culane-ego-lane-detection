# Kịch bản demo (5–6 phút)

Mục tiêu: cho thấy **B0 (khớp đường thẳng) hỏng khi vào cua, P + tracker bám được**, kèm số đo chứ không chỉ "nhìn thấy đẹp".


## Chuẩn bị trước giờ (5 phút)

```bash
.venv/bin/python scripts/run_lane_demo.py --video data_linh/videos/udacity_harder_challenge.mp4 --tracking
```

- Mở sẵn terminal ở thư mục repo, cỡ chữ lớn.
- Mở sẵn 3 tệp dự phòng (nếu UI lỗi, phát trực tiếp):
  - `data_linh/output/udacity_harder_challenge_tracking.mp4` (cua thật, B0 | P video)
  - `data_linh/output/curves_clear_eval.mp4` (133 ảnh `clear_curve`, B0 | P từng khung)
  - `data_linh/videos/culane_thang_60f.mp4` (đoạn CULane ngắn)
- Không dựa vào mạng: mọi video đã tải sẵn.

## Trình tự

| Thời gian | Nội dung | Việc bấm / nói |
| --- | --- | --- |
| 0:00–0:40 | Bài toán: ước lượng hai biên làn tại 22 hàng 215–320 trên ảnh 640×360; C = đường cong; B0 khớp hai đường thẳng nên sai khi cong | Nói 1 câu về F: "đường thẳng không biểu diễn được độ cong, sai số tăng theo sagitta" |
| 0:40–1:40 | UI: chọn **Video mẫu…** trong ô thả xuống (đã có sẵn clip CULane + Udacity), giới thiệu bố cục B0/P và checkbox theo dõi | Clip CULane **gần thẳng**, chỉ để làm quen giao diện — không dùng chứng minh lỗi đường cong |
| 1:40–3:10 | Clip cua gắt Udacity: P video — **đây mới là phần chứng minh C** | Chỉ vào lúc vào cua: B0 cắt qua vạch, P video giữ biên. Số: p95 **B0 82,5 / P từng khung 57,3 / P video 8,6 px**; nhảy >15 px: **718 / 701 / 108** trên 1198 chuyển khung |
| 3:10–4:10 | Ảnh cong có nhãn (`clear_curve`, 133 ảnh): mở slideshow hoặc vài ảnh trong UI | Số: acc@5 **P 0,520 vs B0 0,389**; endpoint 65,2 vs 108,7 px (cap 50) |
| 4:10–4:50 | Giới hạn, nói thẳng | P từng khung vẫn nhảy gần bằng B0 (701 vs 718) dù sai số p95 thấp hơn — lý do phải có tracker; tracker thiếu 0,61% dòng làn (giữ giả thuyết cũ khi bằng chứng mất) |
| 4:50–5:30 | Kết luận + hướng mở rộng | Tracker là thành phần quyết định khi vào cua; hướng: phát hiện lại khi tracker mất bằng chứng, kiểm tra trên clip đêm/mưa |

## Câu chốt nên thuộc

- "B0 sai có hệ thống khi đường cong, không phải sai ngẫu nhiên: hai đường thẳng không thể khớp cung."
- "P từng khung cải thiện sai số nhưng không ổn định theo thời gian; P video dùng lan truyền quang học + ràng buộc trơn nên giảm p95 từ 82,5 xuống 8,6 px."
- "Đánh đổi: tracker bám chắc hơn nhưng có thể giữ làn cũ 0,61% số dòng khi bằng chứng biến mất."

## Q&A dự kiến

| Câu hỏi | Trả lời ngắn |
| --- | --- |
| Sao không dùng deep learning? | Đề bài chấm kỹ thuật cổ điển + cơ chế; P nối về Ch.2–4 (lọc, biến đổi hình học, phát hiện cạnh). |
| Sao P từng khung tệ hơn B0 ở clip khó? | P chọn giả thuyết theo từng khung, có thể đổi cặp biên; tracker mới là phần xử lý chuyển động. |
| Số liệu lấy ở đâu? | ACC@5 trên 133 ảnh `clear_curve` của EVAL (`data_2/manifest.csv`); p95 trên 1198 chuyển khung clip Udacity. |
| Tracker sai khi nào? | Khi bằng chứng vạch mất quá lâu (che khuất, chói), hoặc đường đổi làn đột ngột; 0,61% dòng thiếu trong clip cua. |
| Chạy lại được không? | Có: `scripts/run_lane_video.py --tracking <video>` và `experiments/lane_curvature/video_diagnostic.py <video> --tracking`. |

## Nếu bị hỏi "cho xem code"

- `src/lane_curvature/proposed.py`: tìm cặp biên theo tâm vạch, ràng buộc độ cong chung.
- `src/lane_curvature/video_follow.py`: lan truyền quang học + DP theo hàng.
- `src/lane_curvature/baselines.py`: B0/B1.
- `experiments/lane_curvature/e1_diagnostic.py`: E1 theo tầng cong.
