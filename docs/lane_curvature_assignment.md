# Bốn thí nghiệm theo đề bài trên CULane

## Tuyên bố thách thức

**A. Tác vụ và thách thức.** Tìm tọa độ ngang của hai vạch giới hạn làn xe đang chạy từ một ảnh camera trước. Thách thức C là độ cong biểu kiến trong ảnh. Đo C bằng độ võng của đường giữa hai vạch so với dây cung của đường bậc hai đã khớp, tính theo pixel trên ảnh rộng 640 px. Khi C tăng, một đường dẫn thẳng có thể bỏ sót điểm vạch ở những đoạn cong. Ngay cả khi cấp đúng điểm vạch, khớp một đường thẳng còn có sai số hình học, đặc biệt ở đầu mút.

Kết quả ghi trong tài liệu này dùng bản CULane gốc với 400 DEV và 400 EVAL từ các video nguồn tách biệt. Mỗi tập có 269 ảnh gần thẳng dưới 1,5 px, 123 ảnh cong nhẹ từ 1,5 đến dưới 3,5 px và 8 ảnh cua rõ. Nhãn tham chiếu lấy từ tọa độ spline của tác giả, chọn hai vạch giới hạn làn xe và lấy mẫu trên dải hàng 200–300. Ảnh đã được sàng theo ánh sáng, tín hiệu sơn và vật cản. Phản chiếu kính, bóng cục bộ và các vạch kế bên vẫn xuất hiện. Script chuẩn bị hiện bổ sung mức cua rõ lên 110 ảnh mỗi tập. [Nguồn, giấy phép và cách tạo dữ liệu](culane_data.md)

**B. Cơ chế và dự đoán.** B0 tìm đỉnh sáng gần đường dẫn thẳng và khớp từng biên bằng Huber. P đưa số hạng cong vào quét giả thuyết, sau đó ghép hai biên bằng tín hiệu sơn và ràng buộc độ rộng, vị trí làn theo phối cảnh. Điều này cho phép thử các đường đi bên ngoài cửa sổ lấy điểm của B0. Các bước liên hệ phát hiện đường sáng, tích lũy bằng chứng theo tham số, lọc ảnh và bình phương tối thiểu có trọng số. [Cơ chế và dự đoán gốc của P](lane_curvature_proposed.md)

Trên ảnh gần thẳng, E4 áp dụng cùng độ dịch ngang `d(t²−1)` cho ảnh và hai nhãn. Trục hàng `t` chạy từ −1 đến 1. Phép dịch giữ nguyên bề rộng làn tại từng hàng. Với giới hạn độ cong chung `A` do E2 khóa, mô hình lý tưởng khớp trực tiếp lên điểm nhãn còn dư xấp xỉ `(d−A)(t²−mean(t²))` khi `d > A`. Theo dự đoán, sai số đầu mút vượt 5 px khi `d > A + 7,875 px`. Cùng công thức cho đường Acc@5 lý tưởng trên 22 hàng. Runner ghi cả hai dự đoán vào `prediction_before_eval.json` trước khi đọc EVAL cho lượt chạy này. Dự đoán áp dụng cho mô hình độ cong chung và giả định có đủ điểm đúng. Bộ dò từ ảnh còn phụ thuộc chất lượng tín hiệu và có thể gãy sớm hơn.

**C. Cách đo.** Acc@5 là tỷ lệ trong 44 điểm có sai số ngang tối đa 5 px. Các bảng cũng ghi sai số đầu mút lớn nhất trên ảnh, chặn tại 50 px. B0 và P nhận cùng ảnh, cùng ROI và cùng nhãn ở mỗi so sánh. B0 dùng thiết lập hiện hành `ridge_scale=1` và `huber_px=3`. E2 giữ các thiết lập P đã có, khảo sát độ nhạy và khóa lại giới hạn cong trên DEV.

## Quy trình tái lập

Từ thư mục gốc, tạo `data/` theo tài liệu dữ liệu rồi chạy lệnh dưới đây.

```powershell
.\.venv\Scripts\python.exe experiments\lane_curvature\assignment.py
```

`--phase dev` chạy riêng E2. `--phase eval` đọc cấu hình E2 đã khóa và chạy ba thí nghiệm trên EVAL. Mặc định kết quả ở `result`. Các bản benchmark CULane trước đây đã được quan sát khi thiết kế quy trình này. Lượt chạy mới dùng một quy tắc khóa tham số chỉ đọc DEV.

| Thí nghiệm | Thiết kế | Tệp chính |
|---|---|---|
| E1 | Chấm đủ 400 ảnh thật theo tầng. Ghép thêm theo nhóm camera, độ sáng và tín hiệu sơn. Ba ca lỗi trên ảnh thật được kiểm tra lại bằng phép khớp đường thẳng và đường bậc hai trực tiếp trên nhãn. Phép thử cặp hình từ E4 giữ nguyên ảnh nguồn để kiểm soát nhiễu. | `e1/summary.csv`, `matched_summary.csv`, `real_failure_examples.png`, `controlled_failure_examples.png` |
| E2 | Đổi một tham số mỗi lượt trên 32 ảnh DEV phân tầng và 8 ảnh DEV đã tăng độ cong cho các tham số P. Cấp ba giá trị cho mỗi tham số trong bảy nhóm khảo sát. Dùng 12 gần thẳng, 12 cong nhẹ và toàn bộ 8 cua rõ của DEV. Xếp giới hạn cong theo trung bình cong nhẹ, cua rõ và phép thử tăng 16 px. Dùng mức giảm gần thẳng tối đa 2 điểm phần trăm so với cấu hình gốc làm điều kiện giữ điểm. | `e2/summary.csv`, `selected_params.json`, `parameter_images.png`, `pipeline_stages.png` |
| E3 | Chấm B0 và P đầy đủ. Đối chứng chính giữ cùng P và tắt nối đầu xa ở cả hai nhánh. Một nhánh giữ không gian cong, một nhánh đặt hai giới hạn cong bằng 0 để chỉ còn đường thẳng. | `e3/summary.csv`, `ablation.png`, `delta_from_p_no_far_pp.csv` |
| E4 | Tăng độ võng trên cùng tối đa 20 ảnh gần thẳng từ các video EVAL khác nhau. Chọn bằng tín hiệu vạch trên ảnh gốc và giữ cùng ảnh qua cả 11 mức. Điểm gãy quan sát là mức đầu tiên trong hai mức liên tiếp có Acc@5 dưới 75%. Đối chiếu với công thức và phép khớp lý tưởng dùng nhãn. | `e4/summary.csv`, `prediction_before_eval.json`, `breakpoint.json`, `curvature_sweep.png` |

## Kết quả của lượt chạy trên bộ 400 ảnh mỗi tập

Các số liệu dưới đây ghi lại lượt chạy ban đầu. Các tệp trong `result/` hiện chứa lượt chạy mới với 502 ảnh mỗi tập, gồm 110 ảnh cua rõ mỗi tập. [Kết quả lượt chạy mới](../result/README.md)

### E1. Chứng cứ thách thức trên ảnh thật

| Tầng EVAL | Ảnh | Video trong tầng | B0 Acc@5 | P Acc@5 |
|---|---:|---:|---:|---:|
| Gần thẳng | 269 | 157 | 57,57% | 73,55% |
| Cong nhẹ | 123 | 50 | 56,61% | 64,02% |
| Cua rõ | 8 | 6 | 64,20% | 66,19% |

Điểm B0 của ba tầng trên toàn EVAL không giảm đều theo độ cong. Với tám bộ ba ghép theo nhóm camera, ánh sáng và tín hiệu sơn, B0 đạt lần lượt 71,59%, 77,84% và 64,20%. Riêng ba ảnh lỗi tiêu biểu từ ba video, đầu mút của đường thẳng khớp trực tiếp lên nhãn vẫn lệch từ 8,46 đến 14,01 px. Phép khớp bậc hai trên cùng điểm nhãn đạt 100% Acc@5 ở cả ba ảnh. Các hình cũng cho thấy bước lấy ứng viên của B0 chọn nhầm biên ở một số đoạn. Bằng chứng trên ảnh thật ghi nhận cả sai số hình học lẫn lỗi tìm điểm vạch. [Bảng ảnh thật](../result/e1/summary.csv) · [Bảng ghép](../result/e1/matched_summary.csv) · [Ba ca lỗi](../result/e1/real_failure_examples.png)

Ở phép thử cặp trên chính 20 cảnh EVAL, thêm 16 px độ cong làm B0 giảm từ 92,95% xuống 57,95% và P giảm từ 94,43% xuống 78,98%. Phép biến dạng cũng dịch các chi tiết nền tại cùng hàng. Kết quả này cho thấy tác động của phép làm cong có kiểm soát trên những cảnh gốc có bằng chứng hai vạch đủ mạnh. [Ba cặp trước và sau biến dạng](../result/e1/controlled_failure_examples.png)

### E2. Khảo sát trên DEV

| Tham số | Giá trị thử | Quan sát |
|---|---|---|
| B0, thang đo ridge | 0,75 / 1 / 1,5 | Gần thẳng đạt 52,65% / 50,95% / 49,81%. Dải so độ sáng hẹp hơn nhắm đến vạch mảnh và giảm góp phiếu của một số vùng sáng rộng. |
| B0, ngưỡng Huber | 1,5 / 3 / 6 px | Gần thẳng đạt 52,46% / 50,95% / 48,48%. Ngưỡng nhỏ giảm trọng số sớm hơn cho điểm có phần dư lớn. |
| P, giới hạn cong mở rộng | 16 / 24 / 32 px | Cua rõ đạt 66,48% / 66,19% / 66,19%. Ba mức đều đạt 84,38% ở đối chứng DEV +16 px. Mức 16 được chọn theo quy tắc DEV. |
| P, trọng số ghép cặp | 0,12 / 0,24 / 0,36 | Cua rõ đạt 60,51% / 66,19% / 66,19%. Ràng buộc cặp thêm bằng chứng về vị trí và độ rộng của làn trên nhóm này. |
| P, tỷ trọng tâm vạch | 0 / 0,5 / 1 | Phép thử DEV +16 px đạt 82,39% / 84,38% / 84,38%. Tín hiệu tâm vạch bổ sung cho đáp ứng ridge. |
| P, trọng số hướng tiếp tuyến | 0 / 0,2 / 0,4 | Cua rõ đạt 68,47% / 66,19% / 66,19%. Ở đối chứng DEV +16 px, hai mức có dùng hướng đạt 84,38% so với 83,24% khi tắt. |
| P, ngưỡng lợi ích nối đầu xa | 0,1 / 0,2 / 0,4 | Ba giá trị cho cùng Acc@5 ở cua rõ và ở đối chứng +16 px. Các cấu hình P vẫn cần đủ bằng chứng để chấp nhận hiệu chỉnh. |

Các phép quét đổi từng tham số quanh cấu hình gốc. Chỉ giới hạn cong được chọn lại. Mỗi hàng hình dùng cùng một ảnh DEV ở cả ba giá trị. Các ảnh được chọn để minh họa độ nhạy và điểm theo tầng vẫn lấy từ đủ mẫu DEV tương ứng. [Ảnh đối chiếu tham số](../result/e2/parameter_images.png) · [Ảnh trung gian](../result/e2/pipeline_stages.png) · [Bảng đầy đủ](../result/e2/summary.csv)

### E3. Loại bỏ mô hình cong

Với cùng phép dò và ghép cặp, cùng tắt nối đầu xa, bỏ mô hình cong làm điểm cua rõ giảm từ **65,91% xuống 61,08%**, thấp hơn B0 64,20%. Ở cong nhẹ điểm giảm từ 63,91% xuống 63,36%. Ở gần thẳng điểm tăng từ 73,54% lên 76,07%. Tác dụng của phần khớp cong tập trung ở nhóm cua rõ, hiện có 8 ảnh từ 6 video. [Biểu đồ](../result/e3/ablation.png) · [Bảng điểm](../result/e3/summary.csv)

### E4. Điểm gãy

Trên 20 ảnh EVAL cùng nguồn qua mọi mức, B0 gãy tại **+8 px** và P gãy tại **+20 px**. Với giới hạn cong chung 16 px, công thức dự đoán sai số đầu mút vượt 5 px sau **+23,875 px**, khớp với mức quan sát **+24 px** của phép khớp lý tưởng trên nhãn. Cùng công thức dự đoán điểm gãy Acc@5 ở **+32 px** trên lưới kiểm tra. Phép khớp lý tưởng trên nhãn gãy tại +32 px. P chạy từ ảnh gãy sớm hơn 12 px. Kết quả phù hợp với ảnh E1, nơi sai lệch vị trí ứng viên xuất hiện trước khi giới hạn độ cong lý tưởng chi phối toàn bộ sai số. [Dự đoán ghi trước lượt EVAL](../result/e4/prediction_before_eval.json) · [Đồ thị điểm gãy](../result/e4/curvature_sweep.png)
