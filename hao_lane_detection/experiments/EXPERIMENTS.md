#ComputerVision 

> [!quote]
> - Nhật ký 5 thí nghiệm của hướng lane cong; mỗi mục: ***Kế hoạch*** (viết trước khi chạy) -> ***Kết quả***
> - Script + `results/` tóm tắt nằm trong thư mục cùng tên; tổng hợp: `../hao_BAO_CAO.md`

# E1 Đường dẫn oracle
- thư mục `e1_oracle_guide/` -> chỉ đúng vạch -> lỗi chọn vạch chiếm bao nhiêu

## Kế hoạch (viết trước khi chạy)
> [!quote]
> - ***E1 – đường dẫn oracle***: nếu pipeline của Đức chọn đúng vạch thì điểm tăng bao nhiêu?
> - Viết ***trước khi chạy*** (01/12/2026)

### Câu hỏi
- Đo trước đó: đường dẫn từ ảnh lệch nhãn > 13 px ở ~40% biên, mọi tầng (`literature/survey.md`)
- -> lỗi ***chọn vạch*** chiếm bao nhiêu trong sai số Acc@5 của B0 / B1 / P?

### Thay đổi (chỉ 1 bước)
- Giữ nguyên: `ridge_response`, cửa sổ ±13 px, ngưỡng đỉnh ≥ 6, bộ khớp Huber, B0 / B1 / P (`PConfig()` = λ 2, min_gain 0,018), `lane_metrics`
- Chỉ thay ***đường dẫn*** (guide):

| Biến thể | Đường dẫn | Ý nghĩa |
|---|---|---|
| `image` | `observe` của Đức (từ ảnh) | mốc, phải ra lại số của Đức |
| `oracle_line` | đường thẳng khớp nhãn trên 22 hàng | chọn ***đúng vạch***, vẫn ***thẳng*** |
| `oracle_curve` | chính nhãn | chọn đúng vạch ***và*** đúng độ cong (trần của H1) |

- Nhãn chỉ dùng để ***đặt đường dẫn***; điểm vạch vẫn lấy từ ảnh -> ảnh không có vạch thì vẫn thiếu điểm

### Dữ liệu và thước đo
- EVAL 400 ảnh của Đức (134 / 133 / 133), `hao_lane_detection/data/culane/manifest.csv`
- Acc@5 (sai ≤ 5 px trên 44 điểm), theo tầng; báo thêm nhóm 389 ảnh qua sàng lọc

### Kiểm tra trước khi tin
- `image` phải ra B0 Acc@5 = 52,87 / 57,66 / 38,89% (bảng E1 của Đức); lệch > 0,5 điểm -> dừng, tìm lỗi

### Dự đoán
- `oracle_line`, B0 gần thẳng ***> 80%*** (từ 52,9%) -> lỗi chọn vạch là chính
- `oracle_line`, cong rõ: B0 tăng ít hơn B1 / P vì đường thẳng sai ở 41% biên cong rõ
- `oracle_curve` − `oracle_line` nhỏ ở gần thẳng / cong nhẹ, lớn hơn ở cong rõ (vì W = 0% nên chênh chủ yếu đến từ điểm xa)
- ***Bác bỏ*** nếu `oracle_line` gần thẳng < 65% -> lỗi chính nằm ở bước tìm điểm (ridge / ngưỡng), không phải chọn vạch

## Kết quả
> [!quote]
> - ***E1 – đường dẫn oracle*** trên 400 ảnh EVAL CULane (01/12/2026)
> - CONFIRMATORY: theo ***Kế hoạch*** ở trên; phần "sai còn lại ở đâu" là EXPLORATORY

### Kiểm tra
- `image` ra đúng số của Đức: B0 52,87 / 57,66 / 38,89%, P 51,87 / 57,02 / 39,87% -> code chấm đúng

### Kết quả – Acc@5 (%), EVAL 400 ảnh
| Đường dẫn | Phương pháp | Gần thẳng | Cong nhẹ | Cong rõ | Tất cả |
|---|---|---|---|---|---|
| `image` (Đức) | B0 | 52,87 | 57,66 | 38,89 | 49,81 |
| `image` (Đức) | P | 51,87 | 57,02 | 39,87 | 49,59 |
| `oracle_line` | B0 | ***73,64*** | ***77,89*** | 58,08 | ***69,88*** |
| `oracle_line` | B1 | 54,92 | 61,14 | 52,55 | 56,20 |
| `oracle_line` | P | 71,68 | 77,07 | ***59,06*** | 69,27 |
| `oracle_curve` | B0 | 73,74 | 76,93 | 57,50 | 69,40 |
| `oracle_curve` | P | 71,74 | 76,40 | 58,58 | 68,91 |

- Nhóm 389 ảnh qua sàng lọc: cùng xu hướng (`results/summary.csv`)

### So với dự đoán
- ***đúng*** chọn đúng vạch -> ***+20 điểm ở cả ba tầng*** (B0: +20,8 / +20,2 / +19,2) -> lỗi chọn vạch là ***một nửa*** khoảng cách tới 100%
- ***sai*** dự đoán gần thẳng > 80% -> chỉ ***73,6%*** (vẫn trên mức bác bỏ 65%)
- ***đúng*** `oracle_curve` ≈ `oracle_line` (chênh ≤ 1 điểm, có chỗ còn thấp hơn) -> ***đường dẫn cong (H1) vô ích***, khớp với W = 0%
- ***sai*** dự đoán B1 / P lợi hơn B0 ở cong rõ -> P chỉ hơn B0 1 điểm, B1 còn ***thua*** B0

### Sai còn lại nằm ở đâu (EXPLORATORY, B0)
| Đường dẫn | Tầng | Hàng có tín hiệu (y ≤ 270) | Hàng ngoại suy (y > 270) | Thiếu |
|---|---|---|---|---|
| `image` | gần thẳng | 59,6 | 44,7 | 1,1 |
| `oracle_line` | gần thẳng | ***81,3*** | 64,4 | 4,5 |
| `oracle_line` | cong nhẹ | ***87,5*** | 66,3 | 4,1 |
| `oracle_line` | cong rõ | 76,7 | ***35,8*** | 7,5 |

- Hàng y > 270: Đức ***tắt tín hiệu*** (nắp xe) -> mô hình phải kéo dài 10 hàng không có dữ liệu
- Cong rõ: kéo dài sai nặng nhất (35,8%) -> ***đây mới là chỗ độ cong thật sự gây hại***
- B1 thua B0: khớp parabol trên 12 hàng ngắn rồi kéo dài -> sai số bậc 2 phóng to ở đầu mút

### Bức tranh mới về lỗi của pipeline Đức (gần thẳng, B0)
- 100 − 52,9 = 47 điểm sai
  - ~21 điểm: ***chọn nhầm vạch*** (E1)
  - phần lớn còn lại: ***ngoại suy vùng sát xe*** + điểm vạch thiếu (`missing` 4,5%)

### Next (đề xuất)
- ***E2***: chọn cặp đường dẫn (top-k + ràng buộc bề rộng làn) -> lấy lại phần +20 điểm mà không cần nhãn
- ***E3***: sửa vùng ngoại suy -> (a) mở tín hiệu xuống 290–300 ở ảnh không có nắp xe, (b) kéo dài bằng đường thẳng tiếp tuyến thay vì parabol
- ***Bỏ*** H1 (đường dẫn cong)

# E2 Pipeline v0
- thư mục `e2_pipeline_v0/` -> nối sợi + chọn cặp, dò tham số trên DEV

## Kế hoạch (viết trước khi chạy)
> [!quote]
> - ***E2 – pipeline của Hạo v0***: thay bước ② gom điểm + ③ chọn vạch của Đức bằng ***nối sợi + chọn cặp***
> - Viết ***trước khi chạy*** (01/12/2026)

### Câu hỏi
- E1: chỉ đúng vạch -> B0 +20 điểm. Không dùng nhãn, chọn cặp theo hình học làn có lấy lại được phần đó không?

### Pipeline v0
| Bước | v0 | Nguồn |
|---|---|---|
| ① tìm điểm vạch | `ridge_response` của Đức (giữ nguyên) | Đức |
| ② gom điểm | đỉnh cục bộ mỗi hàng (ridge ≥ 6) -> ***nối từ dưới lên*** thành sợi; dự đoán vị trí hàng trên theo hướng về điểm tụ | mới (ý Yoo 2021, Zhang 2023) |
| ③ chọn biên làn | ***chọn cặp*** sợi trái / phải tối đa: độ mạnh − α,(phạt bề rộng + phạt tâm + phạt điểm tụ) | mới (ý Ozgunalp 2019, Kuo 2019) |
| ④ vẽ đường | B0 / B1 / P của Đức (giữ nguyên) | Đức |

> [!note] Điểm cặp
> $$
> \text{score} = S_L + S_R - \alpha\left[z_w^2 + z_m^2 + z_v^2\right], \quad z = \frac{\text{giá trị} - \text{trung vị DEV}}{\text{độ rộng DEV}}
> $$
- $S$ = tổng trọng số điểm của sợi; $w$ = bề rộng làn ở y = 270; $m$ = tâm làn ở y = 270; $v$ = hàng điểm tụ của hai đường
- Kỳ vọng (trung vị, IQR/1,35) lấy từ ***nhãn DEV***; không có cặp hợp lệ -> dùng lại `observe` của Đức

### Dò tham số (chỉ DEV 600 ảnh)
- $\alpha \in \{0.25, 0.5, 1, 2\}$, sai lệch nối tol $\in \{5, 8, 12\}$ px, khoảng trống tối đa $\in \{3, 6\}$ hàng
- Chọn cấu hình có B0 Acc@5 trung bình 3 tầng cao nhất trên DEV -> ***khoá*** -> chạy EVAL ***một lần***

### Thước đo
- Acc@5 trên EVAL 400 ảnh, theo tầng, B0 / B1 / P; thêm D = % biên có vị trí ở y = 270 lệch nhãn > 13 px

### Dự đoán
- B0 gần thẳng: nằm giữa 52,9% (Đức) và 73,6% (oracle), khoảng ***62–66%***
- D giảm từ ~40% xuống ***~25%***
- Cong rõ tăng ít hơn (sợi ngắn hơn ở khúc cua)
- ***Bác bỏ*** nếu B0 EVAL ≤ 52,9% ở gần thẳng -> chọn cặp không hơn bỏ phiếu đường thẳng

## Kết quả
> [!quote]
> - ***E2 – pipeline của Hạo v0*** (nối sợi + chọn cặp), EVAL 400 ảnh CULane (01/12/2026)
> - CONFIRMATORY: theo ***Kế hoạch*** ở trên; tham số khoá trên DEV trước khi chạy EVAL

### Tham số khoá (DEV 600 ảnh)
- $\alpha = 1$, tol nối = 5 px, khoảng trống tối đa = 3 hàng (`results/locked_params.json`)
- Kỳ vọng từ nhãn DEV: bề rộng làn ở y 270, tâm làn, hàng điểm tụ (~169 px)
- DEV B0 trung bình 3 tầng: 53,72% (`results/dev_grid.csv`)

### Kết quả EVAL – B0 Acc@5 (%)
| | Gần thẳng | Cong nhẹ | Cong rõ | Tất cả |
|---|---|---|---|---|
| Đức | 52,87 | 57,66 | 38,89 | 49,81 |
| ***Hạo v0*** | ***64,40*** | ***65,07*** | ***42,75*** | ***57,43*** |
| chỉ đúng vạch (trần E1) | 73,64 | 77,89 | 58,08 | 69,88 |

- P trên v0: 63,72 / 64,78 / 44,43 (57,66); B1 trên v0: 45,42 / 50,99 / 38,65
- Không tìm được cặp -> dùng lại Đức: 1,5% ảnh

### Bám nhầm vạch D (% biên lệch nhãn > 13 px ở y 270, EVAL)
| | Gần thẳng | Cong nhẹ | Cong rõ |
|---|---|---|---|
| Đức | 36,6 | 31,2 | 41,4 |
| Hạo v0 | ***24,3*** | ***20,7*** | ***33,8*** |

### So với dự đoán
- ***đúng*** gần thẳng 62–66% -> ***64,4%***
- ***đúng*** D ~25% -> 24,3 / 20,7 / 33,8
- ***đúng*** cong rõ tăng ít nhất (+3,9 so với +11,5 ở gần thẳng)
- Lấy lại được: gần thẳng (64,4 − 52,9) / (73,6 − 52,9) ≈ ***56%*** phần trần; cong nhẹ ≈ 37%; cong rõ ≈ 20%

### Vì sao cong rõ tăng ít
- Kỳ vọng hình học (bề rộng, tâm, điểm tụ) tính từ ***đường thẳng*** khớp sợi -> sợi cong lệch khỏi kỳ vọng nhiều hơn -> dễ bị chọn sai
- Dự đoán vị trí hàng trên bằng ngoại suy ***thẳng*** từ 2 điểm cuối -> tol 5 px làm đứt sợi ở khúc cua -> sợi ngắn
- Vẫn còn lỗi kéo dài vùng sát xe (E1)

### Next
- v0.1: dự đoán hàng trên bằng parabol của sợi (≥ 3 điểm) thay vì thẳng -> sợi cong dài hơn
- v1: thay bước ① (hat filter bề rộng theo hàng)

# E3 Ablation v0
- thư mục `e3_ablation_v0/` -> tắt từng thành phần

## Kế hoạch (viết trước khi chạy)
> [!quote]
> - ***E3 – ablation pipeline v0***, thách thức C = ***độ cong*** (hướng B, Hạo chốt 01/12/2026)
> - Viết ***trước khi chạy***; tham số giữ nguyên bản khoá ở E2 (α 1, tol 5, gap 3)

### Câu hỏi
- Tắt từng thành phần của v0, giữ phần còn lại -> thành phần nào ***chịu lực*** ở tầng ***cong rõ***?
- Hướng dẫn môn học: tắt thành phần được cho là xử lý C mà chỉ số không tụt -> thành phần đó không xử lý C

### Biến thể (EVAL 400 ảnh, B0 và P)
| Mã | Tắt gì | Cách tắt |
|---|---|---|
| `full` | – | v0 như E2 |
| `no_pair` | ***chọn cặp*** | mỗi bên lấy sợi mạnh nhất (trái: dốc âm, phải: dốc dương), không phạt hình học |
| `no_width` | phạt bề rộng làn | hệ số $z_w^2$ = 0 |
| `no_middle` | phạt tâm làn | hệ số $z_m^2$ = 0 |
| `no_vanish` | phạt điểm tụ | hệ số $z_v^2$ = 0 |
| `no_gap` | nối qua khoảng trống vạch đứt | khoảng trống tối đa = 1 hàng |
| `B0` vs `P` | mô hình cong (của Đức) | so B0 (thẳng) với P (chọn thẳng / cong) trên cùng v0 |

- Độ tin cậy: bootstrap 2000 lần theo ***clip video***, khoảng 95% của chênh lệch so với `full`

### Dự đoán
- `no_pair`: tụt ***mạnh*** ở cả 3 tầng, gần thẳng về gần Đức (~53–56%) -> chọn cặp xử lý ***nền lộn xộn***, không riêng độ cong
- `no_vanish`: ở ***cong rõ*** tụt ít hoặc ***tăng nhẹ*** (vì điểm tụ tính từ đường thẳng khớp sợi, sai ở khúc cua); ở gần thẳng tụt
- `no_width`, `no_middle`: tụt vừa, đều các tầng
- `no_gap`: tụt ở mọi tầng (vạch đứt), cong rõ tụt nhiều hơn (sợi vốn đã ngắn)
- P − B0 ở cong rõ: dương nhưng nhỏ (~+1–2), gần thẳng ≈ 0 hoặc âm
- ***Kết luận dự kiến:*** v0 chưa có thành phần nào xử lý độ cong mạnh -> cần v0.1 (nối sợi bằng parabol)

## Kết quả
> [!quote]
> - ***E3 – ablation v0***, C = ***độ cong***, EVAL 400 ảnh (134 / 133 / 133 ảnh; 134 / 88 / 49 clip) – 01/12/2026
> - CONFIRMATORY theo ***Kế hoạch*** ở trên; tham số khoá E2 không đổi
> - Khoảng tin cậy 95% = bootstrap 2000 lần theo ***clip***

### B0 Acc@5 (%)
| Biến thể | Gần thẳng | Cong nhẹ | Cong rõ |
|---|---|---|---|
| Đức | 52,87 | 57,66 | 38,89 |
| ***v0 đầy đủ*** | ***64,40*** | ***65,07*** | ***42,75*** |
| bỏ chọn cặp (`no_pair`) | 38,64 | 40,55 | 30,78 |
| bỏ phạt bề rộng (`no_width`) | 39,87 | 42,62 | 28,16 |
| bỏ phạt tâm (`no_middle`) | 61,06 | 61,40 | 38,64 |
| bỏ phạt điểm tụ (`no_vanish`) | 63,98 | 65,62 | 43,95 |
| bỏ nối qua khoảng trống (`no_gap`) | 63,72 | 64,30 | 41,23 |

### Chênh lệch so với v0 đầy đủ (điểm %, [KTC 95%])
| | Gần thẳng | Cong nhẹ | Cong rõ |
|---|---|---|---|
| `no_pair` | −25,8 [−31,2; −20,1] | −24,5 [−30,4; −18,8] | −12,0 [−17,6; −7,4] |
| `no_width` | −24,5 [−30,6; −18,5] | −22,5 [−28,7; −16,6] | −14,6 [−18,8; −11,0] |
| `no_middle` | −3,3 [−5,8; −1,3] | −3,7 [−5,9; −1,7] | −4,1 [−6,9; −1,7] |
| `no_vanish` | −0,4 [−2,3; 1,5] | +0,6 [−1,6; 2,9] | +1,2 [−1,7; 3,3] |
| `no_gap` | −0,7 [−3,7; 2,4] | −0,8 [−3,2; 1,8] | −1,5 [−4,4; 0,7] |
| ***Đức − v0*** | −11,5 [−15,9; −6,9] | −7,4 [−12,3; −2,4] | ***−3,9 [−8,2; +0,3]*** |
| ***P − B0*** (trên v0) | −0,7 [−1,5; −0,1] | −0,3 [−0,9; 0,1] | ***+1,7 [+0,3; +3,0]*** |

### So với dự đoán
- ***đúng*** `no_pair` tụt mạnh mọi tầng – nhưng ***tụt dưới cả Đức*** (38,6 < 52,9), mạnh hơn dự đoán (~53–56)
  - lấy sợi mạnh nhất không ràng buộc -> gần như luôn là lan can / mép xe; đường dẫn của Đức còn có ràng buộc lưới + ưu tiên vị trí
- ***đúng*** chọn cặp ***chịu lực***, nhưng tác dụng ***giảm dần theo độ cong*** (−26 -> −12) -> nó xử lý nền lộn xộn, không phải độ cong
- Phần chịu lực thật là ***phạt bề rộng làn***; phạt tâm giúp ít (~3–4 điểm); phạt điểm tụ ***không*** chịu lực
- ***đúng*** (hướng) `no_vanish` ở cong rõ +1,2 – đúng chiều dự đoán nhưng ***không có ý nghĩa thống kê***
- ***sai*** `no_gap`: dự đoán tụt mọi tầng -> thực tế ≈ 0 -> nối qua khoảng trống vạch đứt ***không cần*** với tol 5 px
- ***đúng*** P − B0 ở cong rõ +1,7, có ý nghĩa nhưng ***nhỏ***

### Kết luận cho C = độ cong
- v0 thắng Đức có ý nghĩa ở gần thẳng và cong nhẹ, nhưng ở ***cong rõ KTC chạm 0*** (+3,9 [−0,3; +8,2]) -> ***chưa chứng minh được v0 tốt hơn ở khúc cua***
- Thành phần duy nhất xử lý độ cong có ý nghĩa: ***mô hình cong P của Đức*** (+1,7) -> không phải của Hạo
- => theo tiêu chí môn học, v0 ***chưa*** có thành phần chịu lực cho C = độ cong -> ***cần v0.1***

### Gợi ý v0.1 (từ E1 + E3)
- Bỏ phạt điểm tụ (không chịu lực, còn có thể hại ở cua) -> thay bằng kỳ vọng ***cong*** (hai biên chung hệ số bậc 2)
- Nối sợi bằng ***parabol*** khi sợi ≥ 3 điểm
- Vùng sát nắp xe (E1: cong rõ chỉ 36% điểm đúng ở y > 270) là nơi độ cong gây hại nhất -> kéo dài bằng parabol ***có phạt***

# Thành phần độ cong v0.1 -> v0.2
- thư mục `v0_1_curvature/` -> nối parabol, bỏ điểm tụ, tiếp tuyến, xác nhận DEV

## Kế hoạch (viết trước khi chạy)
> [!quote]
> - ***v0.1***: thêm thành phần xử lý ***độ cong*** vào v0 (C = độ cong, hướng B)
> - Viết ***trước khi chạy*** (01/12/2026)

### Thay đổi so với v0
| Mã | Thay đổi | Bước | Vì sao (số đo) |
|---|---|---|---|
| (a) `curve_link` | sợi ≥ 3 điểm: dự đoán hàng trên bằng ***parabol*** qua ≤ 6 điểm cuối (v0: thẳng qua 2 điểm) | ② | ngoại suy thẳng làm đứt sợi ở cua |
| (b) `no_vanish` | bỏ phạt điểm tụ | ③ | E3: không chịu lực, cong rõ +1,2 (không ý nghĩa) |
| (b2) `curv_term` | thêm phạt $k_c \cdot z_c^2$, $z_c = (a_L - a_R - \text{trung vị}) / \text{độ rộng}$, $a$ = hệ số bậc 2 của sợi trên $t = (y - 242.5)/27.5$ | ③ | thử "hai vạch cong cùng kiểu"; DEV: tương quan $a_L, a_R$ chỉ 0,43 -> ***có thể hại*** |
| (c) `tangent` | hàng y > 270: thay phần kéo dài của mô hình bằng ***tiếp tuyến*** tại y = 270: $x(y) = x_{270} + x'_{270}(y - 270)$ | ④ | E1: vùng y > 270 ở cong rõ chỉ 36% điểm đúng |

- (c) áp lên đầu ra P của Đức -> phương pháp mới ***P_tan***; báo cả B0, P, P_tan

### Dò tham số (chỉ DEV)
- Giữ khoá E2: α 1, khoảng trống 3
- Dò $k_c \in \{0, 0.5, 1\}$, tol $\in \{5, 8\}$ với (a)+(b)+(b2) bật, chọn theo ***P_tan*** trung bình 3 tầng

### Đánh giá (EVAL 400, một lần)
| Biến thể | Gồm |
|---|---|
| `v0` | như E2 |
| `+a` | v0 + nối parabol |
| `+b` | v0 bỏ điểm tụ (+ b2 nếu DEV chọn $k_c$ > 0) |
| `+c` | v0 + tiếp tuyến (đọc ở cột P_tan) |
| `v0.1` | a + b (+ b2) + c |
- KTC 95% bootstrap theo clip, so với v0 và với Đức

### Dự đoán
- (a): cong rõ ***+1 đến +3***, gần thẳng ≈ 0
- (b)/(b2): ≈ 0; nếu DEV chọn $k_c > 0$ thì cong rõ có thể ***tụt***
- (c): tác dụng ***lớn nhất***: cong rõ ***+3 đến +6*** (chỉ ở hàng y > 270), gần thẳng ≈ 0
- v0.1 vs Đức ở cong rõ: ***≥ +6***, KTC không chạm 0
- ***Bác bỏ*** nếu v0.1 cong rõ ≤ v0 + 1 điểm

### Phụ lục – xác nhận trên DEV (viết trước khi chạy, 01/12/2026)
- Sau EVAL thấy (a) hại -> ***không*** chọn bằng EVAL; chọn lại trên ***DEV 600 ảnh***:
  - `v0` (P), `c` = v0 + tiếp tuyến (P_tan), `b+c` = bỏ điểm tụ + tiếp tuyến (P_tan), `a+b+c` = v0.1 (P_tan)
- Luật: cấu hình có ***Acc@5 trung bình 3 tầng cao nhất trên DEV*** -> khoá làm ***v0.2***
- Dự đoán: DEV cũng cho (a) hại -> chọn `b+c`
- Ghi chú trung thực: số EVAL của các cấu hình này đã được xem trước -> báo cáo là ***EXPLORATORY có xác nhận DEV***

## Kết quả
> [!quote]
> - ***v0.1*** – thành phần xử lý độ cong, EVAL 400 ảnh (01/12/2026)
> - CONFIRMATORY theo ***Kế hoạch*** ở trên; phần "bỏ (a)" ở cuối là EXPLORATORY

### DEV (dò, P_tan)
| $k_c$ | tol | Gần thẳng | Cong nhẹ | Cong rõ | TB |
|---|---|---|---|---|---|
| ***0*** | ***5*** | 56,6 | 56,8 | 47,4 | ***53,6*** |
| 0 | 8 | 56,2 | 54,3 | 44,7 | 51,7 |
| 0,5 | 5 | 49,6 | 47,9 | 38,8 | 45,4 |
| 1 | 5 | 46,9 | 46,6 | 37,8 | 43,8 |
- Phạt "cong cùng kiểu" (b2) làm tụt ***~8 điểm*** -> DEV chọn $k_c = 0$ -> b2 ***bị loại***, khớp cảnh báo tương quan $a_L, a_R$ chỉ 0,43
- Khoá: $k_c$ 0, tol 5 -> v0.1 = (a) + (b bỏ điểm tụ) + (c)

### EVAL – Acc@5 (%)
| Biến thể | Phương pháp | Gần thẳng | Cong nhẹ | Cong rõ |
|---|---|---|---|---|
| Đức | P | 51,87 | 57,02 | 39,87 |
| v0 | P | 63,72 | 64,78 | 44,43 |
| v0 | P_tan | 63,94 | 64,75 | 45,75 |
| +a nối parabol | P | 64,67 | 63,17 | 41,93 |
| +b bỏ điểm tụ | P_tan | 63,53 | 65,14 | ***46,84*** |
| ***v0.1*** (a+b+c) | ***P_tan*** | ***64,50*** | ***65,28*** | ***46,17*** |

### Chênh lệch [KTC 95%, bootstrap theo clip]
| So sánh | Gần thẳng | Cong nhẹ | Cong rõ |
|---|---|---|---|
| (a) nối parabol: +a − v0 (P) | +1,0 [−1,2; 3,4] | −1,6 [−3,2; −0,2] | ***−2,5 [−5,0; −0,2]*** |
| (b) bỏ điểm tụ: +b − v0 (P) | −0,5 [−2,3; 1,4] | +0,4 [−1,7; 2,7] | +0,9 [−2,3; 3,2] |
| (c) tiếp tuyến: v0 P_tan − v0 P | +0,2 [0,0; 0,5] | 0,0 [−0,1; 0,0] | ***+1,3 [+0,1; +2,3]*** |
| v0.1 − v0 (P) | +0,8 [−2,0; 3,4] | +0,5 [−2,1; 3,3] | +1,7 [−1,9; 4,5] |
| ***v0.1 − Đức*** | ***+12,6 [8,1; 17,3]*** | ***+8,3 [3,6; 13,2]*** | ***+6,3 [1,8; 10,3]*** |

- Vùng y > 270, cong rõ (P): v0 28,8 -> P_tan 31,7 -> tiếp tuyến giúp đúng ***chỗ*** dự đoán

### So với dự đoán
- ***sai*** (a) dự đoán cong rõ +1..+3 -> thực tế ***−2,5, có ý nghĩa*** -> nối parabol ***hại***
  - giải thích: parabol qua ≤ 6 điểm trên đoạn ngắn (5 px/hàng) khuếch đại nhiễu vị trí đỉnh -> dự đoán vọt -> nối nhầm sang vật khác; cùng cơ chế B1 thua B0
- ***đúng*** (b) ≈ 0; ***đúng*** (b2) hại -> DEV loại đúng
- ***một phần*** (c) đúng chiều, ***có ý nghĩa***, nhưng nhỏ hơn dự đoán (+1,3 so với +3..+6): chỉ có tác dụng khi P chọn mô hình cong (~20% ảnh); khi P chọn thẳng thì tiếp tuyến = chính đường đó
- ***đúng*** v0.1 hơn Đức ở cong rõ ***+6,3, KTC không chạm 0*** (v0 so Đức: +3,9 [−0,3; 8,2] chạm 0)
- ***một phần*** tiêu chí bác bỏ "v0.1 ≤ v0 + 1": +1,7 -> qua sát nút, nhưng KTC chạm 0 -> ***chưa*** chứng minh v0.1 hơn v0

### Kết luận
- Thành phần xử lý độ cong ***chịu lực*** của Hạo: ***(c) tiếp tuyến*** (+1,3 có ý nghĩa ở cong rõ, ≈ 0 ở gần thẳng – đúng kiểu "chỉ tác dụng khi có C")
- (a) nên ***bỏ***; (b2) đã bị loại
- EXPLORATORY: b + c (không a) cho cong rõ 46,84 – tốt nhất, nhưng thấy sau khi nhìn EVAL -> phải ***xác nhận lại trên DEV*** trước khi dùng

### Xác nhận trên DEV -> chốt v0.2 (theo phụ lục Kế hoạch)
| DEV 600 ảnh | Gần thẳng | Cong nhẹ | Cong rõ | TB |
|---|---|---|---|---|
| v0 (P) | 57,67 | 55,61 | 47,05 | 53,44 |
| c (P_tan) | 57,76 | 56,02 | 47,70 | 53,83 |
| ***b+c (P_tan)*** | ***57,98*** | ***56,88*** | ***48,62*** | ***54,49*** |
| a+b+c (P_tan) | 56,58 | 56,83 | 47,40 | 53,60 |
- ***đúng*** dự đoán đúng: DEV cũng cho (a) hại -> ***v0.2 = b + c*** (bỏ phạt điểm tụ + tiếp tuyến, nối sợi thẳng như v0)

### v0.2 trên EVAL (EXPLORATORY có xác nhận DEV)
| | Gần thẳng | Cong nhẹ | Cong rõ |
|---|---|---|---|
| Acc@5 | 63,53 | 65,14 | 46,84 |
| − Đức | +11,7 [7,2; 16,4] | +8,1 [3,5; 12,9] | ***+7,0 [2,4; 11,2]*** |
| − v0 | −0,2 [−2,1; 1,7] | +0,4 [−1,7; 2,7] | +2,4 [−1,5; 5,1] |
- v0.2 thắng Đức chắc chắn ở cả 3 tầng; hơn v0 chỉ ở cong rõ và ***chưa*** có ý nghĩa thống kê (49 clip)

# E4 Điểm gãy v0.2
- thư mục `e4_breakpoint_v0_2/` -> phép bẻ của Đức vs phép bẻ phối cảnh, ảnh thật

## Kế hoạch (viết trước khi chạy)
> [!quote]
> - ***E4 – điểm gãy*** của pipeline Hạo v0.2 (C = độ cong); viết ***trước khi chạy*** (01/12/2026)
> - v0.2 = v0 bỏ phạt điểm tụ + P của Đức + tiếp tuyến vùng y > 270 (P_tan); tham số khoá (E2, xác nhận DEV)

### Hai phần đo
1. ***Bẻ cong có kiểm soát*** (dùng lại `impose_bend` của Đức): ảnh gần thẳng, mỗi hàng dịch $\Delta x = d\,(t^2-1)$, $t$ từ −1 (y 215) đến 1 (y 320); cùng dịch nhãn
   - $d \in \{0, 4, 8, 12, 16, 20, 24, 32, 40, 48\}$ px
   - ảnh gốc: EVAL gần thẳng, qua sàng lọc, ***mỗi clip 1 ảnh***, tối đa 60 clip, ưu tiên vạch rõ (`min_paint`, như Đức)
2. ***Ảnh thật*** theo khoảng sagitta (0 / 1,5 / 3,5 / 5 / 8 / 12 / 20 / ∞ như Đức), báo số clip mỗi khoảng
- So: Đức P, v0 P, v0.2 P (không tiếp tuyến), ***v0.2 P_tan***

### Định nghĩa "gãy" (khoá trước)
- Gãy = mức $d$ đầu tiên mà Acc@5 ≤ Acc@5 tại $d = 0$ ***− 10 điểm***, ở mức đó ***và*** mức kế tiếp
- Báo thêm mốc tuyệt đối 75% của Đức để so

### Dự đoán định lượng (từ cơ chế)
#### (i) Tiếp tuyến gặp phép bẻ cong đều
> [!note] Sai số tiếp tuyến tại hàng y
> $$
> e(y) = d\,(t - t_0)^2, \quad t = \frac{y - 267.5}{52.5},\; t_0 \approx 0.048
> $$
- Hàng 275..320 sai > 5 px khi $d >$ 556 / 139 / 62 / 34 / 22 / 15,4 / 11,3 / 8,6 / 6,8 / 5,5
- -> riêng phần tiếp tuyến mất ~2 hàng/biên ở $d = 8$ (≈ −9 điểm), ~4 hàng ở $d = 12$ (≈ −18 điểm)
- ***Dự đoán:*** v0.2 P_tan gãy ở ***d ≈ 8–12***, ***sớm hơn*** v0.2 P (không tiếp tuyến)
- Lý do: phép bẻ cong của Đức cong đều cả vùng sát xe, trái giả định của (c)

#### (ii) Nối sợi (thẳng, 2 điểm, tol 5 px)
- Sai số ngoại suy 1 hàng = sai phân bậc 2 = $2d\,\Delta t^2 \approx 0.018\,d$; qua khoảng trống 3 hàng ≈ $0.081\,d$
- -> nối sợi chỉ đứt khi ***d ≳ 60*** -> ***không*** phải nguyên nhân gãy trong dải đo

#### (iii) Ràng buộc dấu độ dốc ($m_L < 0 < m_R$)
- Phép bẻ cong cộng độ dốc ≈ $\pm d / 55$ cho cả hai biên trong vùng y 215–270 -> một biên đổi dấu khi $d > 55\,\lvert m \rvert$
- DEV: $\lvert m_L \rvert$ trung vị 0,76, $\lvert m_R \rvert$ 1,03 -> ***d ≈ 32–57*** -> tỉ lệ ***rơi về Đức*** (không có cặp) tăng vọt từ ~32–40

#### (iv) Phạt lệch tâm
- Tâm làn ở y 270 dịch ≈ $d$ -> phạt $(d / 27.9)^2$: 1,3 ở $d = 32$, 2,9 ở $d = 48$ -> nhỏ so với độ mạnh cặp (~10–20) -> ***không*** gây gãy

#### Ảnh thật
- v0.2 P_tan ≥ v0.2 P ở mọi khoảng sagitta thật (khác với phép bẻ cong) -> nếu đúng: ***giả định "vùng sát xe gần thẳng" đúng trên ảnh thật, sai trên phép bẻ cong***

### Kế hoạch E4b (viết trước khi chạy E4b)
> [!quote]
> - ***E4b – bẻ cong đúng phối cảnh***, viết ***trước khi chạy*** (01/12/2026)
> - Lý do: E4 cho thấy phép bẻ của Đức $\Delta x = d(t^2 - 1)$ cong đều cả vùng sát xe (uốn luôn nắp capo) -> không giống đường cong thật

#### Phép bẻ mới
- Đường cong ngoài đời: lệch ngang $X(Z) = \kappa Z^2 / 2$ ở khoảng cách $Z$
- Camera lỗ kim, đường phẳng: $\Delta x = fX/Z$, $Z = fh / (y - y_h)$
> [!note] Bẻ cong phối cảnh
> $$
> \Delta x(y) = \frac{A}{y - y_h}, \quad A = \frac{s}{a_1}
> $$
- $y_h$ = 168,77 (hàng điểm tụ, trung vị nhãn DEV); $a_1$ = hệ số bậc 2 của $1/(y - y_h)$ khớp theo $t$ trên 22 hàng -> $s$ = ***sagitta thêm vào*** (cùng đơn vị với tầng của Đức)
- Hàng $y < 215$: dùng $\Delta x(215)$ (tránh nổ gần chân trời; ngoài ROI)
- Dấu: cùng chiều độ cong sẵn có của nhãn (như Đức)
- Mức: $s \in \{0, 1, 2, 3.5, 5, 8, 12, 16, 20\}$; cùng 60 ảnh gốc, cùng định nghĩa gãy (tụt ≥ 10 điểm, 2 mức liên tiếp)

#### Dự đoán định lượng (giả sử tìm điểm hoàn hảo)
| s | thẳng (y ≤ 270) sai > 5 px | parabol kéo dài | parabol + tiếp tuyến |
|---|---|---|---|
| 2 | 0% | 0% | 0% |
| 3,5 | 18% | 14% | 0% |
| 5 | 27% | 18% | 0% |
| 8 | 36% | 27% | 0% |
| 12 | 50% | 32% | 0% |
| 16 | 50% | 36% | 9% |
| 20 | 55% | 36% | 27% |
- ***Đức P, v0.2 P gãy ở s ≈ 3,5–5*** (trùng chỗ ảnh thật bắt đầu tụt)
- ***v0.2 P_tan − v0.2 P > 0 và tăng theo s*** đến ~12 (ngược dấu so với phép bẻ của Đức)
- P_tan gãy ***muộn hơn*** P, nhưng không tới 12–16 vì P chỉ chọn mô hình cong ở một phần ảnh (khi chọn thẳng thì tiếp tuyến = đường thẳng)
- Đường cong Acc@5 theo $s$ phải ***giống ảnh thật*** theo sagitta hơn phép bẻ của Đức -> kiểm chứng phép bẻ mới

## Kết quả
> [!quote]
> - ***E4 – điểm gãy*** của v0.2, C = độ cong (01/12/2026)
> - CONFIRMATORY theo ***Kế hoạch*** ở trên; 60 ảnh gốc (60 clip) cho phần bẻ cong; ảnh thật = EVAL 400

### Bẻ cong có kiểm soát – Acc@5 (%)
| d (px) | Đức P | v0 P | v0.2 P | v0.2 P_tan |
|---|---|---|---|---|
| 0 | 58,8 | 72,4 | 72,4 | 73,0 |
| 4 | 51,4 | 61,1 | 61,4 | 61,6 |
| 8 | 47,0 | 53,0 | 54,1 | 53,4 |
| 12 | 44,7 | 49,7 | 51,3 | 49,0 |
| 16 | 42,2 | 44,8 | 45,9 | 42,9 |
| 24 | 40,0 | 42,2 | 43,8 | 40,4 |
| 32 | 38,9 | 35,9 | 38,2 | 34,3 |
| 40 | 34,7 | 29,7 | 33,0 | 29,1 |
| 48 | 28,6 | 24,9 | 26,5 | 22,5 |

- Điểm gãy (tụt ≥ 10 điểm so với d = 0, 2 mức liên tiếp): Đức ***d = 8***; v0, v0.2 P, v0.2 P_tan ***d = 4***
- Mốc tuyệt đối 75% của Đức: cả 4 đã dưới 75% từ d = 0 -> không dùng được
- v0.2 P ***trên*** Đức đến d = 24 (+3,8); ***ngang*** ở d = 32 (−0,7); ***dưới nhẹ*** từ d = 40 (KTC chồng nhau – xem `sweep.png`)

#### Vùng y > 270 (sát nắp xe)
| d | Đức P | v0.2 P | v0.2 P_tan |
|---|---|---|---|
| 0 | 47,7 | 64,2 | 65,5 |
| 4 | 33,7 | 40,2 | 40,6 |
| 12 | 21,0 | 24,2 | 19,2 |
| 32 | 18,9 | 18,4 | 9,8 |
- Cú tụt sớm ở d = 4 (−11 điểm toàn ảnh) gần như ***toàn bộ*** đến từ vùng sát nắp xe (64 -> 40) – ***mọi*** pipeline đều vậy

### Ảnh thật – Acc@5 (%) theo khoảng sagitta
| sagitta (px) | ảnh / clip | Đức P | v0 P | v0.2 P | v0.2 P_tan |
|---|---|---|---|---|---|
| 0–1,5 | 134 / 134 | 51,9 | 63,7 | 63,3 | 63,5 |
| 1,5–3,5 | 133 / 88 | 57,0 | 64,8 | 65,2 | 65,1 |
| 3,5–5 | 54 / 30 | 43,0 | 49,7 | 49,5 | 49,9 |
| 5–8 | 43 / 25 | 36,4 | 40,5 | 42,3 | 44,0 |
| 8–12 | 19 / 10 | 34,1 | 35,6 | 33,9 | 35,6 |
| 12–20 | 16 / 8 | 45,2 | 49,7 | 54,1 | 59,1 |
| ≥ 20 | 1 / 1 | 47,7 | 6,8 | 22,7 | 22,7 |
- Ảnh thật: tụt mạnh từ ***sagitta ≈ 3,5*** (65 -> 50) và ≈ 5 (-> 42); từ 8 trở lên < 10 clip -> ***không đủ tin***

### So với dự đoán
| Dự đoán | Thực tế | |
|---|---|---|
| (i) tiếp tuyến hại trên bẻ cong từ d ≈ 8–12 | P_tan − P: +0,6 / +0,2 / −0,7 / ***−2,3*** / −3,0 / … / −4,0 (d 0..48); vùng y > 270 ở d 32: 9,8 so với 18,4 | ***đúng*** đúng ***thời điểm***, ***sai*** nhỏ hơn biên độ (−9 / −18 dự đoán vì giả sử phần còn lại hoàn hảo, nhưng P cũng đã sai các hàng đó) |
| (ii) nối sợi không gãy trong dải đo | không có dấu hiệu đứt sợi riêng (v0.2 P giữ trên Đức tới d 24) | ***đúng*** (gián tiếp) |
| (iii) rơi về Đức tăng vọt từ d ≈ 32–40 | 1,7% ở 32 và 40, 5% ở 48 | ***sai*** ***sai*** – khi một sợi đổi dấu độ dốc, v0 không bỏ hẳn mà ***chọn cặp khác*** (vẫn hợp lệ) -> lỗi biểu hiện là chọn sai cặp, không phải rơi về |
| (iv) phạt lệch tâm không gây gãy | không tách riêng được | – |
| Ảnh thật: P_tan ≥ P ở mọi khoảng | đúng ở 7/7 khoảng (bằng hoặc hơn; 5–8: +1,7; 12–20: +5,0) | ***đúng*** |

### Kết luận
- ***Điểm gãy chung*** của cả Đức lẫn Hạo trên phép bẻ cong: vùng ***sát nắp xe*** – đường khớp ở y ≤ 270 phải kéo dài 50 px không có tín hiệu
- Ưu thế của v0.2 (chọn đúng vạch) ***giữ được đến d ≈ 24*** rồi biến mất – lúc đó lỗi kéo dài lấn át lỗi chọn vạch
- ***Giả định yếu nhất*** của v0.2 (dùng cho mục Thảo luận): "vùng sát xe gần thẳng" (tiếp tuyến)
  - ***đúng*** trên ảnh thật (P_tan ≥ P ở mọi khoảng sagitta)
  - ***sai*** trên phép bẻ cong của Đức (cong đều cả vùng sát xe, uốn luôn nắp capo) -> phép bẻ cong này ***không mô phỏng đúng*** đường cong thật trong ảnh phối cảnh
- Hệ quả cho báo cáo: điểm gãy đáng tin là trên ***ảnh thật*** (sagitta ≈ 3,5–5); phép bẻ cong nên được ***sửa*** để giữ phối cảnh (cong ít ở gần, nhiều ở xa) trước khi dùng làm E4 chính

### E4b – bẻ cong ĐÚNG PHỐI CẢNH (theo ***Kế hoạch E4b*** ở trên)
- $\Delta x(y) = A/(y - y_h)$, $y_h$ = 168,77; kiểm tra: thêm đúng ***5,00*** và ***12,00*** px sagitta; nắp capo gần như không bị uốn (`perspective_example.png`)

#### Acc@5 (%), 60 ảnh gốc
| s (px) | Đức P | v0 P | v0.2 P | v0.2 P_tan | P_tan − P |
|---|---|---|---|---|---|
| 0 | 58,8 | 72,4 | 72,4 | 73,0 | +0,6 |
| 2 | 56,8 | 66,0 | 65,9 | 66,5 | +0,6 |
| 3,5 | 52,6 | 61,3 | 59,7 | 60,7 | +1,0 |
| 5 | 47,2 | 52,5 | 50,6 | 53,1 | +2,5 |
| 8 | 43,9 | 43,9 | 45,9 | ***50,8*** | ***+4,9*** |
| 12 | 39,8 | 31,0 | 34,1 | 37,8 | +3,7 |
| 16 | 36,3 | 21,6 | 23,9 | 26,4 | +2,5 |
| 20 | 32,9 | 18,5 | 20,9 | 23,1 | +2,2 |
- Vùng y > 270 ở s = 8: P 18,1 -> P_tan ***28,7*** (+10,6)
- Điểm gãy (tụt ≥ 10): Đức ***s = 5***; v0, v0.2 P, v0.2 P_tan ***s = 3,5***
- % rơi về Đức (v0 / v0.2): 0 đến s 5; 3,3 ở 8 và 12; ***10*** ở 16; ***21,7*** ở 20

#### So với dự đoán
| Dự đoán | Thực tế | |
|---|---|---|
| Đức P, v0.2 P gãy ở s ≈ 3,5–5 | Đức 5; v0.2 P 3,5 | ***đúng*** |
| P_tan − P > 0 và tăng theo s đến ~12 | dương ở ***mọi*** mức, tăng đến ***s = 8*** (+4,9) rồi giảm | ***đúng*** (đỉnh sớm hơn: 8 thay vì 12) |
| P_tan gãy muộn hơn P | cùng mức 3,5 theo luật "−10 điểm"; nhưng P_tan luôn cao hơn | ***một phần*** một phần |
| Phép bẻ mới giống ảnh thật hơn | ảnh thật: P_tan ≥ P ở 7/7 khoảng -> phép bẻ phối cảnh ***cùng dấu***, phép bẻ của Đức ***ngược dấu*** | ***đúng*** |

#### Phát hiện mới (EXPLORATORY – suy ra sau khi thấy số)
- Từ s ≈ 12, v0 / v0.2 ***tụt dưới Đức*** (37,8 vs 39,8; s 16: 26,4 vs 36,3) và % rơi về Đức tăng vọt
- Cơ chế đề xuất – ***ràng buộc dấu độ dốc*** $m_L < 0 < m_R$: phép bẻ phối cảnh cộng thêm độ dốc trong vùng y 215–270
  > [!note] Độ dốc thêm vào
  > $$
  > \Delta m = \frac{A\left(\frac{1}{215 - y_h} - \frac{1}{270 - y_h}\right)}{55} \approx 2.15\times10^{-4} A, \quad A = s / a_1
  > $$
  - một biên đổi dấu khi $\Delta m > \lvert m \rvert$ -> $s > \lvert m \rvert\, a_1 / 2.15\times10^{-4}$: biên trái (|m| trung vị 0,76) ***s ≈ 14***, biên phải (1,03) ***s ≈ 19***
  - khớp với: tụt dưới Đức từ 12–16, rơi về Đức 10% ở 16, 22% ở 20
  - ***cần kiểm chứng riêng*** (ví dụ nới ràng buộc dấu rồi đo lại) – chưa làm
- Đức không có ràng buộc dấu nên ***bền hơn ở độ cong rất lớn***, dù kém hơn ở độ cong thường

#### Kết luận E4 (thay cho kết luận phần 1)
- Điểm gãy của v0.2 trên phép bẻ đúng phối cảnh: ***s ≈ 3,5*** (cùng chỗ ảnh thật bắt đầu tụt, 3,5–5)
- Tiếp tuyến (c) là thành phần xử lý độ cong ***chịu lực***: luôn dương, lớn nhất +4,9 ở s = 8, +10,6 điểm ở vùng sát xe
- Giới hạn trên của v0.2: ***s ≈ 12–14*** – ràng buộc dấu độ dốc trong bước chọn cặp bắt đầu loại nhầm biên thật
- Phép bẻ của Đức ***không nên*** dùng cho E4: cong đều cả vùng sát xe, cho kết luận ngược với ảnh thật về tiếp tuyến

# E5 Video cao tốc: cộng dồn ridge theo thời gian
> [!quote]
> - Câu hỏi: v0.2 trên ***video*** (camera khác CULane) đường hiện / mất liên tục -> cộng dồn bằng chứng qua các khung có làm ổn định không?
> - Viết ***trước khi chạy*** (01/12/2026); chẩn đoán v0.2 đã chạy trước đó (`to_human/video_diag_highway/`)

## Kế hoạch (viết trước khi chạy)
### Dữ liệu
- comma2k19 (MIT), cao tốc 280 California, 1164×874, 20 fps, mỗi đoạn 60 s, ***không có nhãn làn***
  - `day1` = 2018-07-30--13-03-07/18, `day2_overpass` = 2018-08-03--10-35-16/13 (có cầu vượt -> bóng), `night_rain` = 2018-07-27--06-03-57/10
- Đã xem chẩn đoán v0.2 trên chính 3 video này -> kết quả là ***EXPLORATORY***, không có tập kiểm riêng

### Chẩn đoán đã có (v0.2)
- % khung mất đường: 86 / 62 / 48; số sợi TB mỗi khung 0,9 / 0,9 / 1,5 (CULane: 13)
- Nguyên nhân: vạch mờ trên bê tông -> ridge mỗi hàng 2–8 < ngưỡng 6; vạch đứt dài cắt 1–2 trong 12 hàng -> sợi < 3 điểm bị bỏ

### Thay đổi (v0.3 = v0.2 + một bước)
- Trước ②: $\tilde R_t = \max(R_t,\ \lambda \tilde R_{t-1})$, $\lambda = 0.9$ (nửa đời ≈ 6,6 khung ≈ 0,33 s ở 20 fps)
  - Lý do: vạch giữ vị trí ngang qua khung, đoạn đứt trôi dọc -> lấy max có suy giảm nối các đoạn lại
  - $\lambda$ chọn ***trước***, không dò trên 3 video này; $\lambda = 0$ chính là v0.2
- ②③④ giữ nguyên; rơi về Đức giữ nguyên (`observe` của Đức dùng ridge của khung hiện tại)

### Thước đo (không cần nhãn)
- % khung mất đường (một trong hai biên NaN)
- số lần đổi trạng thái hiện ↔ mất
- số lần nhảy: x ở y = 270 đổi > 20 px giữa hai khung liên tiếp
- % khung rơi về Đức; số sợi TB mỗi khung

### Dự đoán
- Số sợi TB tăng rõ (≥ 2 trên cả 3 video), % rơi về Đức và % mất đường ***giảm ≥ 20 điểm*** ở `day1`, `day2_overpass`
- Số lần hiện ↔ mất giảm ≥ 50%
- Số lần nhảy > 20 px có thể ***tăng nhẹ*** (vệt cũ còn lại khi xe đổi làn, đèn / xe cũng bị cộng dồn)
- `night_rain` cải thiện ít hơn (giọt mưa, đèn xe cũng được giữ lại)
- ***Bác bỏ*** nếu % mất đường giảm < 10 điểm ở cả hai video ban ngày

### Giới hạn biết trước
- Không đo được ***độ đúng*** (không nhãn); chỉ đo ***độ ổn định***
- Không kiểm được trên CULane (các khung cách nhau 30 khung ≈ 1 s)

## Kết quả
> [!quote]
> - E5 chạy 01/12/2026, 3 video × 1200 khung; ***EXPLORATORY*** (đã xem chẩn đoán v0.2 trên cùng video), λ = 0,9 không dò
> - Code: `e5_video_temporal/hao_run_e5.py`; hàm `accumulate_ridge` trong `hao_pipeline.py`

| Video | Biến thể | % mất đường | hiện ↔ mất | nhảy > 20 px | % rơi về Đức | sợi TB |
|---|---|---|---|---|---|---|
| day1 | v0.2 | 86,3 | 192 | 17 | 87,6 | 0,92 |
| day1 | ***v0.3*** | ***0,7*** | ***9*** | 2 | 0,3 | 2,43 |
| day2_overpass | v0.2 | 62,2 | 192 | 39 | 67,4 | 0,91 |
| day2_overpass | ***v0.3*** | ***7,3*** | ***59*** | 32 | 4,8 | 3,21 |
| night_rain | v0.2 | 47,8 | 507 | 31 | 40,4 | 1,53 |
| night_rain | ***v0.3*** | ***0,1*** | ***1*** | 23 | 0,0 | 3,18 |
- Ảnh ghép v0.2 | v0.3 ở 10 / 30 / 50 s: `to_human/e5/e5_*.jpg`; video: `to_human/e5/*.mp4`
- Xem bằng mắt: v0.3 nằm ***cùng vị trí*** với các khung v0.2 bắt được (cùng làn), không bám vệt cũ hay đèn xe trong các khung đã xem

### So với dự đoán
| Dự đoán | Thực tế | |
|---|---|---|
| sợi TB ≥ 2 cả 3 video | 2,43 / 3,21 / 3,18 | ***đúng*** |
| % mất đường giảm ≥ 20 điểm ở 2 video ngày | −85,6 / −54,9 | ***đúng*** (lớn hơn nhiều) |
| hiện ↔ mất giảm ≥ 50% | −95% / −69% / −99,8% | ***đúng*** |
| nhảy > 20 px có thể tăng nhẹ | ***giảm*** 17→2, 39→32, 31→23 | ***sai*** (hướng tốt) |
| night_rain cải thiện ít hơn | cải thiện ***nhiều nhất*** về mất đường | ***sai*** |
| Bác bỏ nếu giảm < 10 điểm | không bị bác bỏ | – |

### Còn lại
- day2_overpass vẫn 7,3% mất đường, 32 lần nhảy: tập trung ~12–17 s và ~50–60 s (đổi làn ở ~55 s: hai biên trượt sang trái) -> chưa phân tích từng khung
- Chưa đo ***độ đúng*** (không nhãn); "ổn định" ≠ "đúng"
- Chưa thử λ khác; chưa kiểm xe đổi làn có để lại vệt cũ hay không (cần xem kỹ đoạn 54–58 s)

### Mở rộng: 3 video Udacity (EXPLORATORY, không có kế hoạch viết trước)
- `project_video` (cao tốc, 25 fps), `challenge_video` (cao tốc, mặt đường hai màu, 29,97 fps), `harder_challenge_video` (đèo, cua gắt, bóng cây, lóa, 25 fps); 1280×720; λ = 0,9 giữ nguyên (không đổi theo fps)
- Chạy: `hao_run_e5.py --tag udacity --video ...`; kết quả `results/udacity/`, video `to_human/e5/udacity/`

| Video | Biến thể | % mất đường | hiện ↔ mất | nhảy > 20 px | % rơi về Đức | sợi TB |
|---|---|---|---|---|---|---|
| project | v0.2 | 6,5 | 148 | 184 | 0,0 | 10,0 |
| project | ***v0.3*** | ***1,1*** | ***14*** | ***23*** | 0,0 | 24,0 |
| challenge | v0.2 | 12,8 | 92 | 170 | 1,9 | 10,2 |
| challenge | ***v0.3*** | ***6,4*** | ***35*** | ***36*** | 0,0 | 31,8 |
| harder_challenge | v0.2 | 9,9 | 154 | 589 | 6,0 | 24,3 |
| harder_challenge | v0.3 | 3,1 | 56 | ***605*** | 0,2 | 63,7 |
- Cao tốc (project, challenge): nhảy giảm 5–8 lần, mất đường giảm 2–6 lần
- harder_challenge: mất đường giảm nhưng ***nhảy không giảm*** (589 -> 605) -> lỗi ở đây là ***chọn cặp khác nhau mỗi khung*** (cua gắt, bóng cây, lóa kính), không phải thiếu bằng chứng; cộng dồn ridge còn làm số sợi tăng 24 -> 64 (nhiều ứng viên nhiễu hơn)
- Xem bằng mắt (`to_human/e5/udacity/u_*.jpg`): đoạn lóa kính 24 s cả hai bản vẽ đường dù không thấy mặt đường; cua gắt 40 s cả hai lệch

# E6 Kỳ vọng theo thời gian cho bước chọn cặp (v0.4)
## Kế hoạch (viết trước khi chạy, 01/12/2026)
- Vấn đề (E5, harder_challenge): đủ bằng chứng (rơi về Đức 0,2%) nhưng ***mỗi khung chọn cặp khác*** -> nhảy 605 lần
- v0.4 = v0.3 + hai thay đổi ở ③:
  1. ***Phạt lệch khỏi khung trước***: $\text{score} = \text{score}_{v0.3} - \alpha k_t \sum_{s \in \{L,R\}} \left(\frac{x_s - x_s^{\text{trước}}}{\sigma_t}\right)^2$, $x$ = vị trí đường thẳng khớp sợi ở y = 270
  2. ***Cổng***: cặp có $|x_s - x_s^{\text{trước}}| > g$ bị loại (giống cổng ±5 px ở ②); không còn cặp -> ***giữ đường khung trước*** tối đa $N$ khung, quá $N$ -> bỏ kỳ vọng, chọn lại tự do (như v0.3)
- Tham số chọn ***trước***, không dò: $k_t = 1$, $\sigma_t = 10$ px (nửa ngưỡng nhảy), $g = 30$ px (3σ), $N = 10$ khung (0,33–0,5 s)
- Chạy v0.3 vs v0.4 trên 6 video (3 comma2k19 + 3 Udacity), cùng thước đo E5

### Dự đoán
- harder_challenge: nhảy > 20 px giảm ≥ 40% (605 -> ≤ 360)
- project, challenge, day1, night_rain: nhảy không tăng; % mất đường thay đổi ≤ 2 điểm
- Rủi ro: ***kẹt sai*** (khung đầu chọn nhầm -> cổng giữ nhầm); đổi làn (day2_overpass ~55 s) -> giữ N khung rồi chọn lại, có thể 1 cú nhảy lớn
- ***Bác bỏ*** nếu harder_challenge giảm < 20%

## Kết quả
> [!quote]
> - E6 chạy 01–02/12/2026; v0.3 vs v0.4 cùng khung; ***EXPLORATORY*** (cùng 6 video đã xem ở E5), tham số không dò
> - Kết quả: `e5_video_temporal/results/e6_comma/`, `results/e6_udacity/`; video `to_human/e5/e6_*/`

| Video | v0.3 nhảy > 20 px | ***v0.4*** nhảy | v0.3 % mất | v0.4 % mất | v0.3 hiện↔mất | v0.4 hiện↔mất |
|---|---|---|---|---|---|---|
| day1 | 2 | ***0*** | 0,7 | 0,6 | 9 | 7 |
| day2_overpass | 32 | ***8*** | 7,3 | 6,6 | 59 | 39 |
| night_rain | 23 | ***10*** | 0,1 | 0,2 | 1 | 3 |
| project | 23 | ***5*** | 1,1 | 1,0 | 14 | 14 |
| challenge | 36 | ***1*** | 6,4 | 3,5 | 35 | 11 |
| harder_challenge | 605 | ***93*** | 3,1 | ***6,2*** | 56 | ***100*** |

### So với dự đoán
| Dự đoán | Thực tế | |
|---|---|---|
| harder_challenge nhảy giảm ≥ 40% | −85% (605 -> 93) | ***đúng*** |
| 5 video còn lại: nhảy không tăng | giảm ở cả 5 (−56% đến −97%) | ***đúng*** |
| % mất đường đổi ≤ 2 điểm | 5 video đúng; harder_challenge ***+3,1*** (3,1 -> 6,2), hiện↔mất 56 -> 100 | ***sai một phần*** |
| Bác bỏ nếu harder giảm < 20% | không bác bỏ | – |

### Xem bằng mắt (`to_human/e5/e6_harder.jpg`, `e6_lanechange.jpg`)
- harder 8 s: v0.4 bám vạch vàng; v0.3 bám vệt sai. 28 s (lóa kính): ***cả hai vẫn vẽ đường*** dù không thấy mặt đường. 40 s (cua gắt): ***cả hai lệch*** – v0.4 không sửa độ cong
- day2 đổi làn 54–57 s: không thấy kẹt ở làn cũ; 57 s v0.4 mất biên phải (cổng loại hết cặp -> giữ hết N khung -> rơi về Đức)
- Giải thích % mất đường tăng ở harder (giả thuyết, chưa kiểm): cổng ±30 px loại hết cặp ở cua gắt / bóng -> giữ 10 khung -> quá hạn rơi về Đức, Đức trả NaN

### Tốc độ (cách 2: lọc dấu độ dốc trước khi ghép cặp, 02/12/2026)
- `choose_pair` lọc sợi trái (m < 0) / phải (m > 0) trước -> kết quả ***y hệt*** bản cũ: 400/400 ảnh CULane EVAL, 300/300 khung harder_challenge (v0.4)
- Bước chọn cặp nhanh 1,4×; tổng khung đổi ít vì ***nút cổ chai là ② nối sợi*** (66–69% thời gian v0.4)
- ms/khung (200 khung đầu, máy rảnh): project v0.2 31 / v0.3 62 / v0.4 64; harder v0.2 68 / v0.3 173 / v0.4 ~167–270 (hai lần đo lệch nhau, chưa rõ vì sao)

# E7 Chế độ video: nhìn cả vùng sát nắp xe để đường cong theo khúc cua (v0.5)
## Kế hoạch (viết trước khi chạy, 02/12/2026)
- Chẩn đoán (02/12): trên harder_challenge, v0.4 chọn ***đường thẳng 95,1%*** khung (parabol 4,9%); vùng tìm chỉ y 215–270 (55 px) trong khi camera Udacity thấy vạch tới y ≈ 330 -> phần cong rõ nhất bị bỏ; y > 270 bị tiếp tuyến ép thẳng (`to_human/e5/why_straight.png`)
- v0.5 = v0.4 với ***lưới hàng theo camera***: hàng y = 215, 220, …, `bottom_y` (`bottom_y` = hàng cuối trên nắp xe, đặt tay theo camera: Udacity 325, comma2k19 265)
  1. ① ridge tính trên lưới mới, ***không*** chặn vùng y > 270 (cùng công thức `ridge_response` của Đức, cài lại trong file hao_ vì file Đức gắn cứng hàng)
  2. ② nối sợi trên mọi hàng của lưới; ③ giữ nguyên (z_w, z_m, cổng thời gian vẫn tính ở y = 270)
  3. ④ thay P của Đức (gắn cứng hàng) bằng khớp riêng từng biên: IRLS Huber 3 px (`robust_fit` của Đức), ***thẳng hay parabol chọn bằng kiểm chứng chéo trên điểm của sợi*** (bỏ một trong 4 dải hàng, đo sai số dải bị bỏ); chọn parabol nếu sai số TB nhỏ hơn thẳng ≥ 0,5 px
  4. Ngoài khoảng hàng sợi phủ: kéo dài bằng ***tiếp tuyến*** tại đầu mút (không để parabol vểnh); bỏ tiếp tuyến cố định ở y = 270
- Tham số chọn ***trước***, không dò: `bottom_y` như trên, 4 dải, ngưỡng 0,5 px
- Không đổi v0.2 cho CULane: lưới mặc định = lưới Đức -> kiểm lại v0.2 trên CULane EVAL phải ra đúng 63,53 / 65,14 / 46,84

### Thước đo (không nhãn)
- % biên chọn parabol; ***độ vồng*** đường vẽ = max |x − dây cung| trên khoảng vẽ (trung vị, P95)
- Thước đo ổn định của E5 (nhảy > 20 px, % mất đường ở y = 270)
- Xem bằng mắt ở các khúc cua harder_challenge (8 s, 40 s)

### Dự đoán
- harder_challenge: % parabol ≥ 30% (từ 4,9%); độ vồng trung vị tăng
- project, challenge: % parabol tăng ít hơn (đường cao tốc ít cong)
- comma2k19: gần như không đổi (`bottom_y` 265 ≈ 270 cũ)
- Rủi ro: parabol nhạy nhiễu -> nhảy > 20 px ***tăng*** (có thể gấp đôi); bóng cây / lan can bị bám thành đường cong sai
- ***Bác bỏ*** nếu harder_challenge % parabol < 15%

## Kết quả
> [!quote]
> - E7 chạy 02/12/2026; v0.4 vs v0.5 cùng khung; ***EXPLORATORY*** (cùng 6 video); tham số không dò
> - Trước khi chạy: v0.2 trên CULane EVAL sau refactor ra ***đúng*** 63,53 / 65,14 / 46,84 (lưới mặc định = lưới Đức)
> - Kết quả `e5_video_temporal/results/e7_udacity/`, `results/e7_comma/` (có `per_frame.csv`); video `to_human/e5/e7_*/`

| Video | Bản | % biên parabol | vồng trung vị (px) | vồng P95 | nhảy > 20 px | % mất đường |
|---|---|---|---|---|---|---|
| harder_challenge | v0.4 | (4,9*) | 0,0 | 0,0 | 93 | 6,2 |
| harder_challenge | ***v0.5*** | ***49,7*** | ***12,1*** | 38,7 | ***72*** | ***0,0*** |
| challenge | v0.4 | – | 0,0 | 0,0 | 1 | 3,5 |
| challenge | v0.5 | 24,5 | 0,0 | 14,1 | 0 | 0,0 |
| project | v0.4 | – | 0,0 | 16,2 | 5 | 1,0 |
| project | v0.5 | 34,2 | 3,4 | 11,7 | 0 | 0,0 |
| day1 | v0.4 | – | 0,0 | 0,0 | 0 | 0,6 |
| day1 | v0.5 | 3,3 | 0,0 | 1,4 | 0 | 0,3 |
| day2_overpass | v0.4 | – | 0,0 | 0,0 | 8 | 6,6 |
| day2_overpass | v0.5 | 9,2 | 0,0 | 4,2 | ***13*** | 1,3 |
| night_rain | v0.4 | – | 0,0 | 0,0 | 10 | 0,2 |
| night_rain | v0.5 | 5,3 | 0,0 | 1,8 | 10 | 0,1 |
- *4,9% = % khung P của Đức chọn cong trong chẩn đoán 02/12 (v0.4); runner v0.4 không ghi cột này
- comma2k19 dùng `bottom_y` 265 như kế hoạch; xem hình thì nắp xe ở y ≈ 280 -> 265 hơi cao (để nguyên, không chỉnh sau khi xem)

### So với dự đoán
| Dự đoán | Thực tế | |
|---|---|---|
| harder % parabol ≥ 30% | 49,7% | ***đúng*** |
| harder vồng trung vị tăng | 0 -> 12,1 px | ***đúng*** |
| project, challenge tăng ít hơn harder | 34,2 / 24,5 < 49,7 | ***đúng*** |
| comma2k19 gần như không đổi | parabol 3–9%, vồng P95 ≤ 4,2 px | ***đúng*** |
| nhảy > 20 px tăng (rủi ro) | ***giảm*** ở 4 video (harder 93 -> 72), tăng ở day2 (8 -> 13), bằng ở night | ***sai phần lớn*** (hướng tốt) |
| Bác bỏ nếu harder < 15% | không bác bỏ | – |

### Xem bằng mắt (`to_human/e5/e7_harder.jpg`, `e7_challenge.jpg`, `e7_preview_v04_v05.jpg`)
- harder 3 s và 8 s: biên phải ***cong theo vạch trắng***, biên trái bám vạch vàng đôi tới sát nắp xe; 8 s hai đường ***cắt nhau*** ở đỉnh (parabol trái cong quá ở xa)
- harder 28 s (lóa kính): vẫn vẽ đường dù không thấy mặt đường – chưa sửa
- harder 40 s (cua gắt sang phải): ***vẫn sai như v0.4*** – cặp đúng bị luật dấu độ dốc loại (nguyên nhân 2 trong chẩn đoán) -> việc của bước B
- challenge: đường kéo tới sát nắp xe, bám vạch vàng và vạch trắng
