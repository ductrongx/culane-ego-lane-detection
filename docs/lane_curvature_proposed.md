# P cho bài toán hai biên làn xe trên đường cong

[Phiên bản P hiện tại](#p-hiện-tại--kiểm-tra-lại-cả-cặp-vạch) · [Thử nghiệm phối cảnh](#thử-nghiệm--tìm-cặp-biên-theo-phối-cảnh-và-kiểm-tra-độ-cong)

Đầu vào là một ảnh đơn. P dự đoán tọa độ ngang của hai biên làn trên cùng 22 hàng với baseline. B0 và B1 dùng hệ ứng viên gốc quanh đường dẫn thẳng. P cũ cũng kế thừa cửa sổ ±13 px đó, nên dù bước khớp có parabol, vạch cong có thể đã mất khỏi tập điểm trước khi được khớp. P đưa độ cong vào **ngay khi tìm ứng viên**, đồng thời ràng buộc hai biên trong cùng phép tối ưu. Tất cả các bước chạy bằng xử lý ảnh cổ điển. [Baseline và E1](lane_curvature_baselines.md)

## Công trình liên quan và phần cải tiến

| Nguồn | Ý tưởng kế thừa | Phần triển khai của nhóm |
| --- | --- | --- |
| [1] M. Aly, *Real Time Detection of Lane Markers in Urban Streets*, IEEE IV, 2008, doi 10.1109/IVS.2008.4621152. [Bài báo](https://arxiv.org/abs/1411.7113) | Tích lũy tín hiệu vạch theo giả thuyết hình học, rồi tinh chỉnh theo dữ liệu ảnh. | Tích lũy trực tiếp trên lưới parabol trong ảnh và theo cả hai biên. Aly dùng góc nhìn từ trên xuống và RANSAC Bézier. |
| [2] Z. Kim, *Robust Lane Detection and Tracking in Challenging Scenarios*, IEEE T-ITS, 9(1), 16–26, 2008, doi 10.1109/TITS.2007.908582. [Bài báo](https://escholarship.org/content/qt50n0c8cg/qt50n0c8cg_noSplash_e3c90177116dc6884b3a6ed315e4f4a4.pdf) | Giữ nhiều giả thuyết và đánh giá khả năng tương thích giữa hai biên. | Sinh lưới xác định trên ảnh đơn, phân nhóm theo độ cong chung và giữ các ứng viên khác nhau về vị trí đầu/cuối. Kim dùng RANSAC, bộ lọc hạt và thông tin theo thời gian. |
| [3] A. López et al., *Robust Lane Markings Detection and Road Geometry Computation*, IJAT, 11, 395–407, 2010. [Hồ sơ công bố](https://portalrecerca.uab.cat/en/publications/robust-lane-markings-detection-and-road-geometry-computation/) | Dùng đáp ứng dải sáng và khớp mô hình cặp vạch. | Dùng bề rộng tuyến tính theo hàng trong tọa độ ảnh, prior mềm ở ba hàng và ước lượng độ cong sau khi chiếu bỏ thành phần tuyến tính. |

Đóng góp của đề tài là cách kết hợp ba bước cho trường hợp độ cong làm mất điểm vạch: **bỏ phụ thuộc vào một đường dẫn thẳng**, tìm hai biên có **cùng độ cong biểu kiến**, rồi tinh chỉnh độ cong với trọng số theo độ tin cậy của ảnh. Đây là tuyên bố về bản thiết kế và kiểm chứng trong repo. Các kỹ thuật sinh nhiều giả thuyết, chấm đáp ứng ảnh và khớp cặp vạch đã có tiền lệ.

## Mô hình và cơ chế

Với $t=2(y-215)/105-1$, biểu diễn từng biên theo $x_i(t)=u_i+v_i t+a(t^2-1)$. Hai hệ số tuyến tính tự do trên mỗi biên, còn hệ số $a$ chung cho hai biên. Khi trừ hai biên, thành phần cong bị triệt tiêu và độ rộng là hàm tuyến tính theo hàng. Điều này giữ sự thay đổi bề rộng do phối cảnh và giảm độ tự do của độ cong từ hai xuống một. Giả định này yếu ở đoạn tách làn, nhập làn hoặc khi hai biên có độ cong biểu kiến khác rõ.

1. **Tích lũy đáp ứng ảnh.** Dùng cùng phép lọc dải sáng trắng/vàng như B0/B1. P quan sát 18 hàng từ 185 đến 270, trong đó 6 hàng phía trên 215 nhận trọng số 0,65. Giới hạn dưới giữ ở 270 để tránh vùng nắp xe có nhiều cạnh giả. Điểm một giả thuyết là trung bình có trọng số của đáp ứng trong cửa sổ ±2 px, chuẩn hóa và chặn ở 1. Điều này giảm ảnh hưởng của một điểm quá sáng và dung sai cho lưới.
2. **Tìm cặp vạch.** Quét các giá trị $a$ theo bước 4 px và tọa độ hai đầu theo bước 4 px. Với mỗi $a$, giữ tối đa 24 ứng viên khác nhau trên mỗi phía. Điểm cặp kết hợp trung bình tín hiệu (65%) với tín hiệu biên yếu hơn (35%), trừ chi phí độ rộng/tâm làn và chi phí độ cong. Prior dùng bề rộng tham chiếu `[88,188,280]` px và tâm `[326,333,340]` px ở các hàng 215, 270, 320, làm tròn từ trung vị DEV. Độ lệch dùng để chuẩn hóa lấy theo độ phân tán trên DEV và làm tròn để prior vẫn mềm. Ứng viên giao nhau hoặc có độ rộng ngoài miền hình học bị loại.
3. **Tinh chỉnh vững.** Tìm đỉnh dải sáng trong ±5 px quanh cặp thắng rồi khớp Huber. Trước khi cập nhật độ cong, chiếu véc-tơ $t^2-1$ khỏi không gian hai cột $[1,t]$ trên các hàng có tín hiệu. Nhờ đó phần tuyến tính không tự tạo bằng chứng cho độ cong. Hai biên cùng đóng góp vào một lượng hiệu chỉnh $a$, có điều chuẩn quanh phiếu thô, chặn ở một bước lưới và giới hạn độ cong đã khóa.

Liên hệ môn học gồm lọc Gaussian và phép cực đại lân cận ở bước tạo bằng chứng, tích lũy phiếu trong không gian tham số theo tinh thần Hough ở bước tìm giả thuyết, và bình phương tối thiểu có trọng số ở bước khớp. Thành phần xử lý chính cho C là mở trục độ cong trong không gian tích lũy. E3 kiểm tra trực tiếp bằng cách thu trục đó về một giá trị $a=0$.

## Dự đoán định lượng trước EVAL

Gọi $A$ là giới hạn $|a|$ do E2 khóa. Xét hai biên gần thẳng được dịch ngang cùng lượng $d(t^2-1)$. Bề rộng không đổi và độ cong tăng thêm $d$. Sau khi vượt $A$, ngay cả khi có toàn bộ điểm nhãn, tối ưu bình phương tối thiểu chỉ hấp thụ được độ cong tối đa $A$. Khi sai khác độ cong ban đầu giữa hai biên không đáng kể, phần dư ở hàng $t$ xấp xỉ $(d-A)(t^2-\operatorname{mean}(t^2))$. Ở đầu mút, hệ số bằng khoảng 0,635 với 22 hàng, nên sai số đầu mút lý tưởng vượt 5 px ở **$d\gtrsim A+7{,}87$ px**. Mốc này dự đoán lỗi đầu mút của mô hình lý tưởng. Ngưỡng Acc@5 từ ảnh còn phụ thuộc vào tìm vạch, cạnh nhiễu và lượng tín hiệu quan sát được, nên có thể bị vượt sớm hơn.

Dự đoán thứ hai là P đầy đủ giữ điểm tốt hơn biến thể `P_no_curves` trên tầng cong rõ. Nếu E3 không quan sát được hiệu ứng này, điểm tăng của P cần được quy về các thay đổi khác hoặc ghi là chưa xác định.

## Thiết kế đánh giá

| Mã | Thiết kế |
| --- | --- |
| E1 | 400 ảnh EVAL thật. Báo Acc@5 theo tầng, ba ca lỗi hình học, đối chứng ghép mức tín hiệu vạch và khoảng 95% lấy mẫu lại theo clip cho chênh lệch của P. |
| E2 | 600 ảnh DEV. Lưới 27 cấu hình, ba giá trị cho mỗi tham số. Ưu tiên Acc@5 cong rõ khi gần thẳng không kém B0 quá 2 điểm phần trăm. Dùng trung bình ba tầng phá hòa, sau đó lấy mức giới hạn độ cong nhỏ hơn. |
| E3 | Cùng EVAL. Tắt lần lượt độ cong, prior cặp vạch, các hàng quan sát thêm và tinh chỉnh vị trí. B0/B1 giữ nguyên thuật toán và tập dữ liệu. |
| E4 | Ảnh thật theo khoảng độ vồng, và tối đa 20 ảnh gần thẳng từ các clip khác nhau. Trước biến dạng, yêu cầu mỗi biên có tối thiểu 9 điểm ứng viên gốc trong 5 px quanh nhãn. Tiêu chí lọc dựa vào bằng chứng đầu vào của baseline, nên kết quả này mô tả trường hợp ban đầu có tín hiệu vạch tốt. Dịch cả ảnh và nhãn trên cùng ảnh gốc theo mức $d$. Ngưỡng vận hành của P là 75% Acc@5, yêu cầu dưới ngưỡng ở hai mức liên tiếp. |

Chạy tuần tự từ thư mục gốc. Lượt đầu chọn ứng viên phối cảnh, lượt hai khóa bước kiểm tra lại cả cặp vạch trên DEV.

```powershell
.\.venv\Scripts\python.exe experiments\lane_curvature\e2_parameters.py --output-dir experiments/outputs/lane_curvature/research_perspective/e2
.\.venv\Scripts\python.exe experiments\lane_curvature\e2_verify_pair.py
$laneParams = 'experiments/outputs/lane_curvature/e2/selected_params.json'
.\.venv\Scripts\python.exe experiments\lane_curvature\e1_diagnostic.py --params $laneParams
.\.venv\Scripts\python.exe experiments\lane_curvature\e3_ablation.py --params $laneParams
.\.venv\Scripts\python.exe experiments\lane_curvature\e4_breakpoint.py --params $laneParams
```

## Kết quả trước khi cải tiến đầu mút

### E1 · Ảnh thật và độ ổn định theo clip

| Tầng EVAL | Ảnh / clip trong tầng | B0 | B1 | P trước cải tiến | P hiện tại | P − B0, điểm phần trăm (khoảng 95%) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Gần thẳng | 134 / 134 | 52,87% | 42,50% | 51,87% | **60,62%** | +7,75 [4,05; 11,52] |
| Cong nhẹ | 133 / 88 | 57,66% | 48,46% | 57,02% | **62,56%** | +4,90 [1,44; 8,44] |
| Cong rõ | 133 / 49 | 38,89% | 38,04% | 39,87% | **45,61%** | +6,72 [2,84; 10,41] |
| Toàn EVAL | 400 / 188 | 49,81% | 43,00% | 49,59% | **56,27%** | +6,46 |

Bảng dùng Acc@5 trên cùng EVAL, lấy đều theo ảnh. Khoảng 95% là percentile bootstrap 5.000 lượt lấy lại nguyên clip, tính chênh lệch trên cùng ảnh. Khi cho mỗi clip trọng số bằng nhau, P hơn B0 lần lượt 7,75, 4,21 và 7,46 điểm phần trăm. Ở cong rõ, MAE chặn 50 của P giảm từ 21,24 xuống 16,23 px so với B0. Trên nhóm 17 ảnh mỗi tầng được ghép mức tín hiệu vạch, Acc@5 của P là 74,73%, 60,29% và 64,84%. Nhóm nhỏ này bổ trợ phân tích và vẫn có thể khác về mật độ xe hoặc điều kiện sáng.

### E2 · Chọn tham số trên DEV

Khóa `A=16 px`, trọng số prior cặp `0,05` và phạt cong `0,18`. Acc@5 gần thẳng, cong nhẹ và cong rõ lần lượt là **48,15%, 54,86%, 45,36%**. Mức sàn gần thẳng là 45,14%. Khi tăng A từ 16 lên 24 và 32 px tại hai tham số còn lại đã chọn, điểm DEV không đổi. Tăng khoảng tìm kiếm chưa có ích ở các ảnh DEV khi chi phí độ cong đã ưu tiên giả thuyết gần thẳng. Ở A=16 và prior 0,05, tăng phạt cong từ 0,035 lên 0,09 rồi 0,18 cho Acc@5 cong nhẹ lần lượt **52,67%, 54,31%, 54,86%**. Với phạt 0,18, tăng prior từ 0,05 lên 0,12 rồi 0,22 đưa Acc@5 cong rõ từ **45,36% xuống 44,98% và 44,49%**. Đây là lý do giữ prior mềm. Hình trung gian minh họa một ca DEV có độ cong được sử dụng và chênh lệch lớn so với B0, chỉ chọn để biểu diễn cơ chế sau khi khóa tham số.

### E3 · Thành phần nào đóng góp

Chênh lệch Acc@5 so với P đầy đủ, theo điểm phần trăm trên 389 ảnh EVAL đã qua sàng lọc tự động.

| Biến thể | Gần thẳng | Cong nhẹ | Cong rõ |
| --- | ---: | ---: | ---: |
| Ép độ cong bằng 0 | +1,83 | −1,28 | −3,50 |
| Bỏ prior cặp vạch | −12,60 | −9,83 | −8,74 |
| Bỏ 6 hàng quan sát thêm | −1,71 | +0,14 | +3,60 |
| Bỏ tinh chỉnh | −4,02 | −5,88 | −2,98 |

Bật giả thuyết cong có lợi ở tầng cong rõ, còn ép thẳng tốt hơn ở tầng gần thẳng. Prior cặp vạch có lợi ở cả ba tầng. Sáu hàng bổ sung giúp ở tầng gần thẳng nhưng làm giảm điểm ở tầng cong rõ trên EVAL. Dữ liệu hỗ trợ giả thuyết rằng vùng xa có thể thêm nhiễu hoặc đoạn biên khác hình dạng, song phép ablation này chỉ xác nhận hiệu ứng điểm số. Giữ cấu hình đã khóa. Ở tầng cong rõ, P vẫn cao hơn B0 sau khi ép thẳng, nên phần cải thiện tổng còn đến từ việc thay cách tìm và ghép vạch.

### E4 · Điểm gãy quan sát được

Có **17 clip** vượt tiêu chí đủ điểm vạch ban đầu, dưới mức tối đa 20 clip. Bảng sau trích các mức chính từ phép biến dạng đó.

| Độ vồng thêm | B0 | B1 | P | Độ cong tuyệt đối trung bình P ước lượng |
| --- | ---: | ---: | ---: | ---: |
| 0 px | 90,37% | 77,14% | **86,36%** | 1,37 px |
| 4 px | 74,73% | 70,99% | **79,14%** | 1,97 px |
| 8 px | 61,90% | 70,72% | **66,18%** | 3,03 px |
| 12 px | 56,15% | 71,79% | **58,69%** | 3,77 px |
| 24 px | 45,59% | 73,40% | **48,80%** | 5,25 px |
| 56 px | 23,66% | 45,05% | **31,68%** | 4,35 px |

**Điểm gãy vận hành của P trong phép thử nằm trong khoảng (4, 8] px độ vồng thêm**, với 8 px là mức đầu tiên dưới 75% và 12 px xác nhận. P gãy muộn hơn B0 theo tiêu chí này (B0 dưới ngưỡng từ 4 px) nhưng B1 đạt điểm cao hơn P từ 8 px đến hết dải quét. Ở mức +8 px, P mới ước lượng độ cong trung bình 3,03 px, và không ảnh nào chạm giới hạn 16 px. Do đó mức giảm sớm phù hợp với hiện tượng đánh giá thấp độ cong từ ảnh, còn ngưỡng toán học 23,875 px mô tả khả năng biểu diễn khi có nhãn. Lượt khớp lý tưởng trên nhãn ở +20 px cho lỗi đầu mút trung bình 2,76 px và ở +24 px cho 5,30 px, nhất quán với mốc lý tưởng. Hai ngưỡng trả lời hai câu hỏi riêng. Các khoảng ảnh thật từ 8 px trở lên có dưới 10 clip mỗi khoảng, nên chưa đủ để suy ra ngưỡng vận hành trên đường thực.

Kết quả hỗ trợ hiệu quả trên bộ EVAL thật đã chọn và cho thấy lợi ích của giả thuyết cong khi cô lập trong E3. Trong biến dạng mạnh, P có xu hướng đánh giá thấp độ cong, và B1 linh hoạt hơn khi hai parabol được khớp riêng. P luôn xếp hạng và trả về một cặp ứng viên. Khi vạch che khuất hoặc cạnh nhiễu thắng tích lũy, tọa độ trả về vẫn có thể lệch xa nhãn. Bốn thí nghiệm dùng ảnh RGB đơn và cùng thước đo ảnh thật ở E1/E3, với các tham số của P được khóa trên DEV.

## Phiên bản trước · Theo dõi P cho demo video

App mặc định chạy P từng ảnh trên các khung video để giữ cùng phương pháp với E1–E4. Bộ theo dõi dưới đây chỉ chạy khi bật **Theo dõi video (bản mở rộng)**. Hai chế độ có nhãn riêng trên màn hình.

P ở E1–E4 nhận từng ảnh riêng. Trên clip 10 giây đầu của Udacity, hai mép làn ở vùng gần đường chân trời hẹp hơn đáng kể so với prior ảnh CULane. Ví dụ, ở khung đầu, hai đường B0 cách nhau khoảng 17 px tại hàng 215, trong khi tìm kiếm P ảnh đơn yêu cầu ít nhất 24 px. Khi vạch trắng bên phải đi qua khoảng trống của nét đứt, ứng viên từ một biên khác có thể thắng. Phụ thuộc vào từng khung làm thay đổi độ rộng và vị trí đường đột ngột. [Video gốc](https://github.com/udacity/CarND-Advanced-Lane-Lines/blob/master/project_video.mp4)

Kế thừa từ Kim là dùng tính liên tục theo thời gian và đánh giá tính tương thích của hai biên. Chế độ demo dùng một cách khác để thực hiện: lấy trung vị của tối đa 15 ước lượng bề rộng và tâm từ B0 khi các điểm ảnh hỗ trợ cả hai biên, suy ra hàng hội tụ, rồi bắt đầu lấy bằng chứng phía dưới hàng đó. Điểm của cặp cong bị trừ thêm theo sai lệch với cặp đã theo dõi ở khung trước. Ở đoạn gần camera, hệ số dốc từng biên được chỉnh thêm khi tối thiểu bốn hàng có tín hiệu sơn đồng thuận. Hai biên vẫn giữ hệ số bậc hai chung. Bộ theo dõi cập nhật mạnh hơn khi có nhiều bằng chứng và tạm giữ nghiệm khi tín hiệu yếu. Tệp mới, phát lại hoặc thay cảnh lớn sẽ xóa trạng thái. Các bước này được cài đặt trong `video.py`. [Kim, Mục III–IV](https://escholarship.org/content/qt50n0c8cg/qt50n0c8cg_noSplash_e3c90177116dc6884b3a6ed315e4f4a4.pdf) · [Mã bộ theo dõi](../src/lane_curvature/video.py)

| Phương pháp | P95 chuyển động ngang giữa hai khung | Chuyển khung có điểm nhảy >15 px | MAE tại điểm sơn nhìn thấy |
| --- | ---: | ---: | ---: |
| B0 | 7,83 px | 28 / 249 | 4,12 px |
| P từng ảnh | 42,60 px | 142 / 249 | 7,69 px |
| P theo video | 1,62 px | 0 / 249 | 1,47 px |

Độ dịch chuyển chấm trên đủ 250 khung, tại các hàng chấm điểm chuẩn, trong tọa độ ảnh 640×360. Đây là chỉ số độ ổn định và có chứa cả chuyển động thật của làn. Độ bám dùng 41 tâm vạch sơn nhìn thấy, xác nhận bằng mắt trên sáu khung lấy cách đều gần hai giây. Các khoảng trống của nét đứt không được gán. Theo mẫu này, P theo video đạt 38/41 điểm trong 5 px, B0 đạt 30/41 và P từng ảnh đạt 21/41. Đây là kiểm tra demo trên clip dùng để phát triển chế độ theo dõi. Điều kiện camera và pha chuyển làn khác có thể cho kết quả khác, đặc biệt nếu B0 khởi tạo nhầm. Chế độ ảnh và benchmark E1–E4 tiếp tục dùng P từng ảnh. [Video so sánh](../experiments/outputs/lane_demo/video_stability/so_sanh_baseline_p_cu_p_video.mp4) · [Điểm tham chiếu](../experiments/lane_curvature/udacity_demo_visible_points.csv) · [Số liệu độ bám](../experiments/outputs/lane_demo/video_stability/visible_alignment.csv)

```powershell
.\.venv\Scripts\python.exe experiments\lane_curvature\video_diagnostic.py experiments\outputs\lane_demo\duong_cong_10s.mp4 --visible-points experiments\lane_curvature\udacity_demo_visible_points.csv
```

## Phiên bản trước · Bổ sung tín hiệu đầu mút và thích ứng góc camera

Bản P ở mục kết quả phía trên được giữ trong mã ở dòng `P_previous`. Phiên bản ghi ở mục này được giữ ở dòng `P_endpoint` để đối chiếu với P mới nhất. Các số trong mục này mô tả lượt chạy trước. Mỗi lần suy luận chỉ đọc ảnh hiện tại.

### Cơ chế và nguồn

- **Kéo dài phạm vi bằng chứng khi có vạch thật.** Aly (2008), Mục II-D, chỉnh và mở rộng spline bằng tín hiệu ảnh, rồi kiểm tra lại hình học. Ở đây các hàng 275–320 được dùng trong cả lúc xếp hạng và khớp cặp parabol, nhưng mỗi biên phải có ít nhất bốn hàng có phản hồi sơn phù hợp, trong đó ít nhất hai hàng trong bốn hàng đầu khoảng mở rộng. Điều kiện nối tiếp ngăn một mẩu phản xạ đơn lẻ ở nắp xe chi phối nghiệm. Các hàng thêm lấy ridge sáng trắng/vàng, với ngưỡng trắng tương đối so với trung vị độ sáng mặt đường. [Aly](https://arxiv.org/pdf/1411.7113#page=4)
- **Điều chỉnh vùng tìm với phối cảnh.** Yoo và cộng sự (2017) dùng tín hiệu điểm tụ để lọc ứng viên vạch. P chỉ lấy gợi ý phối cảnh từ hai đường thẳng khi mỗi bên có đủ điểm ảnh phân bố qua ba dải, bề rộng tăng hợp lý và hình học ảnh cho thấy cặp biên hội tụ gần vùng tìm kiếm. Khi đó, P giảm ảnh hưởng từ phần trên hàng hội tụ và chấm độ rộng theo cặp gợi ý của ảnh hiện tại. Các ứng viên thắng vẫn là đường cong của P. Yoo ước lượng điểm tụ bằng bỏ phiếu các giao điểm đoạn thẳng. [Yoo et al., IEEE T-ITS 2017](https://doi.org/10.1109/TITS.2017.2679222)
  Ở lượt đầu, 46 trong 57 lần nhảy lớn trên clip demo trùng với lúc nhánh phối cảnh bật hoặc tắt. Khi biên trái vẫn có ít nhất tám điểm phù hợp trải qua ba dải và hình học gợi ý hội tụ gần vùng tìm, bản cuối vẫn xét prior hẹp dù một dải vạch phải bị thiếu. Nếu biên phải quá yếu, biên trái chỉ đặt một prior rộng cho khoảng cách hai biên, sau đó vạch phải vẫn phải được tìm từ đáp ứng ảnh. Thiết kế dự phòng này được điều chỉnh sau khi phân tích clip demo. Sau đó chạy lại lưới DEV rồi cố định cấu hình trước lượt EVAL cuối. Clip demo vì vậy là dữ liệu chẩn đoán thiết kế.
- **Tâm vạch dưới pixel.** Kế thừa ý tưởng xấp xỉ Taylor quanh tâm ridge của Steger (1998). P nội suy đỉnh theo ba mẫu ngang khi mẫu chính lớn hơn cả hai mẫu kề. Dịch chuyển được chặn ở nửa pixel trước khớp Huber. Steger dùng hướng pháp tuyến từ Hessian và mô hình đa tỉ lệ. [Steger, IEEE TPAMI 1998](https://doi.org/10.1109/34.659930)

### Dự đoán trước khi đánh giá

Với mô hình minh họa parabol một biên, sai số phép đo độc lập có cùng phương sai, phương sai dự đoán tại `y=320` tỉ lệ với $v^T(X^T X)^{-1}v$, trong đó $X$ gồm ba cột $[1,t,t^2]$ trên hàng có tín hiệu và $v=[1,1,1]^T$. Từ 185–270 chỉ số này là 10,38. Nếu bổ sung bốn hàng đúng ở 275–290, nó giảm còn 2,25. Mô hình thực dùng trọng số Huber và ghép hai biên nên con số này là minh họa hình học, không phải dự đoán trực tiếp cho Acc@5. E1 báo thêm lỗi đầu gần và đầu xa, còn E3 tắt riêng bằng chứng sơn gần để kiểm tra tác dụng thực tế. Giả thuyết vận hành là đầu gần cải thiện khi có bằng chứng sơn đủ mạnh, với điều kiện DEV bảo vệ điểm gần thẳng và sai số đầu mút trên cong rõ so với P trước đó.

### Kết quả sau cải tiến đầu mút

E2 chạy 72 cấu hình trên 600 DEV. Lượt chọn yêu cầu Acc@5 gần thẳng ít nhất 47,15%, tức trong vòng một điểm phần trăm của P trước, và sai số đầu mút tầng cong rõ không tăng. Cấu hình khóa là giới hạn độ cong 16 px, trọng số hình học 0,12, phạt cong 0,18, trọng số sơn gần 0,12 và vùng chính bắt đầu tại hàng 215. Cấu hình đạt 48,58% gần thẳng và 47,17% cong rõ trên DEV. Trọng số sơn gần 0,24 không được chọn vì tăng lỗi đầu mút ở nhiều cấu hình. [Lưới 72 cấu hình](../experiments/outputs/lane_curvature/e2/ranking.csv) · [Cấu hình khóa](../experiments/outputs/lane_curvature/e2/selected_params.json) · [Ảnh trung gian](../experiments/outputs/lane_curvature/e2/pipeline_stages.png)

| E1 thật | Ảnh | B0 Acc@5 | B1 Acc@5 | P trước Acc@5 | P hiện tại Acc@5 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Gần thẳng | 134 | 52,87% | 42,50% | 60,62% | 57,99% |
| Cong nhẹ | 133 | 57,66% | 48,46% | 62,56% | 63,72% |
| Cong rõ | 133 | 38,89% | 38,04% | 45,61% | 49,83% |
| Toàn bộ | 400 | 49,81% | 43,00% | 56,27% | 57,18% |

Ở tầng cong rõ, P tăng 4,22 điểm phần trăm so với phiên bản trước, khoảng 95% lấy mẫu lại theo clip là [0,85; 7,44]. Lỗi đầu xa giảm 24,59 → 21,98 px, đầu gần giảm 31,23 → 30,84 px và lỗi lớn nhất trong bốn đầu mút giảm 34,24 → 32,53 px, các số lấy trung bình theo ảnh với mức chặn 50 px. Ở tầng gần thẳng, P giảm 2,63 điểm so với bản trước trên EVAL dù vượt B0 5,12 điểm. Kết quả gần thẳng trên DEV vì vậy không chuyển nguyên vẹn sang ảnh đánh giá. [E1](../experiments/outputs/lane_curvature/e1/summary.csv) · [Khoảng 95% theo clip](../experiments/outputs/lane_curvature/e1/paired_comparison.csv)

E3 trên ảnh qua sàng lọc cho thấy khi tắt giả thuyết cong, Acc@5 cong rõ giảm **3,52 điểm** và gần thẳng tăng **2,73 điểm**. Tắt sơn gần làm cong rõ giảm **0,63 điểm**, tắt dưới pixel giảm **0,11 điểm**, còn tắt điều chỉnh phối cảnh làm tăng **0,48 điểm**. Hiệu quả của điều chỉnh phối cảnh rõ hơn trên clip đã dùng để tìm lỗi, còn CULane không cho thấy lợi ích tổng hợp của bước này. [Ablation](../experiments/outputs/lane_curvature/e3/delta_from_p_pp.csv)

E4 vẫn tìm thấy mốc vận hành tại **+8 px**. P đạt 81,42% trước biến dạng, 75,40% ở +4 px, 68,32% ở +8 px và 65,51% ở +12 px. P hiện tại chịu tốt hơn P trước ở +8 và +12 px, nhưng ngưỡng quan sát ở các mức đã quét giữ nguyên và B1 vẫn mạnh hơn P ở độ cong lớn. Kết quả này không thay đổi mốc hình học lý tưởng 23,875 px. [E4 có kiểm soát](../experiments/outputs/lane_curvature/e4/controlled_summary.csv)

| P từng ảnh trên clip mẫu Udacity | B0 | P trước | P hiện tại |
| --- | ---: | ---: | ---: |
| MAE ở 41 điểm sơn đã kiểm tra | 4,12 px | 7,69 px | 1,62 px |
| P95 độ dịch chuyển giữa hai khung | 7,83 px | 42,60 px | 6,61 px |
| Số chuyển khung có ít nhất một điểm nhảy >15 px | 28 / 249 | 142 / 249 | 11 / 249 |

Clip trên đã được dùng để chẩn đoán bước phối cảnh. Đối chiếu thêm `challenge_video.mp4` cùng nguồn, gồm 484 khung và chưa có điểm nhãn, P cải thiện P95 độ dịch chuyển **72,75 → 42,51 px**, nhưng vẫn cao hơn B0 **32,06 px**. Số lần nhảy >15 px là 216/483 với P hiện tại, 282/483 với P trước và 121/483 với B0. Do đó có bằng chứng cải thiện độ ổn định so với P trước trên hai clip, nhưng P vẫn có thể kém B0 ở cảnh khó. Phép đo dịch chuyển cũng bao gồm chuyển động thật của làn. [Video đối chiếu từng ảnh](../experiments/outputs/lane_demo/video_framewise/so_sanh_p_tung_khung.mp4) · [Độ bám](../experiments/outputs/lane_demo/video_framewise/visible_alignment.csv) · [Clip challenge gốc](https://github.com/udacity/CarND-Advanced-Lane-Lines/blob/master/challenge_video.mp4) · [Độ ổn định challenge](../experiments/outputs/lane_demo/video_framewise_challenge/stability.csv)

## Thử nghiệm · Tìm cặp biên theo phối cảnh và kiểm tra độ cong

Bản `P_endpoint` thường đánh giá thấp độ cong khi chỉ có bằng chứng ở một đoạn ngắn, hoặc chọn nhầm một biên liền kề rồi kéo sai cả đầu mút. Trên 150 ảnh DEV và các clip DEV qua sàng lọc, thử nghiệm tìm đường theo hàng bằng quy hoạch động rồi khớp spline trong hành lang quanh nghiệm cũ chỉ thay đổi nhẹ điểm ảnh thật. Ở cấu hình giữ phạt cong 0,18, đối chứng +12 px đạt 69,20% trước khi khớp spline và 67,95% khi dùng hành lang ±8 px. Nguyên mẫu đó cho thấy giới hạn của việc chỉnh hình dạng quanh một nghiệm đã chọn, nên lượt thử tiếp theo thay đổi bước chọn nghiệm. [Jiao và cộng sự, ICRA 2019, tìm đường bằng quy hoạch động](https://arxiv.org/abs/1903.02765) · [Wang, Teoh và Shen, 2004, dùng spline cho biểu diễn vạch](https://doi.org/10.1016/j.imavis.2003.10.003)

### Cơ chế và nguồn tham khảo

- **Kiểm tra hướng thu hẹp của cặp vạch.** Với hai parabol có chung hệ số bậc hai, bề rộng ảnh $w(y)$ là tuyến tính. P ngoại suy $w(168)$ từ bề rộng ở hàng 215 và 320 rồi trừ chi phí bão hòa $\lambda_f z^2/(1+z^2)$, với $z=w(168)/14$. Hàng 168 gần trung vị suy ra từ bề rộng nhãn trên DEV ở cả ba tầng. Chi phí này xếp hạng trực tiếp các cặp giả thuyết và giới hạn ảnh hưởng khi góc máy lệch. Khi bằng chứng từ ảnh xác lập được phối cảnh hẹp riêng, P dùng giả thuyết phối cảnh của ảnh. Yoo và cộng sự dùng điểm tụ để lọc ứng viên, còn chi phí ở đây được dựng từ độ rộng của cặp parabol. [Yoo và cộng sự, IEEE T-ITS 2017](https://doi.org/10.1109/TITS.2017.2679222)
- **Kiểm định lại giả thuyết cong mạnh.** P giữ một nghiệm bảo thủ và một nghiệm có bán kính tìm kiếm độ cong lớn hơn, cùng tinh chỉnh bằng Huber. Giả thuyết thứ hai chỉ thắng khi vẫn bám cùng cặp biên ở giữa ảnh, có tín hiệu ở mỗi bên, ít nhất một vạch có bằng chứng sơn gần và điểm ảnh tăng đủ sau khi tổng hợp ba dải hàng. Mỗi dải dùng phản hồi dải sáng giảm theo khoảng cách đến đường dự đoán. Điểm thưởng biên yếu hạn chế việc một bên đẹp làm che sai bên còn lại. Kim dùng nhiều giả thuyết và chấm mức tương thích giữa vạch, còn P bổ sung phép đối chiếu hai nghiệm theo dải ảnh và theo từng biên trong một ảnh đơn. [Kim, IEEE T-ITS 2008, mục III–IV](https://escholarship.org/content/qt50n0c8cg/qt50n0c8cg_noSplash_e3c90177116dc6884b3a6ed315e4f4a4.pdf) · [Mã P](../src/lane_curvature/proposed.py)

### Giao thức kiểm chứng

E2 chạy 96 cấu hình trên 600 ảnh DEV thật và 20 clip DEV biến dạng theo mức +0, +8, +12 và +16 px. Cấu hình được chọn theo trung bình của Acc@5 cong rõ trên ảnh thật và Acc@5 trung bình ở ba mức cong nhân tạo khác 0. So với `P_endpoint`, điều kiện bảo vệ yêu cầu giữ hoặc cải thiện Acc@5 và sai số đầu mút ở cong rõ thật, đồng thời cho phép giảm tối đa một điểm phần trăm ở ảnh gần thẳng, ảnh cong nhẹ và mức +0 px. E1, E3 và E4 đọc tệp tham số đã khóa. E3 đo riêng tác dụng của chi phí phối cảnh, nhánh cong rộng và phép kiểm định, cùng đối chứng ép thẳng. Giữ nguyên cách tính Acc@5, các mẫu EVAL và tiêu chí hai mức liên tiếp dưới 75% của E4. EVAL đã được dùng để báo cáo các bản P trước, nên kết quả so phiên bản là đối chiếu trên tập cố định đã sử dụng trong dự án. [Xếp hạng DEV](../experiments/outputs/lane_curvature/research_perspective/e2/ranking.csv) · [Cấu hình khóa](../experiments/outputs/lane_curvature/research_perspective/e2/selected_params.json)

Cấu hình khóa dùng trọng số hình học cặp 0,24, trọng số thu hẹp phối cảnh 0,12, phối trộn 25% tín hiệu sơn sáng với đáp ứng dải sáng và giới hạn nhánh mở rộng 24 px. Trên DEV, Acc@5 của ứng viên ở gần thẳng, cong nhẹ và cong rõ là 48,47%, 51,72% và 47,25%, so với 48,58%, 51,89% và 47,17% của `P_endpoint`. Sai số đầu mút cong rõ giảm 31,32 → 30,83 px. Acc@5 trung bình ở +8, +12 và +16 px tăng 68,07% → 75,19%. [Ảnh ví dụ trên DEV](../experiments/outputs/lane_curvature/research_perspective/e2/pipeline_stages.png) · [Tổng hợp DEV biến dạng](../experiments/outputs/lane_curvature/research_perspective/e2/controlled_summary.csv)

### Kết quả EVAL và video

| E1 · Acc@5 trên ảnh thật | B0 | P dùng tín hiệu đầu mút | P thử nghiệm phối cảnh |
| --- | ---: | ---: | ---: |
| Gần thẳng | 52,87% | 57,99% | 55,90% |
| Cong nhẹ | 57,66% | 63,72% | 58,56% |
| Cong rõ | 38,89% | 49,83% | 47,44% |

Ở nhóm cong rõ, đầu xa tăng sai số 21,98 → 23,93 px, đầu gần tăng 30,84 → 31,85 px và đầu mút xấu nhất trên mỗi ảnh tăng 32,53 → 33,77 px. Đây là các trung bình với mức chặn 50 px. Chênh lệch Acc@5 so với P trước là −2,39 điểm phần trăm ở cong rõ, khoảng 95% theo clip [−5,39, 0,45], và −5,16 điểm ở cong nhẹ, khoảng [−8,47, −1,98]. Ảnh 04890 có sai số đầu mút giảm 50,0 → 11,1 px. Ảnh 02520 mất biên trái và sai số đầu mút tăng 5,1 → 50,0 px. Hai ảnh được chọn theo mức thay đổi cực đại mỗi chiều. [E1](../experiments/outputs/lane_curvature/research_perspective/e1/summary.csv) · [Khoảng 95%](../experiments/outputs/lane_curvature/research_perspective/e1/paired_comparison.csv) · [Hai ảnh đối chiếu](../experiments/outputs/lane_curvature/research_perspective/e1/revision_examples.png)

E3 trên toàn EVAL cho thấy bỏ cổng kiểm định và luôn dùng nhánh cong rộng làm Acc@5 cong rõ giảm 4,39 điểm. Bỏ chi phí phối cảnh làm sai số đầu mút cong rõ tăng 0,41 px, đồng thời điểm cong nhẹ tăng 3,23 điểm. E4 của bản thử giảm điểm ở +8 px và +12 px, tăng ở +20 px từ 52,94% lên 57,49%, đồng thời giảm sai số đầu mút ở +20 px từ 39,74 xuống 33,37 px. Điểm gãy vẫn ở **+8 px** theo cùng tiêu chí. Mốc 31,875 px là giới hạn đầu mút lý tưởng của họ parabol với giới hạn 24 px, dùng nhãn để kiểm tra khả năng biểu diễn. [E3](../experiments/outputs/lane_curvature/research_perspective/e3/summary.csv) · [E4](../experiments/outputs/lane_curvature/research_perspective/e4/controlled_summary.csv) · [Đồ thị E4](../experiments/outputs/lane_curvature/research_perspective/e4/curvature_sweep.png)

Trên video 10 giây, số lần dịch ngang trên 15 px giảm 11 → 8 trên 249 chuyển khung, trong khi MAE ở 41 điểm sơn tăng 1,62 → 1,98 px. Trên clip khó, số lần dịch trên 15 px tăng 216 → 250 trên 483 chuyển khung. Clip khó chưa có nhãn. Chỉ số biến động bao gồm thay đổi thật của vị trí vạch trong ảnh. [Video 10 giây](../experiments/outputs/lane_demo/video_perspective/so_sanh_p_tung_khung.mp4) · [Clip khó](../experiments/outputs/lane_demo/video_perspective_challenge/stability.csv)

## P hiện tại · Kiểm tra lại cả cặp vạch

Phân tích hai ảnh E1 của lượt thử trên cho thấy cần kiểm tra cả thay đổi do prior phối cảnh và thay đổi do độ cong. P hiện tại tạo hai kết quả từ cùng một ảnh, một từ phiên bản đầu mút và một từ phương pháp phối cảnh ở trên. Với từng biên, P tính chênh lệch bằng chứng dải sáng ở xa, giữa và gần, rồi tổng hợp với trọng số 0,25, 0,40 và 0,35. P lựa chọn ứng viên phối cảnh khi điểm tổng hợp tăng, không biên nào mất quá 0,045 điểm hỗ trợ và không đầu gần nào mất quá 0,05 điểm. Giá trị trung vị dịch ngang trên đoạn giữa phải nằm trong 12 px ở từng biên. Khi điều kiện không đạt, P trả kết quả của phiên bản đầu mút. Đây là phép kiểm định lại cả cặp trên từng ảnh, với chi phí dành riêng cho phát hiện đổi sang vạch liền kề. Việc giữ nhiều giả thuyết có tiền lệ ở Kim. [Kim, mục III–IV](https://escholarship.org/content/qt50n0c8cg/qt50n0c8cg_noSplash_e3c90177116dc6884b3a6ed315e4f4a4.pdf) · [Mã P](../src/lane_curvature/proposed.py)

E2 thử 27 tổ hợp ngưỡng trên cùng 600 ảnh và 20 clip DEV, với ứng viên phối cảnh đã cố định. Các phương án sát điểm tốt nhất trong 0,1 điểm phần trăm ưu tiên độ dịch giữa hai cặp nhỏ hơn. Giới hạn 12 px được chọn thay cho 22 hoặc 35 px. Acc@5 cong rõ DEV tăng 47,17% → 47,66%. Sai số đầu mút trung bình giảm 31,32 → 31,13 px. Acc@5 trung bình ở +8, +12 và +16 px tăng 68,07% → 71,36%. Hai thử nghiệm khác từng được cân nhắc là spline quanh nghiệm cũ và dịch riêng đầu mút khi bốn hàng sơn đồng thuận. Tinh chỉnh cục bộ đầu mút tăng Acc@5 DEV cong rõ tối đa khoảng 0,35 điểm phần trăm, đồng thời sai số đầu mút xấu nhất trung bình gần như giữ nguyên. [Xếp hạng E2 cuối](../experiments/outputs/lane_curvature/e2/ranking.csv) · [Tham số cuối](../experiments/outputs/lane_curvature/e2/selected_params.json)

### Đối chiếu P hiện tại với B0, B1 và phiên bản trước

| E1 · 400 ảnh thật | Số ảnh | B0 | B1 | P trước | P hiện tại |
| --- | ---: | ---: | ---: | ---: | ---: |
| Gần thẳng | 134 | 52,87% | 42,50% | 57,99% | 57,26% |
| Cong nhẹ | 133 | 57,66% | 48,46% | 63,72% | 62,78% |
| Cong rõ | 133 | 38,89% | 38,04% | 49,83% | 50,41% |
| Toàn bộ | 400 | 49,81% | 43,00% | 57,18% | 56,82% |

P chọn ứng viên qua lần kiểm tra cuối trên 76/400 ảnh, gồm 18/133 ảnh cong rõ. So với P trước trên cong rõ, mức tăng là 0,58 điểm phần trăm, với khoảng 95% lấy lại theo clip [0,08, 1,14]. Sai số đầu mút xấu nhất trung bình giảm 32,53 → 32,31 px, còn B0 là 38,88 px. Ở gần thẳng và cong nhẹ, Acc@5 giảm lần lượt 0,73 và 0,94 điểm phần trăm. Vì EVAL đã được xem trong các lượt nghiên cứu trước, các khoảng này mô tả độ biến thiên theo clip trên tập cố định. [Số liệu E1](../experiments/outputs/lane_curvature/e1/summary.csv) · [Khoảng 95%](../experiments/outputs/lane_curvature/e1/paired_comparison.csv) · [Ảnh tăng và giảm độ bám đầu mút](../experiments/outputs/lane_curvature/e1/revision_examples.png)

E3 cho thấy khi bỏ bước kiểm tra cả cặp vạch, Acc@5 giảm 2,97 điểm phần trăm ở cong rõ và 4,22 điểm ở cong nhẹ. Khi ép cả hai phương án về đường thẳng, điểm cong rõ giảm 50,41% → 47,10% và điểm gần thẳng tăng 57,26% → 60,35%. Khi chỉ bỏ nhánh cong rộng, Acc@5 cong rõ giữ ở 50,41% trên cùng ảnh EVAL. Bước khớp cong nói chung có đóng góp ở tầng cong rõ, còn lượt bỏ thành phần này chưa xác nhận tác dụng riêng của việc mở thêm dải tìm kiếm. [E3](../experiments/outputs/lane_curvature/e3/summary.csv)

Trong E4 trên 17 clip, Acc@5 tại +20 px tăng 52,94% → 57,35% và sai số đầu mút xấu nhất trung bình giảm 39,74 → 34,30 px. Sai số đầu mút giảm ở mọi mức từ +0 đến +40 px, ở +48 và +56 px cả hai chạm mức chặn 50 px. Điểm gãy vận hành của P vẫn là +8 px. B1 đạt 71,26% ở +20 px và 73,40% ở +24 px. Vì E4 đổi hình dạng một cách có kiểm soát, các mức này mô tả sức chịu cong trong phép thử, với độ cong đường thật được báo theo các khoảng riêng. [E4](../experiments/outputs/lane_curvature/e4/controlled_summary.csv) · [Ảnh so sánh trên cùng clip E4](../experiments/outputs/lane_curvature/e4/paired_example.png)

Trên clip 10 giây, B0, P trước và P hiện tại lần lượt có 28, 11 và 8 lần dịch trên 15 px trong 249 chuyển khung. MAE trên 41 điểm sơn lần lượt là 4,12, 1,62 và 1,95 px. Trên clip khó, ba phương pháp lần lượt có 121, 216 và 222 lần dịch trên 15 px trong 483 chuyển khung. P hiện tại giảm P95 độ dịch từ 42,51 xuống 41,70 px, với số lần dịch lớn vẫn cao hơn P trước. Độ ổn định ngoài clip mẫu vẫn là giới hạn. App mặc định và E1–E4 dùng cùng cấu hình P từng ảnh, và bước kiểm tra lại cả cặp chỉ đọc ảnh đang hiển thị. [Video so sánh B0, P trước và P hiện tại](../experiments/outputs/lane_demo/video_compare/so_sanh_p_tung_khung.mp4) · [Số liệu video khó](../experiments/outputs/lane_demo/video_compare_challenge/stability.csv)

Khi phối cảnh thích ứng cho hai phương án cùng tập ứng viên, P dùng lại tập đó. Kiểm tra với cách chạy hai lượt cho đầu ra giống từng tọa độ trên 400 ảnh EVAL và 250 khung clip mẫu. Trên máy thử nghiệm, tính bằng chứng ảnh, B0 và P tốn trung vị 24,9 ms mỗi khung và P95 29,4 ms trên clip mẫu sau khi khởi động. Thời gian này đo riêng xử lý ảnh. [Adapter demo](../src/lane_curvature/demo_plugin.py)

## P video · Bám vạch theo chuyển động

Một bộ lọc trung bình có thể làm đường vẽ ít giật dù nó đang bám nhầm mép. Trên clip cua gắt, P từng khung có 168 lần dịch trên 15 px và bản theo dõi trước giảm xuống 30. Tuy vậy, sai số trung bình của bản theo dõi trước ở 30 điểm sơn kiểm tra là 22,25 px. Vì vậy lượt này đo đồng thời thay đổi giữa khung và sai số so với các điểm sơn.

P video mới giữ hai đường cong riêng. Nó chiếu các điểm có tín hiệu ở khung trước sang khung hiện tại bằng Lucas–Kanade kim tự tháp, rồi chỉ dùng các điểm qua được kiểm tra đi–về. Sau đó, quy hoạch động nối các ứng viên vạch trên từng hàng trong vùng lân cận dự đoán. Khớp có điều chuẩn sai phân bậc hai tạo đường liên tục và dùng tín hiệu ảnh để sửa vị trí từng đầu. Hình học cặp làn hạn chế việc chọn lan can hoặc vạch ở làn bên cạnh. Khi vạch bên phải có đủ tín hiệu, bề rộng tham chiếu thay đổi dần theo ảnh. Phần hiển thị kết thúc ở vùng gần chân trời nếu hai biên dự đoán chạm nhau. P video vẫn có thể lệch khi đi vào một đoạn tối dài, bị che khuất hoặc khởi tạo nhầm.

Lucas–Kanade kim tự tháp theo Bouguet, và tìm đường liên tục bằng quy hoạch động có tiền lệ trong phát hiện làn của Jiao và cộng sự. Phần triển khai của nhóm kết hợp các điểm đã kiểm tra đi–về với dải tìm kiếm bám theo hai biên độc lập, ưu tiên độ rộng thay đổi chậm và khớp sai phân bậc hai trong tọa độ ảnh. Cách này sử dụng cùng ý tưởng theo dõi nhiều bằng chứng qua thời gian như Kim, với một mô hình chuyển động và cách chấm ứng viên khác. [Bouguet](https://web.stanford.edu/class/cs231m/references/pyr-lucas-kanade-feature-tracker-bouget.pdf) · [Jiao và cộng sự](https://arxiv.org/abs/1903.02765) · [Kim](https://escholarship.org/content/qt50n0c8cg/qt50n0c8cg.pdf) · [Mã bộ theo dõi](../src/lane_curvature/video_follow.py)

| Clip | Điểm sơn đo tay | MAE P từng khung | MAE P video trước | MAE P video mới | Lần dịch >15 px ở vùng y≥230, theo cùng thứ tự |
| --- | ---: | ---: | ---: | ---: | ---: |
| Qua bóng cầu | 19 | 17,21 px | 11,63 px | 3,81 px | 123 → 20 → 4 / 299 |
| Cua gắt liên tiếp | 30 | 13,26 px | 22,25 px | 4,25 px | 156 → 28 → 18 / 249 |
| Clip mẫu đầu | 41 | 1,95 px | 1,47 px | 2,07 px | 8 → 0 → 0 / 249 |

MAE là trung bình sai số ngang trên những điểm sơn nhìn thấy. Hai clip khó dùng sáu khung mỗi clip ở tọa độ ảnh 640×360. Trên vạch vàng đôi, điểm bên trái nằm ở dải sơn sát làn xe. Số lần dịch bao gồm cả chuyển động thật và được tính ở cùng miền hàng từ 230 đến 320 cho mọi phương pháp. Các clip là dữ liệu kiểm tra demo đã dùng trong quá trình phát triển bộ theo dõi. E1–E4 vẫn chấm P từng ảnh và chế độ mặc định của app dùng cùng bản đó. [Nhãn hai clip khó](../experiments/lane_curvature/difficult_video_visible_points.csv) · [Video bóng cầu](../experiments/outputs/lane_demo/video_tracking_bong_cau/so_sanh_theo_doi_video.mp4) · [Video cua gắt](../experiments/outputs/lane_demo/video_tracking_cua_lien_tiep/so_sanh_theo_doi_video.mp4)

```powershell
.\.venv\Scripts\python.exe experiments\lane_curvature\video_diagnostic.py experiments/outputs/lane_demo/duong_cong_kho_cua_lien_tiep_10s.mp4 --tracking --visible-points experiments/lane_curvature/difficult_video_visible_points.csv --output-dir experiments/outputs/lane_demo/video_tracking_cua_lien_tiep
```

## P với hai nguồn bằng chứng dải sơn

Bước xếp hạng của P cũ lấy cực đại đáp ứng ridge trong một lân cận ngang quanh ứng viên. Một dải sáng hẹp có thể tạo nhiều đỉnh, và hai ứng viên đi qua hai mép của cùng một vạch có thể nhận điểm tương tự. Bản thử thêm một nhánh định vị tâm dải. Top-hat trắng với phần tử cấu trúc ngang 1×21 làm rõ dải sáng hẹp. Giữ đoạn liên thông theo hàng dài 2–20 px và phù hợp màu sơn, tính tâm có trọng số tương phản rồi tích lũy phiếu mềm quanh tâm. Nhánh này tạo một cặp parabol bằng cùng bộ tìm kiếm hình học của P, có thể chọn cặp vạch khác với nhánh ridge.

Phép kiểm định giữ cả đáp ứng ridge và đáp ứng ở tâm dải. Với mỗi biên, chênh lệch điểm là 65% từ bản đồ có tâm dải và 35% từ ridge gốc. Điểm dùng các dải xa, giữa, gần với trọng số 0,18, 0,35, 0,47, vì vị trí dự đoán ở hai đầu nhạy với ngoại suy. Điểm tổng hợp ưu tiên cả biên yếu. Nếu dịch từ 22 px ở giữa ảnh, cả hai biên phải có mức tăng rõ. Nếu ứng viên qua kiểm định, mô hình từ nhánh tâm dải được dùng. Bài báo López và cộng sự gợi ý chấm ứng viên bằng tín hiệu ridge và ràng buộc cặp làn. Nhánh top-hat tham khảo cách định vị tâm dải của package Hà trong repo. Phần triển khai ở đây là sinh hai nghiệm từ hai nguồn bằng chứng, ghép và kiểm tra lợi ích theo dải hàng trên cả cặp trong một ảnh. [López và cộng sự](https://portalrecerca.uab.cat/en/publications/robust-lane-markings-detection-and-road-geometry-computation/) · [Tâm vạch của Hà](../src/ha/common.py) · [Mã nhánh tâm dải](../src/lane_curvature/stripe_evidence.py)

**Dự đoán ghi trước khi chạy EVAL của lần sửa này.** Khi phần vạch còn có tín hiệu, dùng tâm dải sẽ giảm thiên lệch sang mép, và phép kiểm định phải cải thiện điểm ở khoảng biến dạng +8 đến +20 px. Cả hai nhánh giữ cùng họ parabol và giới hạn cong rộng 24 px, nên giới hạn biểu diễn lý tưởng vẫn khoảng 31,875 px cho sai số đầu mút 5 px. Điểm gãy vận hành vẫn dùng mức 75% ở hai bước liên tiếp. Nó có thể xuất hiện sớm hơn giới hạn hình học nếu cặp vạch đúng mất khỏi tập ứng viên. Pilot DEV cho phép hai biên cong độc lập trong dải rộng làm giảm Acc@5 cong rõ từ 44,32% xuống khoảng 36–39% nếu chọn thẳng ứng viên đó trên 150 ảnh DEV, nên lượt này giữ hình học cặp.

### Kết quả của phiên bản tâm dải

E2 chạy 27 cấu hình trên 600 ảnh DEV và 20 clip DEV có biến dạng. Cấu hình được chọn dùng bản đồ tâm dải cho nhánh thứ hai, trọng số tín hiệu gần 0,28 và biên lợi ích tối thiểu 0,01. Điều kiện chọn yêu cầu điểm cong rõ và lỗi đầu mút trên ảnh DEV đạt ít nhất mức của P trước, với biên giảm tối đa một điểm phần trăm ở gần thẳng, cong nhẹ và mức nhân tạo +0 px. Điểm trung bình ở +8, +12, +16 và +20 px trên DEV tăng 69,74% → 71,51%. [Khóa E2](../experiments/outputs/lane_curvature/final/e2/selected_params.json) · [Khảo sát](../experiments/outputs/lane_curvature/final/e2/ranking.csv) · [Ảnh các bước](../experiments/outputs/lane_curvature/final/e2/pipeline_stages.png)

| E1 · Acc@5 | Ảnh | B0 | B1 | P trước | P bản nộp |
| --- | ---: | ---: | ---: | ---: | ---: |
| Gần thẳng | 134 | 52,87% | 42,50% | 57,26% | 59,16% |
| Cong nhẹ | 133 | 57,66% | 48,46% | 62,78% | 63,74% |
| Cong rõ | 133 | 38,89% | 38,04% | 50,41% | 52,03% |
| Toàn bộ | 400 | 49,81% | 43,00% | 56,82% | 58,31% |

Trong tầng cong rõ, sai số đầu mút xấu nhất trung bình giảm từ 32,31 xuống 31,24 px. Sai số đầu gần trung bình giảm từ 30,71 xuống 29,20 px. Chênh lệch Acc@5 cong rõ so với P trước là +1,62 điểm phần trăm, với khoảng 95% lấy lại theo clip [0,08, 3,09]. Phép kiểm định chọn cặp từ nhánh mới trên 92/400 ảnh. Các khoảng này mô tả độ biến thiên trên EVAL đã dùng trong các phiên bản trước của dự án. [E1](../experiments/outputs/lane_curvature/final/e1/summary.csv) · [Đối chiếu theo clip](../experiments/outputs/lane_curvature/final/e1/paired_comparison.csv) · [Ca cải thiện và ca giảm](../experiments/outputs/lane_curvature/final/e1/revision_examples.png)

E3 bỏ riêng bản đồ tâm dải đưa Acc@5 cong rõ từ 52,03% về 50,41%. Ép các phương án về đường thẳng đưa điểm tầng này về 47,13%. Điều này tách tác dụng định vị cặp vạch bằng tâm dải khỏi tác dụng của mô hình cong. [E3](../experiments/outputs/lane_curvature/final/e3/summary.csv)

E4 có 17 clip. Ở +8 px, điểm tăng 69,79% → 74,73%. Ở +20 px, điểm tăng 57,35% → 64,97% và lỗi đầu mút giảm 34,30 → 26,69 px. B1 đạt 71,26% ở +20 px trong phép biến dạng chung. Mức +8 px vẫn ở dưới 75% và mức +12 px xác nhận, nên điểm gãy vận hành giữ ở +8 px. Kết quả phù hợp với dự đoán cải thiện ở dải cong vừa đến mạnh, đồng thời cho thấy giới hạn biểu diễn lý tưởng vẫn lạc quan so với suy luận từ ảnh. [E4](../experiments/outputs/lane_curvature/final/e4/controlled_summary.csv) · [Điểm gãy](../experiments/outputs/lane_curvature/final/e4/breakpoint.json)

Với bộ theo dõi video, trên clip cua gắt MAE ở 30 điểm sơn kiểm tra của B0, P từng khung và P video lần lượt là 24,58, 14,24 và 4,28 px. Số lần dịch ngang trên 15 px tại các hàng từ 230 đến 320 lần lượt là 164, 152 và 17 trên 249 chuyển khung. Trên clip bóng cầu, P video có MAE 3,81 px ở 19 điểm sơn và 4 chuyển khung trên 299 vượt ngưỡng này. Đây là kiểm tra demo, còn bảng CULane E1–E4 dùng P từng ảnh. [So sánh clip cua gắt](../experiments/outputs/lane_demo/final_cua_gat/so_sanh_theo_doi_video.mp4) · [So sánh clip bóng cầu](../experiments/outputs/lane_demo/final_bong_cau/so_sanh_theo_doi_video.mp4)

## P dùng hướng tiếp tuyến của vạch

P tạo thêm một cặp ứng viên bằng cách chấm đồng thời tâm dải sơn và hướng của ứng viên. Tích gradient Sobel sau khi làm trơn tạo tensor cấu trúc cục bộ. P so hướng tiếp tuyến suy ra từ tensor với đạo hàm của từng đường cong ngay tại hàng đang xét. Hướng của hai mép đối diện trên cùng một vạch được xem là tương đương qua góc kép. Độ mạnh của tensor giảm khi vùng ảnh thiếu tương phản hoặc có nhiều hướng, nên một vùng mờ ít tác động lên điểm. Sau khi khớp, từng biên có thể chuyển sang ứng viên mới nếu bằng chứng có hướng tăng đủ trên toàn đoạn. Các hàng gần hai đầu được nhân trọng số 1,4 và hai biên cuối vẫn phải giữ đúng thứ tự. [Mã đo hướng](../src/lane_curvature/directional_evidence.py) · [Mã chọn biên](../src/lane_curvature/proposed.py)

López và cộng sự dùng hướng ridge và độ mạnh ridge khi khớp cặp vạch bằng RANSAC. P dùng ý tưởng chấm theo hướng tiếp tuyến trong phép quét parabol hiện có, rồi kiểm tra từng biên với ứng viên tâm sơn. Một thử nghiệm khác dựa trên quy hoạch động của Jiao và cộng sự nối các độ lệch theo hàng và cho phép hai biên có phần hiệu chỉnh bậc ba riêng. Trên DEV, cấu hình nối điểm 12 px có thể đẩy Acc@5 cong rõ từ 47,84% lên 48,33%, đồng thời sai số đầu mút tăng từ 31,07 lên 31,47 px. Nhánh nối điểm được giữ trong mã thí nghiệm để tái lập. [López và cộng sự](https://portalrecerca.uab.cat/en/publications/robust-lane-markings-detection-and-road-geometry-computation/) · [Jiao và cộng sự](https://arxiv.org/abs/1903.02765) · [Thử nghiệm nối điểm](../experiments/lane_curvature/e2_paths.py)

Trên 600 ảnh DEV và các clip DEV biến dạng, E2 chọn trọng số hướng 0,40 và ngưỡng lợi ích từng biên 0,05. Acc@5 DEV cong rõ tăng 47,84% → 48,49% và gần thẳng tăng 48,82% → 52,02%. Sai số đầu mút DEV cong rõ giảm 31,07 → 30,80 px. E1, E3 và E4 đọc cấu hình đã khóa. [Khóa E2](../experiments/outputs/lane_curvature/direction_candidate/e2/selected_params.json) · [Xếp hạng cấu hình](../experiments/outputs/lane_curvature/direction_candidate/e2/ranking.csv)

| E1 · Acc@5 | Ảnh | B0 | B1 | P tâm dải | P tâm và hướng vạch |
| --- | ---: | ---: | ---: | ---: | ---: |
| Gần thẳng | 134 | 52,87% | 42,50% | 59,16% | 63,28% |
| Cong nhẹ | 133 | 57,66% | 48,46% | 63,74% | 64,25% |
| Cong rõ | 133 | 38,89% | 38,04% | 52,03% | 52,70% |
| Tổng | 400 | 49,81% | 43,00% | 58,31% | 60,09% |

Trong 133 ảnh cong rõ, lỗi đầu mút lớn nhất trung bình giảm 31,24 → 31,01 px. Lỗi đầu gần giảm 29,20 → 28,67 px. Acc@5 cong rõ của P mới hơn P tâm dải 0,67 điểm phần trăm. Khoảng 95% khi lấy mẫu lại theo clip là [−1,02; 2,26] điểm phần trăm, nên mức tăng còn nhỏ so với biến thiên mẫu. EVAL đã được sử dụng để đánh giá các phiên bản trước của dự án. [E1](../experiments/outputs/lane_curvature/direction_candidate/e1/summary.csv) · [E3 tắt tín hiệu hướng](../experiments/outputs/lane_curvature/direction_candidate/e3/summary.csv)

Trong E3, giữ cùng nguồn bằng chứng và buộc ứng viên là đường thẳng làm Acc@5 cong rõ giảm 52,70% → 46,65% và lỗi đầu mút tăng 31,01 → 34,10 px. Gần thẳng, biến thể này đạt 65,26%. Đây là phần đối chứng kiểm tra trực tiếp đóng góp của mô hình cong. [Đối chứng E3](../experiments/outputs/lane_curvature/direction_candidate/e3/summary.csv)

Trên 17 clip E4, P đạt 75,53% ở +8 px, so với 74,73% của bản tâm dải. Hai bước liên tiếp dưới 75% bắt đầu ở +12 px, muộn hơn một bước của phép quét. Ở +20 px, P đạt 63,37% so với 64,97% của bản tâm dải và 71,26% của B1. Đây là giới hạn quan trọng của P khi biến dạng mạnh. [E4](../experiments/outputs/lane_curvature/direction_candidate/e4/controlled_summary.csv) · [Điểm gãy](../experiments/outputs/lane_curvature/direction_candidate/e4/breakpoint.json)

### Tìm lại vạch trên video

Trên cua tay áo, vạch phân làn vàng có thể rời khỏi hành lang quanh dự đoán khung trước. Khi vết bám hiện tại thiếu sơn vàng, P video tìm các thành phần liên thông HSV trong toàn bề ngang ảnh. Dải ứng viên phải trải đủ theo chiều dọc và khớp một đường cong đều. Khi hai khung gốc liên tiếp xác nhận ứng viên gần nhau, bộ theo dõi khởi tạo lại phía trái và dịch vùng tìm biên phải cùng hướng trước khi chấm tín hiệu hiện tại. Bước tìm lại dựa trên màu vàng nên khả năng giúp ích phụ thuộc màu và độ rõ của vạch. Cách xác nhận qua nhiều khung tham khảo bài toán duy trì giả thuyết của Kim. [Kim](https://escholarship.org/content/qt50n0c8cg/qt50n0c8cg.pdf) · [Mã theo dõi](../src/lane_curvature/video_follow.py)

| Clip kiểm tra | Điểm vạch thấy rõ | MAE B0 | MAE P từng khung | MAE P video | Chuyển khung dịch >15 px của P video |
| --- | ---: | ---: | ---: | ---: | ---: |
| Cua tay áo, ngược sáng | 16 | 107,37 px | 76,48 px | 9,68 px | 36/249 |
| Cua gắt liên tiếp | 30 | 24,58 px | 14,64 px | 4,28 px | 17/249 |
| Bóng cầu | 19 | 14,00 px | 17,21 px | 3,81 px | 4/299 |

Clip cua tay áo lấy giây 35 đến 45 của `harder_challenge_video.mp4`. Trước bước tìm lại vạch, P video có MAE 66,37 px và 57/249 lần dịch ở hàng y≥230 trên clip này. B0 chỉ phủ 13/16 điểm nên MAE của B0 tính trên 13 điểm có dự đoán. Số lần dịch đo chuyển động ngang giữa hai khung liên tiếp ở hàng y≥230, gồm cả chuyển động thật. Các điểm chọn thủ công trên phần sơn nhìn thấy phục vụ kiểm tra demo. Một số đầu xa vẫn lệch khi cua gắt hoặc nắng gắt xóa tương phản. [Video gốc Udacity](https://github.com/udacity/CarND-Advanced-Lane-Lines/blob/master/harder_challenge_video.mp4) · [Nhãn điểm cua tay áo](../experiments/lane_curvature/hairpin_video_visible_points.csv) · [So sánh B0 và P video, 25 fps](../experiments/outputs/lane_demo/oriented_cua_tay_ao/B0_vs_P_video_25fps.mp4)

## Hiệu chỉnh độc lập ở đầu xa

Quan sát clip cua phải ánh sáng đều ở giây 6,2 cho thấy vạch phải có độ võng 11,11 px so với dây cung qua hai đầu đoạn đo. P tâm và hướng vạch chỉ tạo 3,15 px ở cùng hàng đo. P mới lấy cặp biên của P trước làm điểm xuất phát rồi thử hiệu chỉnh riêng từng biên. Hiệu chỉnh là hàm bậc hai hoặc bậc ba theo khoảng cách đến hàng nối. Cả giá trị lẫn độ dốc của hiệu chỉnh đều bằng 0 ở hàng nối. Vì vậy phần đường từ hàng nối trở xuống giữ nguyên tọa độ, và tại chỗ nối hai đoạn có cùng tiếp tuyến.

Ứng viên được chấm bằng tâm vạch, độ mạnh ridge và mức khớp hướng tiếp tuyến. Các hàng lấy mẫu dày hơn ở đầu xa, gồm các hàng phía trên miền dự đoán cũ nếu hai vạch còn phân biệt được. Mỗi biên của cặp gốc phải có tín hiệu đủ mạnh ở ít nhất sáu hàng thuộc đoạn 231–255 trước khi đầu xa được hiệu chỉnh. Ứng viên cũng phải có tín hiệu qua nhiều hàng, giữ được phần giữa và giữ thứ tự của hai biên. Nếu mức cải thiện theo ảnh dưới ngưỡng, P giữ biên cũ. Ý tưởng khớp đường cong sau bước khởi tạo tham khảo Aly. P dùng hiệu chỉnh cục bộ có ràng buộc nối và kiểm tra riêng từng biên trong tọa độ ảnh. [Aly](https://arxiv.org/abs/1411.7113) · [López và cộng sự](https://portalrecerca.uab.cat/en/publications/robust-lane-markings-detection-and-road-geometry-computation/) · [Mã hiệu chỉnh](../src/lane_curvature/far_curve.py)

E2 khóa hàng nối y=240 và ngưỡng lợi ích 0,50 sau khi chạy 600 ảnh DEV và phép quét trên 20 clip DEV. Trên 200 ảnh DEV cong rõ, bước mới kích hoạt ở 5 ảnh. Sai số xa trung bình giảm 15,79 → 15,72 px, còn Acc@5 thay đổi từ 48,49% lên 48,52%. Đầu xa có ít tín hiệu hoặc lẫn vạch vẫn dùng P trước. `bend_px` trong E1 và E4 là độ uốn của parabol khởi tạo. Cờ `far_corrected` cho biết có bước hiệu chỉnh cục bộ hay không. [Cấu hình khóa](../experiments/outputs/lane_curvature/far_endpoint/e2/selected_params.json) · [Bảng xếp hạng DEV](../experiments/outputs/lane_curvature/far_endpoint/e2/ranking.csv)

Trên clip cua phải ánh sáng đều, ở giây 6,2 độ võng của vạch phải được đánh dấu là 11,11 px. P cũ tạo 3,15 px và P mới tạo 9,24 px. Trong khoảng giây 4–8, sai số ngang trung bình ở bốn điểm đầu xa giảm 9,56 → 0,85 px. B0 đạt 6,65 px. Trên cả clip, với 78 điểm đánh dấu tại chín khung, sai số trung bình giảm 1,86 → 1,30 px. Đây là clip dùng để nhận diện lỗi và kiểm tra bản sửa. Chuỗi 300 khung cho thấy 10/299 lần dịch quá 15 px ở các hàng trên 240 của P mới, so với 0/299 của P cũ. Vùng từ hàng 240 trở xuống có 0/299 lần ở cả hai bản. [Nhãn điểm](../experiments/lane_curvature/clean_curve_visible_points.csv) · [Ảnh đầu xa phóng to](../experiments/outputs/lane_demo/clean_curve_far_refinement/dau_xa_phong_to.png) · [Video đối chiếu](../experiments/outputs/lane_demo/clean_curve_far_refinement/B0_P_cu_P_moi.mp4)

| E1 · 400 ảnh thật | Acc@5 P cũ | Acc@5 P mới | Sai số đầu xa P cũ | Sai số đầu xa P mới |
| --- | ---: | ---: | ---: | ---: |
| Gần thẳng | 63,28% | 63,31% | 9,65 px | 9,62 px |
| Cong nhẹ | 64,25% | 64,25% | 13,54 px | 13,53 px |
| Cong rõ | 52,70% | 53,06% | 21,91 px | 21,56 px |

E1 kích hoạt hiệu chỉnh ở 20/400 ảnh, gồm 15/133 ảnh cong rõ. Ở 15 ảnh cong rõ này, lỗi đầu xa giảm trung bình 3,13 px. Khi tính cả 133 ảnh, mức giảm trung bình là 0,35 px với khoảng lấy mẫu lại 95% theo clip từ −0,08 đến 0,84 px. E3 kiểm tra cùng cấu hình sau khi tắt hiệu chỉnh đầu xa. Điểm gãy E4 giữ ở +12 px. Ở +32 px, Acc@5 thay đổi 46,66% → 46,93%. Cấu hình mới phù hợp với các đoạn cong có vạch rõ và bổ sung một thay đổi nhỏ trên toàn bộ EVAL đã dùng trong các vòng trước. [E1](../experiments/outputs/lane_curvature/far_endpoint/e1/summary.csv) · [E3](../experiments/outputs/lane_curvature/far_endpoint/e3/summary.csv) · [E4](../experiments/outputs/lane_curvature/far_endpoint/e4/controlled_summary.csv)

## Theo dõi qua nhiều khung trên đường có ánh sáng đều

Hai clip đánh giá là đoạn cao tốc và đoạn cua phải có hai vạch trắng. Phép đo duyệt đủ 550 khung nguồn để tính độ dịch giữa khung liên tiếp. Sai số ngang so với vạch thật tính trên 119 điểm đánh dấu đã có. Các clip bóng cầu, ngược sáng và bóng cây được loại khỏi phép đo này.

Trên cao tốc, đáp ứng sơn vàng bị chặn ở giá trị tối đa trên nhiều cột liền nhau. Điểm theo dõi có thể trôi tới mép dải dù nhiều hình liên tiếp vẫn thấy vạch. Bản mới tăng điểm theo khoảng cách ngang tới hai mép của dải màu vàng hẹp, có đối chiếu đáp ứng ridge. Ở cua phải, bộ khớp cũ dùng cùng hệ số điều chuẩn sai phân bậc hai cho mọi hàng. Bản mới giảm điều chuẩn ở đầu xa khi ba hàng liền nhau có bằng chứng vạch, cho phép đầu xa đổi hướng rõ hơn. Bản thử trước khi có kiểm tra lịch sử màu tạo hai bước nhảy ở gần giây 7,8. So lại từng ứng viên cho thấy nhánh tìm lại vạch vàng chọn vùng rìa đường trong cảnh hai biên trắng. Bản chốt yêu cầu bằng chứng màu vàng tích lũy qua nhiều khung trên chính vạch đang bám trước khi kích hoạt tìm lại.

Việc dùng nhiều giả thuyết theo thời gian tham khảo Kim. Tìm đường liên tục trên các hàng ảnh bằng quy hoạch động tham khảo Jiao và cộng sự. Phần bổ sung của P là ưu tiên tâm dải màu khi điểm bị bão hòa, điều chuẩn thay đổi theo tín hiệu ở ba hàng liên tiếp, và điều kiện kích hoạt khôi phục theo lịch sử màu của vạch. [Kim](https://escholarship.org/content/qt50n0c8cg/qt50n0c8cg.pdf) · [Jiao và cộng sự](https://arxiv.org/abs/1903.02765) · [Mã theo dõi](../src/lane_curvature/video_follow.py)

| Clip | Số khung | Điểm vạch | MAE B0 | MAE P video trước | MAE P video mới | Lần dịch >15 px của P video trước và mới |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Cao tốc | 250 | 41 | 4,12 px | 1,96 px | 0,63 px | 0 → 0 trên 249 |
| Cua phải vạch trắng | 300 | 78 | 5,61 px | 1,20 px | 1,03 px | 0 → 0 trên 299 |

Trong 12 điểm gần thuộc biên vàng cao tốc, sai số giảm 3,02 → 0,56 px. Trên bảy điểm đầu xa của clip vạch trắng, sai số giảm 2,31 → 1,29 px. Chỉ số dịch ngang cũng bao gồm chuyển động thật của vạch giữa hai khung. Hai clip đã được dùng để tìm lỗi và kiểm tra bản sửa, nên các số liệu này mô tả hiệu quả trên đúng cảnh thử. E1–E4 dùng P từng khung. [Kết quả cao tốc](../experiments/outputs/lane_demo/tracking_clean/duong_cong_10s/summary.csv) · [Kết quả cua phải](../experiments/outputs/lane_demo/tracking_clean/duong_cong_sang_deu_10s/summary.csv)

```powershell
.\.venv\Scripts\python.exe experiments\lane_curvature\video_suite.py --compare --framewise --output-dir experiments/outputs/lane_demo/tracking_clean_replay
```
