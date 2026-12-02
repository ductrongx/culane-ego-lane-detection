# Phương pháp P phát hiện hai biên làn xe trên đường cong

P tìm hai biên của làn xe đang chạy từ một ảnh camera trước. Đầu vào được chuẩn hóa về 640 × 360. Đầu ra là tọa độ ngang của biên trái và biên phải trên 22 hàng từ 215 đến 320, bước 5 px. Khi chạy E1–E4, ảnh và nhãn CULane cùng được ánh xạ từ dải 200–300 vào lưới này. Nhãn dùng để phân tầng và chấm điểm. [Nguồn dữ liệu và quy ước nhãn](culane_data.md) · [Baseline B0](lane_curvature_baselines.md)

B0 tìm điểm vạch trong cửa sổ ±13 px quanh đường dẫn thẳng. Ở đoạn cong, vạch có thể ra khỏi cửa sổ trước khi đến bước khớp. P đưa độ cong vào ngay bước tìm ứng viên, chấm hai biên như một cặp, rồi kiểm tra lại bằng tín hiệu tâm vạch, hướng tiếp tuyến và tín hiệu ở đầu xa. Aly [1] cung cấp tiền lệ về tìm rồi tinh chỉnh giả thuyết vạch. López và cộng sự [2] dùng độ mạnh và hướng của dải sáng khi khớp cặp biên. Kim [3] sinh nhiều giả thuyết biên và chấm mức phù hợp của các cặp. Trong P, nhóm kết hợp các ý tưởng này bằng lưới parabol xác định trong tọa độ ảnh và các phép kiểm tra bằng chứng theo từng dải hàng. [Aly](https://arxiv.org/abs/1411.7113) · [López và cộng sự](https://portalrecerca.uab.cat/en/publications/robust-lane-markings-detection-and-road-geometry-computation/) · [Kim](https://escholarship.org/content/qt50n0c8cg/qt50n0c8cg.pdf#page=7)

## 1. Tạo bản đồ tín hiệu vạch

P dùng chung với B0 bước làm mượt ảnh xám bằng Gaussian 3 × 3 và chọn vùng sơn trắng hoặc vàng trong HSV. Với mỗi pixel, đáp ứng *ridge* so độ sáng ở tâm với giá trị lớn hơn ở hai phía, tại bốn khoảng cách ngang 2, 4, 7 và 10 px. Lấy đáp ứng dương lớn nhất rồi làm mượt theo hàng. Bản đồ sơn bổ sung kiểm tra màu, độ sáng và độ tương phản so với nền đường. Trong lần tìm cặp mặc định, vùng xa cung cấp điểm chính, còn vùng gần cộng điểm khi ứng viên có tín hiệu ở ít nhất bốn hàng gần, gồm ít nhất hai trong bốn hàng đầu của vùng này.

**Nguồn và phần của nhóm.** López và cộng sự [2] dùng *ridge* để phát hiện dải sơn từ ảnh. Công thức so sáng theo hàng, bốn khoảng cách, ngưỡng HSV và điều kiện kiểm tra vùng gần là cách nhóm cụ thể hóa đặc trưng đó. [Mã tạo tín hiệu](../src/lane_curvature/features.py) · [Mã cộng điểm vùng gần](../src/lane_curvature/proposed.py#L140)

## 2. Sinh ứng viên cong và ghép cặp theo phối cảnh

Chuẩn hóa hàng theo `t = 2(y − 215)/105 − 1`. Trong bước tìm cặp, mỗi bên có dạng `xᵢ(t) = uᵢ + vᵢt + a(t² − 1)`. Hai biên có vị trí và độ dốc riêng, cùng hệ số cong biểu kiến `a`. Vì `t² − 1` bằng 0 tại hai đầu, có thể quét tọa độ hai đầu và độ cong riêng trên lưới bước 4 px. Khi lấy hiệu giữa hai biên, thành phần cong chung triệt tiêu và bề rộng thay đổi tuyến tính theo hàng. Đây là giả định của cặp khởi tạo trong ảnh phối cảnh. Ở đoạn nhập làn, tách làn hoặc hai biên uốn khác nhau, giả định này có thể yếu.

1. Với mỗi độ cong có dấu, chấm tín hiệu ảnh dọc theo từng giả thuyết. Lấy cực đại trong lân cận ngang ±2 px, chia cho 22 và chặn trong khoảng 0–1 trước khi lấy trung bình theo hàng. Cửa sổ nhỏ bù sai lệch do bước lưới và phép chặn hạn chế ảnh hưởng của một điểm quá sáng.
2. Giữ tối đa 24 ứng viên mỗi bên cho từng `a`, đồng thời loại các ứng viên có hai đầu quá gần nghiệm vừa chọn. So sánh các cặp có cùng `a`. Điểm tín hiệu của cặp bằng **65% trung bình hai biên + 35% điểm biên yếu hơn**.
3. Trừ phạt theo độ cong, độ rộng và tâm làn. Tham chiếu mặc định ở các hàng 215, 270 và 320 có bề rộng lần lượt **88, 188, 280 px** và tâm tại **326, 333, 340 px**. Khi có đủ bằng chứng cho góc nhìn hẹp, P suy ra tham chiếu độ rộng và tâm từ đường dẫn B0, rồi chấm lại ứng viên bằng tín hiệu của ảnh hiện tại. Phép kiểm tra độ rộng loại các cặp không hợp lệ.

**Nguồn và phần của nhóm.** Aly [1] tích lũy tín hiệu để tìm đường thẳng trong ảnh nhìn từ trên xuống rồi tinh chỉnh bằng RANSAC và spline Bézier. Kim [3] đánh giá nhiều giả thuyết biên và chọn cặp trong khung xác suất. López và cộng sự [2] khớp hai biên đồng thời để giữ hình học nhất quán. Trong P, nhóm quét parabol trực tiếp trên ảnh camera, ghép bằng hệ số cong chung và đặt các trọng số, độ rộng tham chiếu, điều kiện thích nghi theo góc nhìn. [Mã sinh và chấm giả thuyết](../src/lane_curvature/proposed.py#L111)

## 3. Tinh chỉnh vững và xác nhận cặp vạch

Quanh cặp vừa chọn, P tìm lại đỉnh tín hiệu trong ±5 px, ưu tiên điểm gần dự đoán. Khi đỉnh cao hơn hai điểm lân cận, nội suy parabol để ước lượng tọa độ dưới pixel. P dùng bình phương tối thiểu tái trọng số, với ngưỡng Huber **2,5 px**, để giảm ảnh hưởng của điểm lệch mạnh.

Trên các hàng có tín hiệu, P chiếu thành phần cong `t² − 1` ra khỏi không gian gồm vị trí và độ dốc `[1, t]` của từng biên. Nhờ đó, phần dịch ngang hoặc đổi độ dốc được giải thích bằng thành phần tuyến tính trước khi ước lượng phần cong chung. Mức cập nhật `a` được điều chuẩn về nghiệm từ lưới, giới hạn trong ±4 px và trong miền độ cong đang xét. Nếu thiếu hàng hỗ trợ hoặc nghiệm vượt biên ảnh hay vi phạm độ rộng tối thiểu, P giữ cặp từ lưới.

P còn chấm lại cặp trên ba vùng **xa, giữa, gần**. Một nhánh thử độ cong với mức phạt thấp hơn và kiểm tra sự hỗ trợ theo vùng. Sau đó, với cấu hình benchmark, P so cặp tìm được với một cặp tham chiếu bảo thủ. Chỉ nhận cặp mới khi điểm tổng hợp và tín hiệu gần đạt ngưỡng, không giảm quá mức ở biên yếu, và độ dịch ngang trung vị ở vùng giữa không quá 12 px trên mỗi biên.

**Nguồn và phần của nhóm.** Hàm mất mát Huber [4] là cơ sở cho bước khớp vững. Aly [1] cung cấp tiền lệ dùng nghiệm ban đầu rồi tinh chỉnh bằng ảnh. Phép chiếu có trọng số, điều chuẩn về cặp từ lưới và quy tắc kiểm tra theo dải hàng là thiết kế của nhóm. [Mã tinh chỉnh và chấm cặp](../src/lane_curvature/proposed.py#L200) · [Mã kiểm tra bằng chứng](../src/lane_curvature/proposed.py#L360) · [Mã tái trọng số](../src/lane_curvature/baselines.py#L12)

## 4. Bổ sung tín hiệu tâm vạch bằng top-hat

Đáp ứng *ridge* có thể rộng hoặc có nhiều đỉnh trên cùng một vạch. P tạo bản đồ thứ hai bằng **top-hat trắng** với phần tử cấu trúc ngang 1 × 21. Top-hat lấy ảnh xám trừ ảnh sau phép mở để làm rõ dải sáng hẹp. Trên từng hàng, P giữ đoạn có màu sơn phù hợp, tương phản từ 8 trở lên và dài 2–20 px. Tâm mỗi đoạn là trung bình tọa độ có trọng số tương phản. Sau đó làm mượt đáp ứng quanh tâm và dùng lại bộ tìm cặp.

Để chọn giữa kết quả từ tâm vạch và cặp hiện tại, P kết hợp mức tăng điểm trên bản đồ tâm vạch **65%** với bản đồ *ridge* gốc **35%**. Ba dải xa, giữa, gần có trọng số **0,18 / 0,35 / 0,47**. P kiểm tra cả biên yếu. Khi độ dịch trung vị ở giữa ảnh từ 22 px trở lên, cả hai bên phải tăng điểm đủ mạnh để được chấp nhận.

**Nguồn và phần của nhóm.** Định nghĩa top-hat theo tài liệu OpenCV [5]. Ý tưởng dùng top-hat ngang và tâm đoạn sơn được kế thừa từ phần cài đặt của Hà trong repo, truy lại bằng `git show b75ca6ea:src/ha/common.py`. P thêm việc biểu diễn tâm vạch thành bản đồ điểm, dùng lại lưới cặp biên và kiểm tra cặp mới trên cả hai bản đồ. [Mã tìm tâm vạch](../src/lane_curvature/stripe_evidence.py) · [Mã kiểm tra hai bản đồ](../src/lane_curvature/proposed.py#L468)

## 5. Dùng hướng tiếp tuyến để lọc ứng viên

P tính gradient Sobel `Gx, Gy`, rồi làm trơn các tích `Gx², Gy², Gx·Gy` để lấy tensor cấu trúc cục bộ. Từ tensor, P đo độ phù hợp giữa hướng vạch và tiếp tuyến dự đoán của ứng viên ở từng hàng. Biểu diễn góc kép giúp hai mép có gradient ngược dấu của cùng một vạch cho cùng trục hướng. Trong vùng ít tương phản hoặc có nhiều hướng trộn lẫn, tín hiệu định hướng yếu đi.

P chạy lại lưới ứng viên với điểm ảnh nhân hệ số theo độ khớp hướng. Sau khi khớp, từng biên có thể được thay nếu điểm cải thiện vượt ngưỡng. Khi đánh giá bước thay biên, các hàng ở hai đầu được nhân trọng số **1,4**. Cặp kết quả phải thỏa kiểm tra bề rộng và vị trí tương đối của hai biên.

**Nguồn và phần của nhóm.** López và cộng sự [2] dùng độ mạnh và hướng *ridge* khi chấm phép khớp cặp vạch. Bigün và Granlund [6] cung cấp nền tảng về ước lượng hướng cục bộ và độ tin cậy của hướng. P dùng tensor từ gradient Sobel để chấm đạo hàm của parabol trên lưới, sau đó quyết định thay từng biên bằng mức cải thiện đo được. [Mã tính hướng và điểm tiếp tuyến](../src/lane_curvature/directional_evidence.py) · [Mã chọn từng biên](../src/lane_curvature/curve_path.py#L74)

## 6. Hiệu chỉnh riêng từng biên ở đầu xa

Sau khi chọn cặp, P có thể giảm sai lệch ở phần vạch xa bằng hiệu chỉnh riêng từng biên. Trong cấu hình EVAL, hàng nối là **240**. Với `u = max(0, (hàng_nối − y)/(hàng_nối − 215))`, nhóm thử `Δx = A·u²` và `Δx = A·u³`, quét biên độ `A` từ −24 đến +24 px, bước 2 px. Tại hàng nối, cả hiệu chỉnh và đạo hàm của hiệu chỉnh bằng 0. Tọa độ phía dưới hàng nối được giữ, còn đầu xa có thể uốn riêng.

Ứng viên được chấm bằng tâm vạch, độ mạnh *ridge* và hướng tiếp tuyến trên lưới hàng dày hơn. Cặp gốc cần tín hiệu trên cả hai biên ở ít nhất sáu hàng thăm dò trong đoạn 231–255. Đoạn xa cần đủ hàng có tín hiệu, và phần giữa cần giữ chất lượng trong giới hạn. Hiệu chỉnh chỉ được áp dụng khi vượt ngưỡng cải thiện và kết quả vẫn ở trong ảnh, thỏa kiểm tra khoảng cách giữa hai biên.

**Nguồn và phần của nhóm.** Tinh chỉnh hình dạng sau khi đã có giả thuyết vạch có tiền lệ trong Aly [1]. Chấm bằng độ mạnh và hướng dải sáng có tiền lệ trong López và cộng sự [2]. Hiệu chỉnh bậc hai hoặc bậc ba có giá trị và độ dốc bằng 0 ở hàng nối, cùng quy tắc kiểm tra từng biên, do nhóm thiết kế. [Mã hiệu chỉnh đầu xa](../src/lane_curvature/far_curve.py)

## 7. Kiểm chứng trên CULane

E2 chọn `curve_limit = 16 px` trên DEV. Giới hạn `bend_limit` của nhánh bảo thủ cũng là 16 px trong cấu hình này. Trên **502 ảnh EVAL**, Acc@5 toàn tập tăng từ **52,47% của B0 lên 65,13% của P**. E3 tắt hiệu chỉnh đầu xa ở cả hai nhánh. Trên 110 ảnh cua rõ, khi bỏ mô hình cong, Acc@5 giảm **45,29% → 44,34%**. Mức giảm **0,95 điểm phần trăm** cho thấy phần cong có đóng góp nhỏ trong phép đối chứng này. Các kết quả hiện có chưa xác định mức đóng góp riêng của từng nhánh tín hiệu vào phần cải thiện còn lại. [Cấu hình E2](../result/e2/selected_params.json) · [Kết quả E1–E4](lane_curvature_assignment.md) · [Bảng E3](../result/e3/summary.csv)

**Dự đoán điểm gãy.** Khi tăng độ võng thêm `d` trên ảnh gần thẳng, mô hình khớp lý tưởng có giới hạn cong chung `A = 16 px`. Khi `d > A`, phần dư lý tưởng xấp xỉ `(d−A)·(t²−mean(t²))`. Công thức dự đoán sai số đầu mút vượt 5 px sau **+23,875 px** và điểm gãy Acc@5 ở **+32 px** trên lưới E4. Đối chứng khớp trực tiếp trên nhãn quan sát được hai mốc **+24 px** và **+32 px**. P từ ảnh gãy tại **+20 px** và B0 gãy tại **+8 px** theo tiêu chí dưới 75% Acc@5 ở hai mức liên tiếp. Khoảng cách giữa P và phép khớp trên nhãn phù hợp với việc P phải tìm đúng điểm và chọn đúng cặp từ ảnh. [Dự đoán lưu trước lượt EVAL](../result/e4/prediction_before_eval.json) · [Điểm gãy đã đo](../result/e4/breakpoint.json)

## P video · Bám vạch theo chuyển động

Chế độ video dùng P ảnh đơn để khởi tạo rồi theo dõi hai biên qua các khung. Các lượt E1–E4 đánh giá P ảnh đơn. [Mã kết nối chế độ demo](../src/lane_curvature/demo_plugin.py) · [Hướng dẫn demo](lane_demo.md)

1. **Lan truyền theo chuyển động.** Lucas–Kanade kim tự tháp đưa điểm có tín hiệu từ khung trước sang khung hiện tại, rồi chạy ngược để kiểm tra. Chỉ giữ điểm có sai số đi–về dưới 1,5 px và có tín hiệu vạch ở khung trước. Bộ theo dõi ước lượng dịch ngang bằng trung vị hoặc khớp tuyến tính theo hàng khi có đủ điểm trải rộng, rồi giới hạn dịch ở ±9 px. Bouguet [7] mô tả Lucas–Kanade kim tự tháp. Kalal và cộng sự [8] cung cấp cơ sở cho kiểm tra đi–về. Các điều kiện chọn điểm và cách cập nhật biên là phần của nhóm.
2. **Tìm đường qua các hàng.** Dùng quy hoạch động để chọn dãy tọa độ quanh vị trí đã lan truyền. Mỗi trạng thái là một độ lệch ngang, với điểm từ tín hiệu sơn và chi phí khi đổi độ lệch quá mạnh giữa hai hàng. Sau đó khớp mượt bằng phạt sai phân bậc hai. Ở đầu xa, phạt giảm khi ba hàng liền nhau có tín hiệu đủ mạnh. Jiao và cộng sự [9] dùng quy hoạch động trên đồ thị có hướng để phát hiện làn. Nhóm thiết kế dải tìm quanh dự đoán chuyển động và quy tắc làm mượt theo mức hỗ trợ của vạch.
3. **Giữ đúng cặp và tìm lại vạch.** Biên phải được chấm theo khoảng cách đến bề rộng làn dự kiến. Bề rộng tham chiếu thay đổi chậm khi cả hai bên đủ tin cậy. Nhánh tìm lại vạch vàng yêu cầu có lịch sử tín hiệu vàng trên biên đang theo dõi và hai khung liên tiếp xác nhận ứng viên mới gần nhau. Kim [3] cung cấp tiền lệ duy trì và đánh giá giả thuyết qua thời gian. Điều kiện màu vàng, kiểm tra hai khung, quy tắc bề rộng và cách cắt hiển thị khi hai biên chạm nhau do nhóm xây dựng.

[Mã bộ theo dõi video](../src/lane_curvature/video_follow.py) · [Nhãn kiểm tra clip khó](../experiments/lane_curvature/difficult_video_visible_points.csv) · [Nhãn kiểm tra cua tay áo](../experiments/lane_curvature/hairpin_video_visible_points.csv)

### Kết quả kiểm tra video trong quá trình phát triển

| Clip | Điểm sơn nhìn thấy | MAE B0 | MAE P từng khung | MAE P video | Cặp khung P video dịch trên 15 px ở vùng y ≥ 230 |
|---|---:|---:|---:|---:|---:|
| Qua bóng cầu | 19 | 14,00 px | 17,21 px | 3,81 px | 4 / 299 |
| Cua gắt liên tiếp | 30 | 24,58 px | 13,26 px | 4,25 px | 18 / 249 |
| Cua tay áo, ngược sáng | 16 | 107,37 px | 76,48 px | 9,68 px | 36 / 249 |

MAE tính sai số ngang trên điểm có dự đoán. Ở clip cua tay áo, B0 dự đoán được 13 trong 16 điểm. Số lần dịch ngang giữa khung bao gồm cả chuyển động thật của vạch. Các số liệu đến từ những lượt kiểm tra demo đã lưu cục bộ trong `experiments/outputs/lane_demo/`. [Script đo trên video và nhãn điểm sơn](../experiments/lane_curvature/video_diagnostic.py)

Trong hai clip phát triển có ánh sáng đều, MAE trên điểm sơn nhìn thấy của P video giảm từ **1,96 xuống 0,63 px** trên clip cao tốc (41 điểm) và từ **1,20 xuống 1,03 px** trên clip cua phải (78 điểm). Các clip này đã được dùng để tìm lỗi và kiểm tra bản sửa. Có thể tái tạo phép kiểm tra bằng `experiments/lane_curvature/video_suite.py`. [Script kiểm tra video](../experiments/lane_curvature/video_suite.py)

## Tài liệu tham khảo

[1] M. Aly, “Real time detection of lane markers in urban streets,” in *Proc. IEEE Intell. Veh. Symp.*, 2008, pp. 7–12, doi: 10.1109/IVS.2008.4621152. [Bản tác giả, mục III-C và III-D](https://arxiv.org/pdf/1411.7113)

[2] A. López, J. Serrat, C. Cañero, F. Lumbreras, and T. Graf, “Robust lane markings detection and road geometry computation,” *Int. J. Automot. Technol.*, vol. 11, pp. 395–407, 2010, doi: 10.1007/s12239-010-0049-6. [Hồ sơ công bố của trường tác giả](https://portalrecerca.uab.cat/en/publications/robust-lane-markings-detection-and-road-geometry-computation/)

[3] Z. Kim, “Robust lane detection and tracking in challenging scenarios,” *IEEE Trans. Intell. Transp. Syst.*, vol. 9, no. 1, pp. 16–26, 2008, doi: 10.1109/TITS.2007.908582. [Bản tác giả](https://escholarship.org/content/qt50n0c8cg/qt50n0c8cg.pdf#page=2)

[4] P. J. Huber, “Robust estimation of a location parameter,” *Ann. Math. Statist.*, vol. 35, no. 1, pp. 73–101, 1964, doi: [10.1214/aoms/1177703732](https://doi.org/10.1214/aoms/1177703732).

[5] OpenCV, “Morphological transformations,” *OpenCV Documentation*. [Định nghĩa phép top-hat](https://docs.opencv.org/4.x/d9/d61/tutorial_py_morphological_ops.html)

[6] J. Bigün and G. H. Granlund, “Optimal orientation detection of linear symmetry,” in *Proc. IEEE Int. Conf. Comput. Vis.*, 1987, pp. 433–438. [Bản tác giả](https://www2.hh.se/staff/josef/publ/publications/bigun87london.pdf)

[7] J.-Y. Bouguet, “Pyramidal implementation of the Lucas Kanade feature tracker: Description of the algorithm,” Intel Corp., Tech. Rep. [Báo cáo kỹ thuật](https://web.stanford.edu/class/cs231m/references/pyr-lucas-kanade-feature-tracker-bouget.pdf)

[8] Z. Kalal, K. Mikolajczyk, and J. Matas, “Forward-backward error: Automatic detection of tracking failures,” in *Proc. Int. Conf. Pattern Recognit.*, 2010, pp. 2756–2760, doi: 10.1109/ICPR.2010.675. [Bản công bố](https://dspace.cvut.cz/entities/publication/4f34fd8a-dffe-4857-96c2-42ed3d5a8449)

[9] J. Jiao, R. Fan, H. Ma, and M. Liu, “Using DP towards a shortest path problem-related application,” *arXiv:1903.02765*, 2019. [Bản tác giả](https://arxiv.org/abs/1903.02765)
