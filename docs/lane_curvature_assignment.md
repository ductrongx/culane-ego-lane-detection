# Bốn thí nghiệm phát hiện hai biên làn xe trên CULane

Tài liệu trình bày lượt chạy đang lưu trong [`result/`](../result/README.md), với **502 ảnh DEV và 502 ảnh EVAL** từ các clip nguồn tách biệt. Mỗi tập có 269 ảnh gần thẳng, 123 ảnh cong nhẹ và 110 ảnh cua rõ. [Nguồn dữ liệu, nhãn và tiêu chí phân tầng](culane_data.md)

## Tuyên bố thách thức

- **A. Bài toán và hạn chế.** Tìm tọa độ ngang của hai biên làn xe đang chạy từ một ảnh camera trước. Thách thức **C** là độ cong biểu kiến, đo bằng độ võng của đường giữa làn theo pixel trên ảnh rộng 640 px. Khi vạch cong, B0 có thể bỏ sót vạch trong cửa sổ quanh đường dẫn thẳng. Ngay cả với điểm vạch đúng, một đường thẳng vẫn có thể lệch ở hai đầu đoạn.
- **B. Cơ chế và dự đoán.** B0 lấy ứng viên quanh đường dẫn thẳng rồi khớp từng biên bằng Huber. P đưa giả thuyết cong vào bước tìm ứng viên và chấm cặp biên theo tín hiệu sơn, độ rộng và vị trí làn. E4 dùng giới hạn độ cong đã khóa trên DEV để dự đoán sai số khi khớp lý tưởng trên nhãn, rồi đo cả bộ dò từ ảnh. [Baseline B0](lane_curvature_baselines.md) · [Cơ chế của P](lane_curvature_proposed.md)
- **C. Tiêu chí kiểm chứng.** B0 và P được chấm trên cùng ảnh, cùng vùng đánh giá và cùng nhãn. **Acc@5** là tỷ lệ trong 44 điểm của hai biên có sai số ngang tối đa 5 px. Điểm thiếu tính sai. Sai số đầu mút của một ảnh là giá trị lớn nhất ở bốn đầu mút, chặn ở 50 px. Khi báo cáo theo nhóm, lấy trung bình chỉ số của các ảnh. [Mã chấm điểm](../src/lane_curvature/metrics.py)

## E1. B0 thất bại ở đâu và vì sao?

**Cách chạy.** Chấm B0 và P trên đủ 502 ảnh thật theo ba tầng. Khớp thêm đường thẳng và đường bậc hai trực tiếp trên cùng điểm nhãn để kiểm tra giới hạn hình học. Ghép ảnh theo nhóm camera, độ sáng mặt đường và tín hiệu sơn, rồi dùng thêm phép thử tăng độ cong trên cùng ảnh.

| Tầng EVAL | Ảnh | Clip trong tầng | B0 Acc@5 | P Acc@5 | Đường thẳng trên nhãn | Đường bậc hai trên nhãn |
|---|---:|---:|---:|---:|---:|---:|
| Gần thẳng | 269 | 157 | 57,57% | 73,55% | 100,00% | 100,00% |
| Cong nhẹ | 123 | 50 | 56,61% | 64,02% | 99,63% | 99,94% |
| Cua rõ | 110 | 43 | 35,37% | 45,81% | 94,07% | 99,44% |

Trên toàn tập, P đạt **65,13%** so với **52,47%** của B0, hơn **12,66 điểm phần trăm**. B0 giảm mạnh nhất khi chuyển từ cong nhẹ sang cua rõ, từ **56,61% xuống 35,37%**. Trong 110 ảnh cua rõ, B0 đạt **55,15%** ở 30 ảnh không mang cờ `supplement_needs_review` và **27,95%** ở 80 ảnh mang cờ về ánh sáng, sơn hoặc vật cản. Vì nhóm cua rõ có nhiều yếu tố gây nhiễu, phần giảm trên toàn tầng cần được đọc cùng các đối chứng dưới đây. [Bảng theo tầng](../result/e1/summary.csv) · [Điểm từng ảnh](../result/e1/per_image.csv)

### Ba ca lỗi trên ảnh thật

Ba ảnh thuộc ba clip khác nhau. Mỗi ảnh được chọn vì B0 dưới 75% Acc@5, đường thẳng khớp trên nhãn vẫn lệch đầu mút quá 5 px và đường bậc hai khớp nhãn tốt hơn.

| Khung hình | Độ võng C | B0 Acc@5 | P Acc@5 | Nơi B0 lệch nhất | Sai số đầu mút lớn nhất khi khớp thẳng trên nhãn |
|---|---:|---:|---:|---|---:|
| `02610` | 6,82 px | 50,00% | 84,09% | Đầu gần, 21,18 px | 8,58 px |
| `02010` | 6,55 px | 59,09% | 95,45% | Đầu xa, 17,58 px | 5,50 px |
| `02430` | 6,88 px | 59,09% | 100,00% | Đầu gần, 33,27 px | 7,99 px |

Cả ba ảnh đạt **100% Acc@5** khi khớp đường bậc hai trên nhãn. Đường thẳng trên nhãn vẫn sai ở đầu mút dù đã có vị trí vạch đúng, cho thấy giới hạn của mô hình thẳng. Sai số của B0 từ ảnh cao hơn nữa. Các chấm ứng viên trong hình cho thấy một số điểm lệch khỏi nhãn, rõ ở biên phải của khung `02430`. Khi đường dẫn thẳng lệch khỏi vạch cong, những điểm sai được đưa vào bước khớp và có thể kéo kết quả lệch thêm. [Hình ba ca lỗi](../result/e1/real_failure_examples.png) · [Số liệu ca lỗi](../result/e1/real_failure_examples.csv)

### Hai đối chứng về nguyên nhân

1. **Ghép 50 bộ ba ảnh thật.** Mỗi bộ có một ảnh ở mỗi tầng, cùng nhóm camera, chênh sáng không quá 20 mức xám và chênh tỷ lệ tín hiệu sơn ở biên yếu không quá 0,20 so với ảnh cua rõ. B0 đạt lần lượt **59,86% → 66,77% → 54,41%**. Điểm giảm ở tầng cua rõ, còn cong nhẹ cao hơn gần thẳng. Phép ghép giúp giảm sự khác biệt về điều kiện chụp giữa các tầng và vẫn cho thấy ảnh thật có nhiều nguồn biến thiên. [Bảng kết quả ghép](../result/e1/matched_summary.csv) · [Danh sách ảnh ghép](../result/e1/matched_sources.csv)
2. **Làm cong cùng 20 cảnh.** Tăng độ võng thêm 16 px làm B0 giảm **92,95% → 57,95%**, tức **35,00 điểm phần trăm**. P giảm **94,43% → 78,98%**, tức **15,45 điểm phần trăm**. Phép thử giữ cùng ảnh gốc, đồng thời dịch cả vạch và chi tiết nền theo từng hàng. Đây là bằng chứng trực tiếp về tác động của phép tăng độ cong trên các cảnh có tín hiệu vạch tốt. [Bảng đối chứng](../result/e1/controlled_summary.csv) · [Hình trước và sau](../result/e1/controlled_failure_examples.png)

**Cách đọc các mốc.** Khoảng **6,55–6,88 px** là độ võng vốn có của ba ảnh lỗi điển hình trong E1. Mốc **+8 px** ở E4 là lượng độ võng thêm vào 20 ảnh gần thẳng tại điểm gãy của B0 theo quy tắc 75% qua hai mức liên tiếp.

## E2. Khảo sát tham số và khóa cấu hình

**Cách chạy.** Từ 502 ảnh DEV, lấy 32 ảnh thật gồm 12 gần thẳng, 12 cong nhẹ và 8 cua rõ. Chọn thêm 8 cảnh DEV gần thẳng để tăng độ võng 16 px. Mỗi lượt thay một tham số quanh cấu hình gốc. B0 được quét trên 32 ảnh thật, còn P được quét cả trên ảnh thật và đối chứng.

| Tham số | Ba mức thử | Acc@5 theo thứ tự các mức | Cách đọc kết quả |
|---|---|---|---|
| B0, thang đo dải sáng | 0,75 / 1 / 1,5 | Gần thẳng **52,65 / 50,95 / 49,81%** | Thay đổi khoảng cách so độ sáng ở hai bên vạch. Khoảng cách nhỏ đạt điểm cao hơn trên mẫu gần thẳng. |
| B0, ngưỡng Huber | 1,5 / 3 / 6 px | Gần thẳng **52,46 / 50,95 / 48,48%** | Ngưỡng nhỏ giảm trọng số sớm hơn với ứng viên lệch xa đường khớp. |
| P, giới hạn cong mở rộng | 16 / 24 / 32 px | Cua rõ **26,99 / 26,14 / 26,14%**. Đối chứng +16 px đều **84,38%**. | Mở rộng giới hạn không cải thiện các mẫu đã đo. Lợi thế của mức 16 px đến từ nhóm cua rõ trong mẫu DEV. |
| P, trọng số ghép cặp | 0,12 / 0,24 / 0,36 | Cua rõ **26,99 / 26,14 / 26,14%**. Đối chứng **84,94 / 84,38 / 83,24%**. | Trọng số quyết định mức ảnh hưởng của ràng buộc hình học so với tín hiệu vạch. Tăng trọng số làm điểm đối chứng giảm trong lưới thử này. |
| P, tỷ trọng tín hiệu tâm vạch | 0 / 0,5 / 1 | Đối chứng **82,39 / 84,38 / 84,38%**. Gần thẳng **58,90 / 54,92 / 53,41%**. | Tín hiệu tâm vạch giúp các cảnh làm cong, còn trên mẫu gần thẳng điểm cao hơn khi tắt nhánh này. |
| P, trọng số hướng tiếp tuyến | 0 / 0,2 / 0,4 | Đối chứng **83,24 / 84,38 / 84,38%**. Cua rõ **26,70 / 26,14 / 26,14%**. | Chấm theo hướng vạch tăng nhẹ điểm đối chứng. Mẫu cua rõ thật cho xu hướng khác. |
| P, ngưỡng lợi ích nối đầu xa | 0,1 / 0,2 / 0,4 | Cua rõ đều **26,14%**. Đối chứng đều **84,38%**. | Các mức đã thử cho cùng điểm trên các nhóm này. |

**Vì sao khóa ở 16 px?** Điểm xếp hạng là trung bình Acc@5 của cong nhẹ, cua rõ và đối chứng +16 px. Ba cấu hình có cùng điểm gần thẳng **53,41%**, nên đều đạt điều kiện giảm tối đa 2 điểm phần trăm so với cấu hình gốc. Mức **16 px đạt 58,40%**, còn 24 và 32 px đều đạt **58,11%**. Script chọn lại `curve_limit` thành 16 px. `bend_limit` mặc định đã là 16 px, các tham số khác giữ giá trị cấu hình gốc. Chênh lệch xếp hạng chỉ **0,28 điểm phần trăm** tính từ số chưa làm tròn, nên đây là lựa chọn theo quy tắc trên mẫu DEV của lượt chạy. [Bảng xếp hạng](../result/e2/ranking.csv) · [Cấu hình đã khóa](../result/e2/selected_params.json)

Các hình E2 cho xem cùng một ảnh với ba giá trị tham số và các bước trung gian từ tín hiệu ảnh đến kết quả. [Bảng đầy đủ](../result/e2/summary.csv) · [Ảnh so sánh tham số](../result/e2/parameter_images.png) · [Ảnh các bước xử lý](../result/e2/pipeline_stages.png)

## E3. Bỏ mô hình cong làm thay đổi bao nhiêu?

**Cách chạy.** Chấm cả bốn cấu hình trên 502 ảnh EVAL. Phép so sánh chính giữa `P_no_far` và `P_straight_no_far` tắt hiệu chỉnh đầu xa ở cả hai nhánh. Nhánh thứ hai đặt `bend_limit=0` và `curve_limit=0`, giữ các thiết lập P còn lại. Nhờ vậy, chênh lệch giữa hai nhánh đo tác động của việc bỏ khả năng biểu diễn cong trong cấu hình này.

| Tầng EVAL | Ảnh | B0 Acc@5 | P đầy đủ | P tắt đầu xa | P tắt đầu xa và bỏ cong | Thay đổi khi bỏ cong |
|---|---:|---:|---:|---:|---:|---:|
| Gần thẳng | 269 | 57,57% | 73,55% | 73,54% | 76,07% | +2,53 điểm % |
| Cong nhẹ | 123 | 56,61% | 64,02% | 63,91% | 63,36% | −0,55 điểm % |
| Cua rõ | 110 | 35,37% | 45,81% | 45,29% | 44,34% | −0,95 điểm % |

**Giải thích.** Mức tăng ở ảnh gần thẳng phù hợp với giả thuyết rằng giới hạn về bậc một làm mô hình ít uốn theo tín hiệu nhiễu. Trên nhóm cua rõ, giữ mô hình cong tăng điểm, nhưng khi bỏ nó P vẫn hơn B0 **8,97 điểm phần trăm**. Kết quả cho thấy phần khớp cong có đóng góp nhỏ trên tập cua rõ này. E3 chưa xác định phần nào trong các bước tìm ứng viên, chấm tín hiệu vạch và ghép cặp giải thích phần cải thiện còn lại. [Bảng E3](../result/e3/summary.csv) · [Chênh lệch giữa các nhánh](../result/e3/delta_from_p_no_far_pp.csv) · [Biểu đồ ablation](../result/e3/ablation.png)

## E4. Điểm gãy của B0 và P

**Cách chạy.** Chọn 20 ảnh gần thẳng từ 20 clip EVAL, mỗi biên có ít nhất 9 ứng viên B0 nằm trong 5 px quanh nhãn trên ảnh gốc. Tăng độ võng cùng chiều uốn ban đầu, dịch ảnh và hai nhãn theo cùng lượng ngang có độ lớn `d·(1−t²)` tại mỗi hàng. Phép dịch giữ độ rộng làn tại từng hàng. Cùng 20 ảnh được dùng ở mọi mức. **Điểm gãy là mức đầu tiên trong hai mức thử liên tiếp có Acc@5 trung bình dưới 75%.** [Mã chọn ảnh và tính điểm gãy](../experiments/lane_curvature/assignment_controls.py)

| Độ võng thêm `d` | B0 Acc@5 | P Acc@5 | Khớp lý tưởng trên nhãn Acc@5 |
|---:|---:|---:|---:|
| 0 px | 92,95% | 94,43% | 100,00% |
| +4 px | 87,73% | 92,27% | 100,00% |
| +8 px | **74,20%** | 86,25% | 100,00% |
| +12 px | 64,20% | 81,36% | 100,00% |
| +16 px | 57,95% | 78,98% | 100,00% |
| +20 px | 52,05% | **67,84%** | 100,00% |
| +24 px | 48,30% | 62,05% | 91,93% |
| +32 px | 40,00% | 52,27% | **59,43%** |
| +40 px | 33,86% | 42,84% | 36,02% |
| +48 px | 29,77% | 36,02% | 26,82% |
| +56 px | 25,68% | 33,41% | 18,18% |

- **B0 gãy ở +8 px.** Hai mức +8 và +12 px đều dưới 75%. Đường thẳng không hấp thụ được độ cong tăng thêm, đồng thời cửa sổ lấy ứng viên bị ràng buộc quanh đường dẫn thẳng.
- **P gãy ở +20 px.** P còn đạt 78,98% ở +16 px, rồi dưới ngưỡng ở +20 và +24 px. Trong phép thử này, P chịu được thêm **12 px độ võng** trước khi gãy so với B0, theo các mức đã đo.
- **Khớp lý tưởng trên nhãn gãy ở +32 px.** Mức +24 px vẫn đạt 91,93%, rồi +32 và +40 px đều dưới ngưỡng. Tại +20 px, đối chứng dùng nhãn vẫn đạt 100%, trong khi P từ ảnh đạt 67,84%. Chênh lệch này phù hợp với việc P còn phải tìm đúng vạch và chọn đúng cặp biên từ tín hiệu ảnh.

Ở các mức +40 px trở lên, P có Acc@5 cao hơn phép khớp lý tưởng trên nhãn. Đối chứng này khớp bình phương tối thiểu với một hệ số cong chung và giới hạn 16 px. Acc@5 đếm số điểm đạt ngưỡng 5 px, nên một nghiệm có sai số lớn ở một số điểm vẫn có thể đạt Acc@5 cao hơn nghiệm tối ưu theo bình phương sai số.

**Đối chiếu dự đoán.** Với giới hạn độ cong chung `A = 16 px` và giả định ảnh gốc gần thẳng, phần dư lý tưởng khi `d > A` xấp xỉ `(d−A)·(t²−mean(t²))`. Công thức dự đoán sai số đầu mút vượt 5 px sau **+23,875 px**. Trên lưới đo, mức đầu tiên mà sai số đầu mút trung bình của đối chứng nhãn vượt 5 px là **+24 px**, đạt **5,70 px**. Với tiêu chí Acc@5 dưới 75% ở hai mức liên tiếp, lý thuyết dự đoán **+32 px** và đối chứng trên nhãn cũng gãy ở mức đó. P chạy từ ảnh gãy sớm hơn **12 px** so với đối chứng. Script ghi dự đoán trước khi đọc EVAL cho lượt chạy này. [Bảng E4](../result/e4/summary.csv) · [Điểm gãy](../result/e4/breakpoint.json) · [Dự đoán trước EVAL](../result/e4/prediction_before_eval.json) · [Đồ thị E4](../result/e4/curvature_sweep.png)

## Quy trình tái lập

Tạo `data/` theo hướng dẫn dữ liệu rồi chạy từ thư mục gốc. [Chuẩn bị CULane](culane_data.md)

```powershell
.\.venv\Scripts\python.exe experiments\lane_curvature\assignment.py
```

Lệnh mặc định ghi vào `result/`. Dùng `--output-dir result/recheck` để ghi một lượt kiểm tra riêng. `--phase dev` chạy E2 và ghi cấu hình khóa. `--phase eval` đọc cấu hình khóa trong cùng thư mục kết quả rồi chạy E1, E3 và E4. [Mã chạy bốn thí nghiệm](../experiments/lane_curvature/assignment.py)
