#ComputerVision

> [!quote]
> - Bài báo dùng pipeline ***CV cổ điển*** gần với `src/lane_curvature` của Đức
> - Chỉ ghi bài ***đã mở đọc toàn văn*** (01/12/2026); số liệu ghi rõ bảng / mục

# Đã đọc
| Bài | Link | Đọc từ |
|---|---|---|
| ***Aly 2008*** – Real time Detection of Lane Markers in Urban Streets (IEEE IV) | [arXiv 1411.7113](https://arxiv.org/abs/1411.7113) | PDF arXiv |
| ***Haloi & Jayagopi 2015*** – A Robust Lane Detection and Departure Warning System | [arXiv 1504.07590](https://arxiv.org/abs/1504.07590) | PDF arXiv |
| ***Ozgunalp et al. 2019*** – Robust Lane Marking Detection ... Drivable Area Segmentation and Extended SLT | [arXiv 1911.09054](https://arxiv.org/abs/1911.09054) | PDF arXiv |
| ***Kuo, Lu, Yang 2019*** – On the Image Sensor Processing for Lane Detection and Control ... (Sensors 19:1665) | [MDPI](https://www.mdpi.com/1424-8220/19/7/1665) | PDF MDPI |
| ***Yoo & Kim 2021*** – hat filter thích nghi + đồ thị -> đoạn thẳng LaLi (Sensors) | [PMC8271487](https://pmc.ncbi.nlm.nih.gov/articles/PMC8271487/) | HTML PMC |
| ***Zhang, Liu, Jiang 2023*** – Lane Detection Algorithm in Curves Based on Multi-Sensor Fusion (Sensors 23:5751) | [MDPI](https://www.mdpi.com/1424-8220/23/12/5751) | PDF MDPI |

- Bỏ: Jung & Kelber 2004 (mô hình thẳng–parabol), López 2010 (ridge + RANSAC), Liu et al. 2011/2012 -> ***không mở được toàn văn*** (paywall / 404)

# Từng bài
## Aly 2008
- IPM (cần pitch, yaw, độ cao, tiêu cự) -> lọc Gaussian 2D (đạo hàm bậc 2 theo x, làm mượt theo y) -> giữ quantile 97,5% -> Hough đơn giản = tổng theo cột -> RANSAC đường thẳng trong cửa sổ -> RANSAC Bezier bậc 3 -> hậu xử lý
- Điểm spline: $\text{score} = s(1 + k_1 l' + k_2 \theta')$ -> ***phạt spline ngắn và cong***; kiểm hình học: spline quá cong / quá ngắn -> ***thay bằng đường thẳng***
- Số liệu (Bảng II, 2-lanes): đúng 96,34%, FP 11,57%; cordova2 FP 38,38% (lề đường, mặt trời)
- Lỗi bài ghi: vạch dừng, vạch qua đường, chữ trên đường, lề đường, xe

## Haloi 2015
- giới hạn chân trời -> IPM sửa đổi (không cần nội tham số) -> Lab + bất biến chiếu sáng -> lọc steerable bậc 2 + 4 -> ngưỡng thích nghi -> RANSAC bậc 3 $Y = y_0 + aX + bX^2 + cX^3$ -> GMM vùng đường
- Số liệu (Bảng I): Caltech 97,14% đúng, FP 4,17%; KITTI 94,26%; đường Ấn Độ 90,58%, FP 12,37%
- ***Không*** tách theo độ cong

## Ozgunalp 2019
- v-disparity (stereo) -> mặt nạ vùng đường -> BEV -> SLT mở rộng (tối–sáng–tối + hai mép song song, Sobel) -> Hough 1D (hướng toàn cục từ histogram) -> ROI 40 px -> khớp parabol robust (IRLS)
- Số liệu: 91% trên một chuỗi KITTI
- Lỗi bài ghi (Hình 3e, 3f): ***độ cong cao + nhiều nhiễu mặt đường***, ảnh bão hoà

## Kuo 2019
- IPM -> ngưỡng theo histogram ($q$) -> tổng cột nửa dưới -> 2 đỉnh $x_L, x_R$ -> 2 cửa sổ -> đường thẳng -> RANSAC parabol: chia cửa sổ thành đoạn, ***mỗi đoạn lấy 1 điểm***, chấm bằng tổng cường độ
- Số liệu: ***xe mô hình 1/10***, cua R = 99 cm; sai số 2,54% / 3,37% / 4,41% (thẳng / cua / thẳng)

## Yoo 2021
- cân bằng histogram -> ***hat filter bề rộng thích nghi theo hàng*** (trên ảnh gốc, ***không IPM***) -> NMS -> đồ thị (nút = điểm, cạnh = tìm láng giềng) -> đồ thị con liên thông -> đoạn thẳng LaLi -> phát hiện làn VPR
- Số liệu (Bảng 3, Caltech, Both): LaLi+VPR 96,40 / 88,55 / 92,14 / 98,49; Aly HT+RANSAC 91,60 / 75,73 / 92,43 / 92,46 (biên phải cordova2 ***61,33***)
- Lỗi bài ghi: vạch mảnh 1–2 px -> tách thành nhiều LaLi

## Zhang 2023
- biến đổi phối cảnh 4 điểm -> nhị phân -> histogram tìm cửa sổ đầu -> 9 cửa sổ trượt -> bình phương tối thiểu; cải tiến: góc lái dự đoán tâm cửa sổ, camera đôi định vị cửa sổ đầu
- Số liệu (Prescan): cửa sổ trượt truyền thống ổn ở R = 120 m, ***gãy ở R = 40 m*** khi vạch đứt; tâm dự đoán sai ≤ 4 px (Bảng 4–6)

# Đo trên CULane (1000 ảnh, `scripts/hao_paper_breakpoints.py`)
| Cơ chế | Gần thẳng | Cong nhẹ | Cong rõ |
|---|---|---|---|
| W: điểm nhãn ngoài ±13 px quanh đường thẳng khớp nhãn (y ≤ 270) | 0% | 0% | 0% |
| G: cửa sổ trượt theo dốc, lệch > 5 px qua khoảng trống 25 px | 0,4% | 8,0% | 50,7% |
| L: đường thẳng tốt nhất sai > 5 px | 0% | 2,6% | 40,9% |
| ***D: đường dẫn của Đức lệch nhãn > 13 px tại y = 270*** | ***41,5%*** | ***38,1%*** | ***45,3%*** |

- ***Kết luận:*** độ cong không đẩy nhãn ra khỏi cửa sổ trong vùng $y \le 270$; ~40% biên bị đường dẫn ***bám nhầm vạch*** ở mọi tầng -> nút thắt là ***chọn đúng vạch***, chưa phải mô hình cong
