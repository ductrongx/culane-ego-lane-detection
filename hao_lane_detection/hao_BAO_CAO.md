#ComputerVision 

> [!quote]
> - Tìm ***hai biên làn*** của xe đang chạy trên ảnh dashcam, thách thức C = ***độ cong*** (hướng của Đức, `src/lane_curvature`)
> - Pipeline của Hạo ***v0.2*** = giữ bước tìm vạch + bước khớp đường của Đức, thay phần giữa bằng ***nối sợi + chọn cặp***, thêm ***tiếp tuyến*** cho vùng sát nắp xe
> - ***Chế độ video*** (v0.3 -> v0.5): cộng dồn bằng chứng qua khung, nhớ cặp của khung trước, nhìn tới sát nắp xe để đường ***cong theo khúc cua*** -> chỉ đo được ***độ ổn định*** (video không nhãn)
> - Sắp theo cấu trúc báo cáo trong `docs/Computer_Vision 32.pdf` (hướng dẫn bài tập lớn)

# Đặt vấn đề
- **Tác vụ:** ảnh camera trước xe -> vị trí x của biên trái và biên phải ở 22 hàng y = 215..320 (ảnh 640×360)
- **Động lực:** giữ làn, cảnh báo lệch làn -> phải bám đúng vạch cả ở ***khúc cua***
- **Thách thức C:** ***độ cong*** của làn trong ảnh, đo bằng sagitta (dưới)
- **Hạn chế F của cách thông thường:** đường dẫn thẳng + khớp thẳng -> ở cua rõ chỉ ***38,9%*** điểm đúng (Đức B0) so với 52,9% ở gần thẳng
- **Giả định thu hẹp:** một camera CULane cố định, ban ngày phần lớn, chỉ làn đang chạy, chỉ vùng y 215..320
> [!note] Sagitta (độ cong) của Đức
> $$
> x_\text{giữa}(t) = \tfrac{1}{2}(x_L + x_R) \approx a t^2 + b t + c, \quad C = \lvert a \rvert, \quad t \in [-1, 1]
> $$
- $t$ : hàng 215 -> −1, hàng 320 -> 1
- $C < 1.5$ ***gần thẳng*** -> $1.5 \le C < 3.5$ ***cong nhẹ*** -> $C \ge 3.5$ ***cong rõ***

# Dữ liệu
| | ***CULane (chấm điểm)*** | ***OpenLane*** | ***TuSimple*** | ***DNIT/IRD (nhóm)*** |
|---|---|---|---|---|
| Ảnh dùng | 600 DEV + 400 EVAL | 32 / 240 | 147 / 150 | 1008 / 2321 |
| Clip | 269 DEV, 188 EVAL (tách hẳn) | 23 | 147 | 10 |
| Vạch thấy được | 67% | 52% | 33% | 26% |
| Dùng để | ***DEV / EVAL chính*** | xem, chưa chấm | xem | không hợp ROI |
- Tầng EVAL: 134 / 133 / 133 ảnh (134 / 88 / 49 clip)
- Nhãn: tọa độ `.lines.txt` của CULane, chọn hai biên gần tâm ảnh -> script `scripts/06_prepare_culane.py` của Đức
- Giấy phép: CULane ***phi thương mại, cấm phân phối lại*** -> ảnh không lên git, chỉ có script tải
- Ảnh mẫu mỗi tầng: notebook, mục ***Dữ liệu và phân tầng***
## Video (chế độ video, không nhãn)
| Video | Nguồn | Cảnh | Khung | `bottom_y` |
|---|---|---|---|---|
| `day1`, `day2_overpass`, `night_rain` | comma2k19 [10] (MIT) | cao tốc 280 California; ngày / cầu vượt / đêm mưa | 3 × 1200, 20 fps, 1164×874 | 265 |
| `project`, `challenge`, `harder_challenge` | video thử có trong repo nhóm [11] | cao tốc / cao tốc mặt đường 2 màu / đèo cua gắt, bóng cây, lóa | 1260 / 485 / 1199, 25–30 fps, 1280×720 | 325 |
- Mọi khung thu về 640×360 như CULane; `bottom_y` = hàng cuối ngay trên nắp xe, ***đặt tay theo camera*** trước khi chạy
- comma2k19: chỉ tải 3 đoạn 1 phút (đọc từng file trong ZIP bằng HTTP Range), không tải cả bộ ~100 GB
- Video ***không*** lên git (`data/` bị bỏ qua)

# Công trình liên quan
| Bài | Pipeline | Lấy gì | Làm khác |
|---|---|---|---|
| ***Aly 2008*** [1] | IPM -> Gaussian đạo hàm 2 -> Hough tổng cột -> RANSAC spline | không lấy | hàm điểm phạt spline cong -> thiên vị đường thẳng ở cua |
| ***Haloi 2015*** [2] | IPM -> steerable filter -> RANSAC bậc 3 | ý ***hướng của điểm*** (để dành) | làm bằng structure tensor trong lớp |
| ***Ozgunalp 2019*** [3] | SLT -> Hough 1D -> ROI 40 px -> parabol IRLS | ý ***ràng buộc hai biên song song*** | thành điểm cặp có phạt bề rộng / tâm |
| ***Kuo 2019*** [4] | IPM -> histogram cột -> RANSAC parabol theo đoạn | ý ***mô hình làn song song*** | – |
| ***Yoo 2021*** [5] | hat filter theo hàng -> ***nối điểm giữa các hàng*** (đồ thị) | ý ***nối điểm thành chuỗi*** + NMS | nối tham lam từ dưới lên thay cho đồ thị con liên thông |
| ***Zhang 2023*** [6] | cửa sổ trượt; góc lái dự đoán tâm cửa sổ | ý ***dự đoán vị trí hàng kế*** | dùng ***điểm tụ*** học từ DEV thay góc lái |
- Baseline = pipeline B0 / P của ***Đức*** (`src/lane_curvature`) -> tham chiếu [1] cho đáp ứng định hướng + giả thuyết đường thẳng
- Ghi chú từng bài, số liệu bài báo: `literature/survey.md`

# Phân tích thách thức
Baseline Đức trên EVAL (Acc@5):

| | Gần thẳng | Cong nhẹ | Cong rõ |
|---|---|---|---|
| ***Đức B0*** | 52,9 | 57,7 | 38,9 |
| ***Đức P*** | 51,9 | 57,0 | 39,9 |

- Ảnh hỏng tiêu biểu: notebook, mục ***E1***; số đo cơ chế: `scripts/hao_paper_breakpoints.py`
- Đo cơ chế trên 1000 ảnh (chỉ hình học nhãn, trừ D):
	- điểm nhãn ra ngoài cửa sổ ±13 px vì cong: ***0%*** mọi tầng
	- đường thẳng tốt nhất sai > 5 px: 0 / 2,6 / ***40,9%***
	- ***D: đường dẫn bám nhầm vạch*** (lan can, xe, vạch làn khác): 41,5 / 38,1 / 45,3% -> ***không*** phụ thuộc độ cong
- ***E1 oracle***: chỉ đúng vạch -> B0 73,6 / 77,9 / 58,1 (+20 điểm mọi tầng); đường dẫn cong không giúp thêm
	- sai còn lại dồn vào ***vùng y > 270*** (nắp xe, phải kéo dài): cong rõ chỉ 36% điểm đúng
- -> F có hai phần: ***chọn nhầm vạch*** (mọi tầng) + ***kéo dài sai ở cua*** (tăng theo C)
![E1](experiments/e1_oracle_guide/results/acc5_by_tier.png)

# Cơ sở lý thuyết
## Nối sợi + chọn cặp (sửa chọn nhầm vạch)
- Đức: ***bỏ phiếu đường thẳng mạnh nhất*** -> vật sáng mạnh (lan can) thắng
- Hạo: nhặt điểm trước -> nối thành ***sợi*** -> chọn ***cặp*** hợp hình học làn -> lan can không cách vạch kia đúng một bề rộng làn -> bị phạt
> [!note] Điểm cặp (hàm năng lượng)
> $$
> \text{score} = S_L + S_R - \alpha\left(z_w^2 + z_m^2\right), \quad z = \frac{\text{giá trị} - \text{trung vị DEV}}{\text{IQR}/1.35}
> $$
- $S$ : tổng trọng số điểm của sợi -> bằng chứng ảnh
- $z_w$ : lệch bề rộng làn ở y 270 (kỳ vọng ~187 px), $z_m$ : lệch tâm làn
- ràng buộc cứng: biên trái nghiêng "/", biên phải nghiêng "\" ($m_L < 0 < m_R$)

## Tiếp tuyến (sửa kéo dài ở cua)
- Ngoài đời: khúc cua lệch $X = \kappa Z^2/2$ -> chiếu lên ảnh $\Delta x \propto 1/(y - y_h)$ -> ***cong mạnh ở xa, gần như thẳng ở sát xe***
- Parabol khớp ở y ≤ 270 rồi kéo dài -> ***vọt*** ở sát xe
> [!note] Tiếp tuyến tại y = 270
> $$
> x(y) = x(270) + x'(270)\,(y - 270), \quad y > 270
> $$
- $x'(270)$ : độ dốc của đường P đã khớp, sai phân lùi 5 px

## Dự đoán điểm gãy (viết trước E4)
- Bẻ cong đúng phối cảnh, giả sử tìm điểm hoàn hảo: thẳng / parabol sai từ ***s ≈ 3,5***; parabol + tiếp tuyến chịu tới ***s ≈ 12–16***
- Mức tính mới (thang trong hướng dẫn): ***mức 2*** (kết hợp + chuyển ngữ cảnh có lập luận) + một phần ***mức 3*** (dự đoán định lượng điểm gãy rồi kiểm chứng ở E4)

# Phương pháp
```
ảnh -> ① ridge (Đức) -> ② đỉnh + nối sợi (Hạo) -> ③ chọn cặp (Hạo) -> ④ khớp P (Đức) + tiếp tuyến (Hạo) -> ⑤ Acc@5
```
- **① tìm vạch:** $\text{ridge}(x) = I(x) - \max(I(x-d), I(x+d))$, $d \in \{2,4,7,10\}$, nhân mặt nạ HSV trắng / vàng, tắt y > 270
- **② đỉnh:** max cục bộ ±4 px, ridge ≥ 6 -> ***NMS***
- **② nối sợi:** từ y 270 lên 215; dự đoán hàng kế = ngoại suy thẳng 2 điểm cuối (sợi 1 điểm -> hướng về điểm tụ); ghép tham lam nếu lệch ≤ 5 px; khoảng trống ≤ 3 hàng
- **③ chọn cặp:** thử mọi cặp trái / phải, lấy điểm cao nhất; không có cặp hợp lệ -> dùng lại `observe` của Đức
- **④ khớp:** B0 / B1 / P của Đức (IRLS Huber 3 px; P chọn thẳng / cong bằng bỏ một dải hàng) -> vùng y > 270 thay bằng ***tiếp tuyến***
- Code: `hao_pipeline.py` (v0.2 = `HaoLaneDetectorV01(curve_link=False, term_weights=(1, 1, 0))` + `tangent_extension`)
## Chế độ video (v0.3 -> v0.5)
```
khung t -> ① ridge (+ cộng dồn) -> ② nối sợi -> ③ chọn cặp (+ kỳ vọng từ khung t−1) -> ④ khớp từng biên -> đường
```
- **v0.3 – cộng dồn ridge** (`accumulate_ridge`): vạch giữ vị trí ngang qua khung, đoạn đứt trôi dọc -> nối lại
> [!note] Cộng dồn có suy giảm
> $$
> \tilde R_t = \max\left(R_t,\ \lambda \tilde R_{t-1}\right), \quad \lambda = 0.9 \ (\text{nửa đời} \approx 0.33\ \text{s ở 20 fps})
> $$
- **v0.4 – nhớ cặp khung trước** (`HaoLaneTrackerV04`): thêm vào điểm cặp
> [!note] Kỳ vọng theo thời gian
> $$
> \text{score} = S_L + S_R - \alpha\left(z_w^2 + z_m^2\right) - \alpha \sum_{s \in \{L, R\}} \left(\frac{x_s - x_s^{t-1}}{\sigma_t}\right)^2, \quad \sigma_t = 10\ \text{px}
> $$
	- ***cổng*** ±30 px quanh vị trí khung trước (như cổng ±5 px ở ②, nhưng theo thời gian); không còn cặp -> ***giữ*** đường cũ ≤ 10 khung -> quá hạn: bỏ kỳ vọng, chọn lại tự do
- **v0.5 – lưới hàng theo camera** (`video_rows`, `ridge_on_rows`, `fit_boundary`):
	- ①② chạy trên y = 215, 220, …, `bottom_y` (Udacity 325 -> 23 hàng thay vì 12); `ridge_on_rows` = đúng công thức `ridge_response` của Đức, bỏ chặn y > 270
	- ④ khớp ***từng biên***: IRLS Huber 3 px (`robust_fit` của Đức); ***thẳng hay parabol*** chọn bằng kiểm chứng chéo trên điểm của sợi (bỏ lần lượt 1 trong 4 dải hàng); parabol nếu sai số dải bị bỏ nhỏ hơn thẳng ≥ 0,5 px
	- ngoài khoảng hàng sợi phủ -> ***tiếp tuyến*** tại đầu mút (cả trên lẫn dưới)
- Lưới mặc định = lưới Đức -> v0.2 cho CULane ***không đổi*** (chạy lại sau refactor ra đúng 63,53 / 65,14 / 46,84)
- Code: `hao_pipeline.py`; chạy video: `experiments/e5_video_temporal/hao_run_e5.py`

# Kiến thức CV
| Bước | Kiến thức | Chương | Lab đã làm |
|---|---|---|---|
| thu ảnh, cắt ROI | ***biến đổi hình học*** | Ch.2 | – |
| mặt nạ HSV | ***toán tử điểm*** | Ch.2 | – |
| làm mượt Gauss | ***lọc tuyến tính*** | Ch.2 | `gaussian_blur` (Harris) |
| ridge | lọc phi tuyến, họ ***top-hat*** | Ch.2 | – |
| đỉnh mỗi hàng | ***NMS*** | Ch.3 | `nms_2d`, ANMS |
| nối sợi | ***region growing*** theo hàng, ***edge linking*** | Ch.4, Ch.3 | `region_growing`, `srg` |
| điểm tụ, phép bẻ phối cảnh | ***hình học phối cảnh***, camera lỗ kim | Ch.2, Ch.3 | – |
| khớp thẳng / parabol | ***khớp mô hình bền*** (Huber, họ RANSAC) | Ch.3 | – |
| điểm cặp | ***năng lượng*** = bằng chứng ảnh + ràng buộc hình dạng, như ***snake*** | Ch.4 | – |
| tiếp tuyến | xấp xỉ bậc 1 (đạo hàm) | – | – |
| cộng dồn ridge (video) | lọc ***max*** theo thời gian (giãn nở hình thái 1D trên trục t) có suy giảm | Ch.2 | – |
| nhớ cặp khung trước (video) | ***theo vết***: cổng + phạt lệch dự đoán (như ② nhưng theo thời gian) | Ch.4 | – |
| chọn thẳng / parabol (video) | ***kiểm chứng chéo*** trên điểm, khớp bền Huber | Ch.3 | – |
## Mức lấy ý từng bước
- ***Lấy nguyên*** = dùng y code / công thức; ***Lấy ý*** = mượn ý tưởng, cài đặt khác; ***Mới*** = Hạo tự đặt

| Bước | Kiến thức CV | Nguồn | Mức | Mình làm khác / cải tiến ở đâu |
|---|---|---|---|---|
| ① tìm điểm vạch | ***Tương phản cục bộ*** (giữa − max hai bên, giống top-hat 1D) + ***không gian màu HSV*** (lọc trắng/vàng) | Đức `ridge_response` | Lấy nguyên | v0 chưa đổi; v1 định thay bằng hat filter bề rộng theo hàng (Yoo 2021) |
| ② tìm đỉnh mỗi hàng | ***Non-maximum suppression*** (đỉnh cục bộ = max trong ±4 px) | Yoo 2021 dùng NMS trên phản hồi hat filter | Lấy ý | Mình dùng `maximum_filter1d`, ngưỡng 6 của Đức |
| ② nối điểm thành sợi | ***Liên kết dữ liệu / theo vết*** (data association): ghép tham lam điểm gần nhất, có ***cổng*** (gate) ±tol | Yoo 2021 (nối điểm giữa các hàng bằng đồ thị láng giềng); Zhang 2023 (cửa sổ trượt từ dưới lên) | Lấy ý | ***Khác:*** Yoo tìm đồ thị con liên thông; mình nối tham lam từng hàng từ dưới lên, cho phép ***khoảng trống ≤ 3 hàng*** (vạch đứt) |
| ② dự đoán vị trí hàng trên | ***Hình học phối cảnh***: đường song song hội tụ về ***điểm tụ***; ngoại suy thẳng từ 2 điểm cuối | Ozgunalp 2019 (hướng toàn cục, đường qua điểm tụ); Zhang 2023 (dự đoán tâm cửa sổ – bằng góc lái) | Lấy ý | ***Cải tiến so với Zhang:*** không cần cảm biến góc lái – sợi 1 điểm hướng về điểm tụ học từ DEV, sợi ≥ 2 điểm ngoại suy từ chính nó |
| ③ chọn biên làn | ***Ràng buộc cặp*** (hai vạch song song, bề rộng làn) | Ozgunalp 2019 (song song, điểm tụ); Kuo 2019 (mô hình làn song song lấy tâm làn) | Lấy ý | ***Mới:*** điểm cặp = độ mạnh − α·(z² bề rộng + z² tâm + z² điểm tụ) |
| ③ kỳ vọng hình học | ***Thống kê bền*** (trung vị, IQR/1,35 ≈ σ) | – | Mới | Học từ ***nhãn DEV***, không đụng EVAL |
| ③ điểm cặp | ***Hàm năng lượng / MAP***: phạt bình phương z ≈ −log Gauss | – | Mới | Thay cho "chọn đường mạnh nhất" (Đức, Aly) – nguyên nhân bám nhầm lan can / xe |
| ④ vẽ đường | ***Bình phương tối thiểu có trọng số lặp*** (IRLS, Huber 3 px); thẳng / parabol | Đức `baselines.py` | Lấy nguyên | – |
| ④ chọn mô hình | ***Kiểm chứng chéo*** (bỏ một dải hàng, chấm phần bị bỏ) | Đức `proposed.py` (P) | Lấy nguyên | – |
| ⑤ chấm | ***Acc@5*** (lệch ≤ 5 px trên 44 điểm) | Đức `metrics.py` | Lấy nguyên | – |

## Chưa lấy (để dành)
| Ý | Bài | Dự định |
|---|---|---|
| hat filter bề rộng thích nghi theo hàng | Yoo 2021 | v1, bước ① |
| SLT "hai mép song song" | Ozgunalp 2019 | loại vệt sáng một mép (bóng, lề) |
| lọc steerable (cho hướng điểm) | Haloi 2015 | loại điểm nằm ngang |
| RANSAC "mỗi đoạn lấy 1 điểm" | Kuo 2019 | cân bằng điểm theo chiều dọc ở bước ④ |
| hàm điểm phạt cong của spline | Aly 2008 | ***không lấy*** – thiên vị đường thẳng ở cua |

# Thiết lập thực nghiệm
- DEV 600 ảnh -> ***mọi*** tham số + kỳ vọng hình học; EVAL 400 ảnh -> chấm
- **Acc@5:** 44 điểm / ảnh, đúng nếu $\lvert x_\text{dự đoán} - x_\text{nhãn} \rvert \le 5$ px, thiếu = sai -> `src/lane_curvature/metrics.py` của Đức
- KTC 95%: ***bootstrap 2000 lần theo clip*** (ảnh cùng clip không độc lập)
- Mỗi thí nghiệm trong `experiments/EXPERIMENTS.md` -> mục ***Kế hoạch*** (dự đoán) viết ***trước***, mục ***Kết quả*** sau
- Tham số khoá: $\alpha = 1$, tol 5 px, khoảng trống 3 hàng, $k_c = 0$ -> `experiments/e2_pipeline_v0/results/locked_params.json`

# Kết quả
## So với baseline (EVAL)
| Acc@5 | Gần thẳng | Cong nhẹ | Cong rõ |
|---|---|---|---|
| ***Đức P*** | 51,9 | 57,0 | 39,9 |
| ***v0*** (nối sợi + cặp) P | 63,7 | 64,8 | 44,4 |
| ***v0.2*** P_tan | ***63,5*** | ***65,1*** | ***46,8*** |
| v0.2 − Đức [KTC] | +11,7 [7,2; 16,4] | +8,1 [3,5; 12,9] | ***+7,0 [2,4; 11,2]*** |
![v0](experiments/e2_pipeline_v0/results/b0_duc_v0_oracle.png)

## E2 khảo sát tham số (DEV)
- $\alpha \in \{0.25, 0.5, 1, 2\}$ × tol $\in \{5, 8, 12\}$ × khoảng trống $\in \{3, 6\}$ -> tol 5 tốt nhất; $\alpha$ ít nhạy (0,5–2 cách nhau < 1 điểm)
- $k_c$ (phạt "hai vạch cong cùng kiểu") $\in \{0, 0.5, 1\}$ -> > 0 làm tụt ~8 điểm -> loại; lý do: độ cong trái / phải trong ảnh chỉ tương quan 0,43 (phối cảnh)
- Ảnh trung gian từng bước + ảnh từng tham số: `notebooks/hao_08_lane_curvature.ipynb`

## E3 ablation (v0, B0, chênh so với đầy đủ)
| Tắt | Gần thẳng | Cong nhẹ | Cong rõ |
|---|---|---|---|
| ***chọn cặp*** | −25,8 | −24,5 | −12,0 |
| phạt bề rộng | −24,5 | −22,5 | −14,6 |
| phạt tâm | −3,3 | −3,7 | −4,1 |
| phạt điểm tụ | −0,4 | +0,6 | +1,2 (không ý nghĩa) |
| nối qua khoảng trống | −0,7 | −0,8 | −1,5 (không ý nghĩa) |
- chọn cặp ***chịu lực***, nhưng tác dụng ***giảm theo độ cong*** -> nó xử lý chọn nhầm vạch, chưa phải độ cong
- thành phần cong (v0.1): nối parabol ***hại*** (−2,5 cong rõ) -> bỏ; tiếp tuyến ***giúp*** (+1,3 [0,1; 2,3]) -> giữ; xác nhận trên DEV -> ***v0.2***
![E3](experiments/e3_ablation_v0/results/ablation.png)

## E4 điểm gãy
- ***Phép bẻ của Đức*** $\Delta x = d(t^2 - 1)$: cong đều cả vùng sát xe, uốn luôn nắp capo -> tiếp tuyến ***hại*** -> ngược với ảnh thật -> ***không dùng***
- ***Phép bẻ phối cảnh*** (Hạo) $\Delta x = A/(y - y_h)$, $y_h$ = 168,77, chọn $A$ để thêm đúng sagitta $s$

| s | Đức P | v0.2 P | v0.2 P_tan |
|---|---|---|---|
| 0 | 58,8 | 72,4 | 73,0 |
| 3,5 | 52,6 | 59,7 | 60,7 |
| 5 | 47,2 | 50,6 | 53,1 |
| 8 | 43,9 | 45,9 | ***50,8*** |
| 12 | ***39,8*** | 34,1 | 37,8 |
| 20 | ***32,9*** | 20,9 | 23,1 |
- gãy (tụt ≥ 10 điểm): v0.2 ***s = 3,5***, Đức s = 5 -> trùng chỗ ảnh thật bắt đầu tụt (sagitta 3,5–5)
- tiếp tuyến dương ở mọi mức, lớn nhất +4,9 (s 8), +10,6 ở vùng sát xe
- từ ***s ≈ 12***: v0.2 tụt ***dưới*** Đức
![E4](experiments/e4_breakpoint_v0_2/results/perspective_sweep.png)

## E5–E7 chế độ video (không nhãn, EXPLORATORY)
- Thước đo ***độ ổn định*** (không cần nhãn): % khung mất đường; số lần ***nhảy*** (x ở y = 270 đổi > 20 px giữa hai khung); % biên parabol; ***độ vồng*** = max |x − dây cung| trên khoảng vẽ
- Các bản chạy ***song song trên cùng khung***; tham số chọn trước, không dò; kế hoạch + dự đoán từng thí nghiệm: `experiments/EXPERIMENTS.md`

| Video | % mất đường v0.2 -> v0.3 -> v0.4 -> v0.5 | nhảy > 20 px v0.2 -> v0.3 -> v0.4 -> v0.5 |
|---|---|---|
| day1 | 86,3 -> 0,7 -> 0,6 -> ***0,3*** | 17 -> 2 -> 0 -> ***0*** |
| day2_overpass | 62,2 -> 7,3 -> 6,6 -> ***1,3*** | 39 -> 32 -> 8 -> 13 |
| night_rain | 47,8 -> 0,1 -> 0,2 -> ***0,1*** | 31 -> 23 -> 10 -> ***10*** |
| project | 6,5 -> 1,1 -> 1,0 -> ***0,0*** | 184 -> 23 -> 5 -> ***0*** |
| challenge | 12,8 -> 6,4 -> 3,5 -> ***0,0*** | 170 -> 36 -> 1 -> ***0*** |
| harder_challenge | 9,9 -> 3,1 -> 6,2 -> ***0,0*** | 589 -> 605 -> 93 -> ***72*** |
- **E5 (v0.3):** camera comma2k19 trên bê tông sáng -> ridge 2–8 < ngưỡng 6, vạch đứt cắt 1–2 trong 12 hàng -> sợi < 3 điểm -> v0.2 ***mất đường 48–86%*** khung; cộng dồn ridge đưa về 0,1–7,3%
- **E6 (v0.4):** harder_challenge đủ bằng chứng nhưng ***mỗi khung chọn cặp khác*** -> nhớ cặp khung trước giảm nhảy 605 -> 93 (−85%)
- **E7 (v0.5):** v0.4 chọn ***đường thẳng 95%*** khung trên harder_challenge – vùng tìm chỉ y 215–270 trong khi camera Udacity thấy vạch tới y ≈ 330, y > 270 bị tiếp tuyến ép thẳng

| E7 | % biên parabol v0.4 -> v0.5 | độ vồng trung vị / P95 (px) v0.5 |
|---|---|---|
| harder_challenge | 4,9 -> ***49,7*** | 12,1 / 38,7 |
| project | – -> 34,2 | 3,4 / 11,7 |
| challenge | – -> 24,5 | 0,0 / 14,1 |
| comma2k19 (3 video) | – -> 3,3–9,2 | 0,0 / 1,4–4,2 |
- Đường cong ***nhiều hơn ở video nhiều cua***, vẫn thẳng trên cao tốc thẳng; nhảy ***giảm*** ở 4/6 video (dự đoán ngược lại)
![why_straight](experiments/e5_video_temporal/results/e7_why_straight.png)
![e7](experiments/e5_video_temporal/results/e7_harder_v04_v05.jpg)
- Ảnh trên: harder_challenge 8 s / 28 s / 40 s, trái v0.4, phải v0.5 – 8 s biên phải ***cong theo vạch trắng***; 28 s (lóa kính) ***vẫn vẽ*** dù không thấy đường; 40 s (cua gắt) ***vẫn sai*** – cặp đúng bị luật dấu độ dốc loại

# Thảo luận
- **Dự đoán đúng:** chọn cặp đưa gần thẳng về 62–66% (64,4); tiếp tuyến giúp trên ảnh thật và phép bẻ phối cảnh; điểm gãy s ≈ 3,5–5
- **Dự đoán sai (giải thích được):**
	- nối parabol hại -> parabol qua ≤ 6 điểm sát nhau khuếch đại nhiễu 1–2 px -> nối nhầm (cùng lý do B1 thua B0)
	- "rơi về Đức" tăng ở phép bẻ của Đức -> thực tế v0 ***chọn cặp khác*** thay vì bỏ cuộc
- **Giả định yếu nhất:** ***vùng sát xe gần thẳng*** -> đúng trên ảnh thật, sai trên phép bẻ đều của Đức
- **Giới hạn trên (EXPLORATORY):** ràng buộc dấu độ dốc $m_L < 0 < m_R$
> [!important] Problem
> $$
> \Delta m \approx 2.15\times10^{-4} A, \quad A = s / a_1 \;\Rightarrow\; s > \frac{\lvert m \rvert\, a_1}{2.15\times10^{-4}} \approx 14 \text{ (trái)}, 19 \text{ (phải)}
> $$
- -> biên thật đổi chiều nghiêng, bị loại -> khớp với tụt dưới Đức từ 12–16, rơi về Đức 10% (s 16), 22% (s 20)
- -> ***chưa kiểm chứng riêng*** (cần nới ràng buộc rồi đo lại)
- **Còn yếu:** v0.2 hơn v0 ở cong rõ chỉ +2,4 [−1,5; 5,1] -> chưa có ý nghĩa (49 clip); kỳ vọng hình học học từ camera CULane -> đổi camera có thể gãy
- **Video – xác nhận "đổi camera gãy":** v0.2 trên camera comma2k19 mất đường 48–86% khung; z_w trung vị ≈ 7 (bề rộng làn trong ảnh khác hẳn CULane)
- **Video – ổn định ≠ đúng:** mọi số E5–E7 là ***độ ổn định***; độ đúng chỉ xem bằng mắt vài khung -> cần video có nhãn (TuSimple: 20 khung liên tiếp, nhãn ở khung cuối)
- **Video – còn hỏng:** cua gắt (luật dấu $m_L < 0 < m_R$ – cùng cơ chế giới hạn trên của E4, nay ***thấy trên video thật***); lóa kính vẫn vẽ đường (chưa có "không chắc"); parabol trái có lúc cắt biên phải ở xa
- **Video – tốc độ:** ② nối sợi chiếm 66–69% thời gian; v0.4 ~64 ms/khung (project), ~170–270 ms (harder) -> chưa thời gian thực; lọc dấu độ dốc trước khi ghép cặp: kết quả ***y hệt*** (400/400 ảnh, 300/300 khung), bước ③ nhanh 1,4×

# Kết luận
- Lỗi lớn nhất của baseline ***không phải*** mô hình cong mà là ***chọn nhầm vạch***; lỗi do độ cong nằm ở ***vùng kéo dài sát xe***
- v0.2 thắng Đức có ý nghĩa ở ***cả ba tầng***, gãy ở s ≈ 3,5, giới hạn trên s ≈ 12–14
- Chế độ video: cộng dồn ridge + nhớ cặp khung trước + nhìn tới sát nắp xe -> mất đường gần 0, nhảy giảm mạnh, đường ***cong theo cua*** (parabol 4,9% -> 49,7% trên đèo) – mới đo ***ổn định***, chưa đo ***đúng***
- Hướng mở: ***nới ràng buộc dấu*** (sửa cua gắt, kiểm được trên CULane cong rõ + E4); structure tensor (lab Harris) lọc điểm sai hướng; thử OpenLane (camera khác); video có nhãn (TuSimple)

# Liêm chính khoa học
- Bài báo: chỉ trích dẫn bài ***đã mở đọc toàn văn***; số liệu bài báo ghi rõ bảng / hình trong `literature/survey.md`
- Bỏ vì không mở được toàn văn: Jung & Kelber 2004, López 2010, Liu et al. 2011/2012
- Code của Đức: ***chỉ import***, không sửa (`src/lane_curvature`, `experiments/lane_curvature/shared.py`, `e4_breakpoint.py`, `scripts/06_prepare_culane.py`)
- Chạy lại baseline ra ***đúng từng số*** bảng E1 của Đức (52,87 / 57,66 / 38,89)
- CONFIRMATORY vs EXPLORATORY ghi trong mục ***Kết quả*** của từng thí nghiệm (`experiments/EXPERIMENTS.md`)
	- v0.2 = chọn sau khi thấy EVAL của v0.1 -> ***xác nhận lại trên DEV*** theo luật viết trước (`EXPERIMENTS.md`, mục v0.1, phụ lục Kế hoạch)
	- cơ chế ràng buộc dấu = suy ra ***sau*** khi thấy số E4
- Protocol viết trước khi chạy nhưng ***chưa*** khoá bằng commit riêng -> thời điểm chỉ có trong lịch sử làm việc
- Hệ số $y_h$, bề rộng, tâm: học từ nhãn ***DEV***, không đụng EVAL
- Video (E5–E7): ***EXPLORATORY*** – đã xem chẩn đoán trên chính các video trước khi thiết kế cách sửa; tham số ($\lambda$, $\sigma_t$, cổng, N, `bottom_y`, 4 dải, 0,5 px) ***chọn trước, không dò***
	- comma2k19 `bottom_y` = 265 theo kế hoạch; xem hình thì nắp xe ở y ≈ 280 -> để nguyên, không chỉnh sau khi xem
	- 3 video Udacity lấy từ repo nhóm [11]; ***chưa tự kiểm*** nguồn gốc gốc của video

# Chạy lại
```shell
.venv/bin/python scripts/06_prepare_culane.py      # Đức: tải CULane -> data_2/
# chuyển data_2/{dev,eval,manifest.csv} -> hao_lane_detection/data/culane/
.venv/bin/python -I hao_lane_detection/experiments/e1_oracle_guide/hao_run_e1.py
.venv/bin/python -I hao_lane_detection/experiments/e2_pipeline_v0/hao_run_v0.py
.venv/bin/python -I hao_lane_detection/experiments/e3_ablation_v0/hao_run_e3.py
.venv/bin/python -I hao_lane_detection/experiments/v0_1_curvature/hao_run_v0_1.py   # gồm xác nhận DEV
.venv/bin/python -I hao_lane_detection/experiments/e4_breakpoint_v0_2/hao_run_e4.py       # phép bẻ Đức + phối cảnh
```
- `hao_run_v0.py` dò 24 cấu hình trên DEV -> ~9 phút; các script khác vài phút
```shell
# chế độ video: video vào hao_lane_detection/data/comma2k19_highway/ và data/udacity/
.venv/bin/python -I hao_lane_detection/experiments/e5_video_temporal/hao_run_e5.py --variants v0.2,v0.3        # E5 comma2k19
.venv/bin/python -I hao_lane_detection/experiments/e5_video_temporal/hao_run_e5.py --tag e7_comma --variants v0.4,v0.5 --bottom-y 265
U=hao_lane_detection/data/udacity
.venv/bin/python -I hao_lane_detection/experiments/e5_video_temporal/hao_run_e5.py --tag e7_udacity --variants v0.4,v0.5 --bottom-y 325 \
  --video project=$U/project_video.mp4 --video challenge=$U/challenge_video.mp4 --video harder_challenge=$U/harder_challenge_video.mp4
```
- Mỗi lượt video ~5–15 phút; video so sánh ghi vào `to_human/e5/<tag>/` (không lên git)
- Ảnh CULane, CSV từng ảnh ***không*** lên git -> chạy script để tạo lại

# Tài liệu tham khảo
- [1] M. Aly, "Real time detection of lane markers in urban streets," arXiv:1411.7113, 2014. [Online]. Available: https://arxiv.org/abs/1411.7113
- [2] M. Haloi and D. B. Jayagopi, "A robust lane detection and departure warning system," arXiv:1504.07590, 2015. [Online]. Available: https://arxiv.org/abs/1504.07590
- [3] U. Ozgunalp, R. Fan, S. Cheng, Y. Sun, W. Zuo, Y. Zhu, B. Xue, L. Zheng, Q. Liang, and M. Liu, "Robust lane marking detection algorithm using drivable area segmentation and extended SLT," arXiv:1911.09054, 2019. [Online]. Available: https://arxiv.org/abs/1911.09054
- [4] C. Y. Kuo, Y. R. Lu, and S. M. Yang, "On the image sensor processing for lane detection and control in vehicle lane keeping systems," *Sensors*, vol. 19, no. 7, art. 1665, 2019. [Online]. Available: https://www.mdpi.com/1424-8220/19/7/1665
- [5] J. Yoo and D. Kim, "Graph model-based lane-marking feature extraction for lane detection," *Sensors*, vol. 21, no. 13, art. 4428, 2021, doi: 10.3390/s21134428.
- [6] Q. Zhang, J. Liu, and X. Jiang, "Lane detection algorithm in curves based on multi-sensor fusion," *Sensors*, vol. 23, no. 12, art. 5751, 2023. [Online]. Available: https://www.mdpi.com/1424-8220/23/12/5751
- [7] OpenDriveLab, "OpenLane," GitHub repository (CC BY-NC-SA 4.0). [Online]. Available: https://github.com/OpenDriveLab/OpenLane
- [8] Trang bộ dữ liệu CULane. [Online]. Available: https://xingangpan.github.io/projects/CULane.html
	- bài gốc "Spatial As Deep: Spatial CNN for Traffic Scene Understanding", AAAI 2018 -> ***lấy theo `data_2/README.md` của Đức, mình chưa tự mở***
- [9] Đức, `src/lane_curvature`, `docs/lane_curvature_baselines.md`, `docs/lane_curvature_proposed.md` (repo nhóm)
- [10] comma.ai, "comma2k19," GitHub repository (MIT). [Online]. Available: https://github.com/commaai/comma2k19 ; bản Hugging Face: https://huggingface.co/datasets/commaai/comma2k19
	- bài gốc H. Schafer, E. Santana, A. Haden, R. Biasini, "A Commute in Data: The comma2k19 Dataset," arXiv:1812.05752 -> ***mình chưa mở toàn văn***, chỉ đọc README
- [11] Video thử `project_video.mp4`, `challenge_video.mp4`, `harder_challenge_video.mp4` – commit `40ad922` ("add test video") trên `main` của repo nhóm
