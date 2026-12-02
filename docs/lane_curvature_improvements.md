# Phương pháp P kế thừa gì và cải tiến ở đâu?

Tài liệu này đối chiếu **P ảnh đơn** dùng trong E1–E4 với các công bố liên quan. Phần đóng góp của nhóm nằm ở cách kết hợp **quét cặp vạch cong trong ảnh camera**, **kiểm tra ứng viên bằng nhiều tín hiệu ảnh** và **hiệu chỉnh riêng đầu xa của từng biên**. [Mô tả đầy đủ phương pháp P](lane_curvature_proposed.md)

## Đối chiếu từng bước với tài liệu tham khảo

| Bước của P | Ý tưởng tham khảo và cách nguồn thực hiện | Cách nhóm triển khai trong P và mục đích |
|---|---|---|
| **1. Tạo tín hiệu vạch** | López và cộng sự [1] dùng độ mạnh và hướng của dải sáng (*ridge*) để khớp đồng thời hai biên bằng RANSAC. | P dùng lại bản đồ *ridge* của B0. Nhóm tính độ sáng ở tâm so với hai phía tại bốn khoảng cách ngang, kết hợp lọc trắng/vàng trong HSV. Tín hiệu này được tích lũy dọc đường ứng viên và được kiểm tra thêm ở vùng gần. [Mã tạo tín hiệu](../src/lane_curvature/features.py#L46) |
| **2. Sinh và chọn cặp ứng viên** | Aly [2] tìm đường thẳng trên ảnh nhìn từ trên xuống rồi dùng RANSAC để tinh chỉnh bằng spline Bézier. Kim [3] sinh nhiều giả thuyết biên và đánh giá cặp trong khung xác suất. | P quét vị trí hai đầu và độ uốn theo lưới 4 px trực tiếp trong ảnh camera, giữ nhiều ứng viên mỗi bên rồi chấm cặp theo tín hiệu, bề rộng và tâm làn. Điểm tín hiệu kết hợp trung bình hai bên với điểm biên yếu hơn. Nhờ vậy, một biên rất sáng khó lấn át biên còn lại. [Mã quét và chấm cặp](../src/lane_curvature/proposed.py#L140) |
| **3. Dùng hệ số cong chung** | Lakshmanan và Kluge [4] dùng tham số cong chung trong mô hình mặt đường và phép chiếu phối cảnh. Bằng sáng chế KR101910256B1 [5] mô tả hai phương trình bậc hai có chung hệ số của số hạng bình phương, khớp trên ảnh nhìn từ trên xuống từ các điểm lấy ngẫu nhiên. | P dùng dạng đại số này để khởi tạo cặp biên trực tiếp trong tọa độ ảnh. Hai biên có vị trí và độ dốc riêng, cùng hệ số cong ở bước tìm cặp. Khi lấy hiệu hai biên, số hạng cong triệt tiêu và bề rộng thay đổi tuyến tính theo hàng. [Mã lưới và mô hình cặp](../src/lane_curvature/proposed.py#L111) |
| **4. Tinh chỉnh và xác nhận cặp** | Aly [2] cung cấp tiền lệ tinh chỉnh hình dạng từ một nghiệm ban đầu. Huber [6] cung cấp hàm mất mát làm giảm ảnh hưởng của các điểm có sai số lớn. | P lấy lại điểm trong ±5 px quanh cặp đã chọn và khớp Huber. Nhóm chiếu bỏ thành phần vị trí và độ dốc trước khi cập nhật phần cong, giới hạn bước cập nhật ở ±4 px và kiểm tra điểm của cặp theo các vùng xa, giữa, gần. Các điều kiện này giúp giảm ảnh hưởng của ứng viên lệch và giữ cặp khi bằng chứng mới còn yếu. [Mã tinh chỉnh](../src/lane_curvature/proposed.py#L200) · [Mã xác nhận cặp](../src/lane_curvature/proposed.py#L424) |
| **5. Kiểm tra bằng tâm dải sơn** | Phép top-hat trắng dựa trên hình thái học ảnh [7]. Cách dùng top-hat ngang rồi tìm tâm đoạn sơn được kế thừa từ phần cài đặt của Hà trong repo, có thể xem bằng `git show b75ca6ea:src/ha/common.py`. | P chuyển tâm dải thành một bản đồ điểm để sinh thêm cặp ứng viên. Cặp mới được chấm lại bằng **65% tín hiệu tâm vạch và 35% tín hiệu ridge gốc**, có kiểm tra mức tăng của biên yếu. Mục đích là hạn chế bám lệch sang mép của cùng một vạch hoặc đổi sang vạch bên cạnh. [Mã tìm tâm vạch](../src/lane_curvature/stripe_evidence.py) · [Mã kiểm tra hai bản đồ](../src/lane_curvature/proposed.py#L479) |
| **6. Kiểm tra hướng tiếp tuyến** | López và cộng sự [1] dùng hướng *ridge* khi chấm cặp vạch. Bigün và Granlund [8] cung cấp cơ sở cho ước lượng hướng cục bộ từ ảnh. | P so hướng cục bộ từ tensor cấu trúc với tiếp tuyến của từng parabol. Sau khi sinh ứng viên có xét hướng, P quyết định thay **từng biên** theo mức tăng điểm và kiểm tra lại hình học cặp. Bước này giúp phân biệt hai ứng viên cùng đi qua một vùng sáng nhưng theo các hướng khác nhau. [Mã tính điểm theo hướng](../src/lane_curvature/directional_evidence.py) · [Mã chọn từng biên](../src/lane_curvature/curve_path.py#L74) |
| **7. Sửa riêng đầu xa** | Aly [2] tinh chỉnh hình dạng vạch sau khi khởi tạo, còn López và cộng sự [1] dùng độ mạnh và hướng của dải sáng để đánh giá phép khớp. | P thử hiệu chỉnh bậc hai hoặc bậc ba **riêng cho mỗi biên** ở đầu xa. Tại hàng nối 240 trong EVAL, lượng hiệu chỉnh và đạo hàm của nó đều bằng 0, nên phần gần giữ nguyên và hai đoạn nối mượt. P chỉ nhận hiệu chỉnh khi có đủ tín hiệu sơn ở đoạn nối và đoạn xa, đồng thời cặp sau sửa vẫn hợp lệ. [Mã sửa đầu xa](../src/lane_curvature/far_curve.py) |

Mô hình khởi tạo của P có dạng `xᵢ(t) = uᵢ + vᵢt + a(t² − 1)`, tương đương `xᵢ(t) = at² + vᵢt + (uᵢ − a)`. Công bố [5] đã có dạng hai đa thức bậc hai chung hệ số `a`. Điểm khác của P ở bước này là **quét lưới trong ảnh camera và chấm ứng viên theo tín hiệu vạch của cả cặp**. Sau bước khởi tạo, tín hiệu tâm sơn có thể thay cả cặp, còn kiểm tra hướng và hiệu chỉnh đầu xa có thể thay đổi từng biên riêng. [Phương trình 1–2 trong công bố KR101910256B1](https://patents.google.com/patent/KR101910256B1/en) · [Mã P ảnh đơn](../src/lane_curvature/proposed.py#L495)

## Số liệu hiện có kiểm chứng đến đâu?

- **Cả quy trình P so với B0.** Trên 502 ảnh EVAL, Acc@5 tăng từ **52,47% lên 65,13%**, chênh **12,66 điểm phần trăm**. Trong E4, trên cùng 20 cảnh tăng độ cong, điểm gãy dịch từ **+8 px lên +20 px**. Các số này đo P đầy đủ so với B0 của nhóm. [Kết quả E1–E4](lane_curvature_assignment.md)
- **Ảnh hưởng của mô hình cong.** Trên 110 ảnh cua rõ, E3 tắt hiệu chỉnh đầu xa ở cả hai nhánh. Bỏ mô hình cong làm điểm giảm từ **45,29% xuống 44,34%**, tức **0,95 điểm phần trăm**. [Bảng E3](../result/e3/summary.csv)
- **Ảnh hưởng của hiệu chỉnh đầu xa.** Cũng trên 110 ảnh cua rõ, P đầy đủ đạt **45,81%** và P tắt đầu xa đạt **45,29%**, chênh khoảng **0,52 điểm phần trăm**. E2 có khảo sát tham số tâm vạch và hướng tiếp tuyến trên DEV. Mức đóng góp riêng của hai nhánh đó trên EVAL vẫn chưa được đo trong E3. [Bảng E3](../result/e3/summary.csv) · [Bảng E2](../result/e2/summary.csv)

## Đoạn mô tả đóng góp dùng trong báo cáo

> Nhóm tham khảo cách dùng độ mạnh và hướng của dải sáng để khớp cặp biên [1], cách sinh và tinh chỉnh giả thuyết vạch [2], [3], cùng mô hình hai biên chung tham số cong [4], [5]. Phần triển khai của nhóm quét cặp parabol trong tọa độ ảnh camera, tinh chỉnh bằng Huber [6] và xác nhận lại cặp bằng tín hiệu tâm dải sơn và hướng tiếp tuyến. Khi tín hiệu ở đầu xa đủ mạnh, nhóm thử hiệu chỉnh riêng từng biên với điều kiện nối trơn. Nhóm đánh giá hiệu quả của quy trình trên CULane qua E1–E4.

## Tài liệu tham khảo

[1] A. López, J. Serrat, C. Cañero, F. Lumbreras, and T. Graf, “Robust lane markings detection and road geometry computation,” *Int. J. Automot. Technol.*, vol. 11, pp. 395–407, 2010, doi: 10.1007/s12239-010-0049-6. [Hồ sơ công bố](https://portalrecerca.uab.cat/en/publications/robust-lane-markings-detection-and-road-geometry-computation/)

[2] M. Aly, “Real time detection of lane markers in urban streets,” in *Proc. IEEE Intell. Veh. Symp.*, 2008, pp. 7–12, doi: 10.1109/IVS.2008.4621152. [Bản tác giả, mục III-C và III-D](https://arxiv.org/pdf/1411.7113)

[3] Z. Kim, “Robust lane detection and tracking in challenging scenarios,” *IEEE Trans. Intell. Transp. Syst.*, vol. 9, no. 1, pp. 16–26, 2008, doi: 10.1109/TITS.2007.908582. [Bản tác giả](https://escholarship.org/content/qt50n0c8cg/qt50n0c8cg.pdf)

[4] S. Lakshmanan and K. C. Kluge, “Lane detection for automotive sensors,” in *Proc. IEEE Int. Conf. Acoust. Speech Signal Process.*, vol. 5, 1995, pp. 2955–2958, doi: 10.1109/ICASSP.1995.479465. [Toàn văn, mục 2–4](https://www.researchgate.net/publication/3618914_Lane_detection_for_automotive_sensors)

[5] “Lane detection method and system for camera-based road curvature estimation,” Korean Patent KR101910256B1, Oct. 22, 2018. [Công bố và phương trình 1–2](https://patents.google.com/patent/KR101910256B1/en)

[6] P. J. Huber, “Robust estimation of a location parameter,” *Ann. Math. Statist.*, vol. 35, no. 1, pp. 73–101, 1964. [DOI 10.1214/aoms/1177703732](https://doi.org/10.1214/aoms/1177703732)

[7] OpenCV, “Morphological transformations,” *OpenCV Documentation*. [Định nghĩa top-hat](https://docs.opencv.org/4.x/d9/d61/tutorial_py_morphological_ops.html)

[8] J. Bigün and G. H. Granlund, “Optimal orientation detection of linear symmetry,” in *Proc. IEEE Int. Conf. Comput. Vis.*, 1987, pp. 433–438. [Bản tác giả](https://www2.hh.se/staff/josef/publ/publications/bigun87london.pdf)
