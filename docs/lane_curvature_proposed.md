# P cho bài toán hai biên làn xe trên đường cong

[Benchmark CULane](lane_curvature_assignment.md) · [Cách tái lập](../LANE_PROJECT.md#tái-lập-e1e4)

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

1. **Tích lũy đáp ứng ảnh.** Dùng cùng phép lọc dải sáng trắng/vàng như B0/B1. Trong benchmark, đường dẫn lấy ứng viên trên toàn bộ 22 hàng sau ánh xạ dải Comma2k19-LD. Với phép tìm cặp của P, bằng chứng dải sáng vùng xa và tín hiệu vạch vùng gần được tính riêng. Điểm một giả thuyết là trung bình có trọng số của đáp ứng trong cửa sổ ±2 px, chuẩn hóa và chặn ở 1. Điều này giảm ảnh hưởng của một điểm quá sáng và dung sai cho lưới.
2. **Tìm cặp vạch.** Quét các giá trị $a$ theo bước 4 px và tọa độ hai đầu theo bước 4 px. Với mỗi $a$, giữ tối đa 24 ứng viên khác nhau trên mỗi phía. Điểm cặp kết hợp trung bình tín hiệu (65%) với tín hiệu biên yếu hơn (35%), trừ chi phí độ rộng/tâm làn và chi phí độ cong. Prior dùng bề rộng tham chiếu `[88,188,280]` px và tâm `[326,333,340]` px ở các hàng 215, 270, 320, là các tham số hình học mềm của cách triển khai. Độ lệch chuẩn hóa giảm dần điểm khi ứng viên xa các giá trị tham chiếu. Ứng viên giao nhau hoặc có độ rộng ngoài miền hình học bị loại.
3. **Tinh chỉnh vững.** Tìm đỉnh dải sáng trong ±5 px quanh cặp thắng rồi khớp Huber. Trước khi cập nhật độ cong, chiếu véc-tơ $t^2-1$ khỏi không gian hai cột $[1,t]$ trên các hàng có tín hiệu. Nhờ đó phần tuyến tính không tự tạo bằng chứng cho độ cong. Hai biên cùng đóng góp vào một lượng hiệu chỉnh $a$, có điều chuẩn quanh phiếu thô, chặn ở một bước lưới và giới hạn độ cong đã khóa.

Liên hệ môn học gồm lọc Gaussian và phép cực đại lân cận ở bước tạo bằng chứng, tích lũy phiếu trong không gian tham số theo tinh thần Hough ở bước tìm giả thuyết, và bình phương tối thiểu có trọng số ở bước khớp. Thành phần xử lý chính cho C là mở trục độ cong trong không gian tích lũy. E3 kiểm tra trực tiếp bằng cách thu trục đó về một giá trị $a=0$.

## Dự đoán định lượng trước EVAL

Gọi $A$ là giới hạn $|a|$ do E2 khóa. Xét hai biên gần thẳng được dịch ngang cùng lượng $d(t^2-1)$. Bề rộng không đổi và độ cong tăng thêm $d$. Sau khi vượt $A$, ngay cả khi có toàn bộ điểm nhãn, tối ưu bình phương tối thiểu chỉ hấp thụ được độ cong tối đa $A$. Khi sai khác độ cong ban đầu giữa hai biên không đáng kể, phần dư ở hàng $t$ xấp xỉ $(d-A)(t^2-\operatorname{mean}(t^2))$. Ở đầu mút, hệ số bằng khoảng 0,635 với 22 hàng, nên sai số đầu mút lý tưởng vượt 5 px ở **$d\gtrsim A+7{,}87$ px**. Mốc này dự đoán lỗi đầu mút của mô hình lý tưởng. Ngưỡng Acc@5 từ ảnh còn phụ thuộc vào tìm vạch, cạnh nhiễu và lượng tín hiệu quan sát được, nên có thể bị vượt sớm hơn.

Dự đoán thứ hai là P đầy đủ giữ điểm tốt hơn biến thể `P_no_curves` trên tầng cong rõ. Nếu E3 không quan sát được hiệu ứng này, điểm tăng của P cần được quy về các thay đổi khác hoặc ghi là chưa xác định.

## Thiết kế đánh giá

E1 đo độ bám biên theo ba tầng trên 400 ảnh EVAL CULane. E2 khảo sát tham số trên DEV và khóa giới hạn cong. E3 đo tác dụng của mô hình cong với cùng quy trình lấy bằng chứng. E4 biến dạng có kiểm soát các ảnh gần thẳng có tối thiểu 9 điểm ứng viên đúng mỗi biên trên ảnh gốc. Điểm gãy là mức đầu tiên trong hai mức liên tiếp dưới 75% Acc@5. [Thiết lập và kết quả](lane_curvature_assignment.md)

## P video · Bám vạch theo chuyển động

Một bộ lọc trung bình có thể làm đường vẽ ít giật dù nó đang bám nhầm mép. Trên clip cua gắt, P từng khung có 168 lần dịch trên 15 px và bản theo dõi trước giảm xuống 30. Tuy vậy, sai số trung bình của bản theo dõi trước ở 30 điểm sơn kiểm tra là 22,25 px. Vì vậy lượt này đo đồng thời thay đổi giữa khung và sai số so với các điểm sơn.

P video mới giữ hai đường cong riêng. Nó chiếu các điểm có tín hiệu ở khung trước sang khung hiện tại bằng Lucas–Kanade kim tự tháp, rồi chỉ dùng các điểm qua được kiểm tra đi–về. Sau đó, quy hoạch động nối các ứng viên vạch trên từng hàng trong vùng lân cận dự đoán. Khớp có điều chuẩn sai phân bậc hai tạo đường liên tục và dùng tín hiệu ảnh để sửa vị trí từng đầu. Hình học cặp làn hạn chế việc chọn lan can hoặc vạch ở làn bên cạnh. Khi vạch bên phải có đủ tín hiệu, bề rộng tham chiếu thay đổi dần theo ảnh. Phần hiển thị kết thúc ở vùng gần chân trời nếu hai biên dự đoán chạm nhau. P video vẫn có thể lệch khi đi vào một đoạn tối dài, bị che khuất hoặc khởi tạo nhầm.

Lucas–Kanade kim tự tháp theo Bouguet, và tìm đường liên tục bằng quy hoạch động có tiền lệ trong phát hiện làn của Jiao và cộng sự. Phần triển khai của nhóm kết hợp các điểm đã kiểm tra đi–về với dải tìm kiếm bám theo hai biên độc lập, ưu tiên độ rộng thay đổi chậm và khớp sai phân bậc hai trong tọa độ ảnh. Cách này sử dụng cùng ý tưởng theo dõi nhiều bằng chứng qua thời gian như Kim, với một mô hình chuyển động và cách chấm ứng viên khác. [Bouguet](https://web.stanford.edu/class/cs231m/references/pyr-lucas-kanade-feature-tracker-bouget.pdf) · [Jiao và cộng sự](https://arxiv.org/abs/1903.02765) · [Kim](https://escholarship.org/content/qt50n0c8cg/qt50n0c8cg.pdf) · [Mã bộ theo dõi](../src/lane_curvature/video_follow.py)

| Clip | Điểm sơn đo tay | MAE P từng khung | MAE P video trước | MAE P video mới | Lần dịch >15 px ở vùng y≥230, theo cùng thứ tự |
| --- | ---: | ---: | ---: | ---: | ---: |
| Qua bóng cầu | 19 | 17,21 px | 11,63 px | 3,81 px | 123 → 20 → 4 / 299 |
| Cua gắt liên tiếp | 30 | 13,26 px | 22,25 px | 4,25 px | 156 → 28 → 18 / 249 |
| Clip mẫu đầu | 41 | 1,95 px | 1,47 px | 2,07 px | 8 → 0 → 0 / 249 |

MAE là trung bình sai số ngang trên những điểm sơn nhìn thấy. Hai clip khó dùng sáu khung mỗi clip ở tọa độ ảnh 640×360. Trên vạch vàng đôi, điểm bên trái nằm ở dải sơn sát làn xe. Số lần dịch bao gồm cả chuyển động thật và được tính ở cùng miền hàng từ 230 đến 320 cho mọi phương pháp. Các clip là dữ liệu kiểm tra demo đã dùng trong quá trình phát triển bộ theo dõi. E1–E4 chấm P từng ảnh. Các clip này dùng để kiểm tra chế độ video. [Nhãn hai clip khó](../experiments/lane_curvature/difficult_video_visible_points.csv) · [Video bóng cầu](../experiments/outputs/lane_demo/video_tracking_bong_cau/so_sanh_theo_doi_video.mp4) · [Video cua gắt](../experiments/outputs/lane_demo/video_tracking_cua_lien_tiep/so_sanh_theo_doi_video.mp4)

```powershell
.\.venv\Scripts\python.exe experiments\lane_curvature\video_diagnostic.py experiments/outputs/lane_demo/duong_cong_kho_cua_lien_tiep_10s.mp4 --tracking --visible-points experiments/lane_curvature/difficult_video_visible_points.csv --output-dir experiments/outputs/lane_demo/video_tracking_cua_lien_tiep
```

## P với hai nguồn bằng chứng dải sơn

Bước xếp hạng của P cũ lấy cực đại đáp ứng ridge trong một lân cận ngang quanh ứng viên. Một dải sáng hẹp có thể tạo nhiều đỉnh, và hai ứng viên đi qua hai mép của cùng một vạch có thể nhận điểm tương tự. Bản thử thêm một nhánh định vị tâm dải. Top-hat trắng với phần tử cấu trúc ngang 1×21 làm rõ dải sáng hẹp. Giữ đoạn liên thông theo hàng dài 2–20 px và phù hợp màu sơn, tính tâm có trọng số tương phản rồi tích lũy phiếu mềm quanh tâm. Nhánh này tạo một cặp parabol bằng cùng bộ tìm kiếm hình học của P, có thể chọn cặp vạch khác với nhánh ridge.

Phép kiểm định giữ cả đáp ứng ridge và đáp ứng ở tâm dải. Với mỗi biên, chênh lệch điểm là 65% từ bản đồ có tâm dải và 35% từ ridge gốc. Điểm dùng các dải xa, giữa, gần với trọng số 0,18, 0,35, 0,47, vì vị trí dự đoán ở hai đầu nhạy với ngoại suy. Điểm tổng hợp ưu tiên cả biên yếu. Nếu dịch từ 22 px ở giữa ảnh, cả hai biên phải có mức tăng rõ. Nếu ứng viên qua kiểm định, mô hình từ nhánh tâm dải được dùng. Bài báo López và cộng sự gợi ý chấm ứng viên bằng tín hiệu ridge và ràng buộc cặp làn. Nhánh top-hat tham khảo cách định vị tâm dải của package Hà trong repo. Phần triển khai ở đây là sinh hai nghiệm từ hai nguồn bằng chứng, ghép và kiểm tra lợi ích theo dải hàng trên cả cặp trong một ảnh. [López và cộng sự](https://portalrecerca.uab.cat/en/publications/robust-lane-markings-detection-and-road-geometry-computation/) · [Tâm vạch của Hà](../src/ha/common.py) · [Mã nhánh tâm dải](../src/lane_curvature/stripe_evidence.py)

## P dùng hướng tiếp tuyến của vạch

P tạo thêm một cặp ứng viên bằng cách chấm đồng thời tâm dải sơn và hướng của ứng viên. Tích gradient Sobel sau khi làm trơn tạo tensor cấu trúc cục bộ. P so hướng tiếp tuyến suy ra từ tensor với đạo hàm của từng đường cong ngay tại hàng đang xét. Hướng của hai mép đối diện trên cùng một vạch được xem là tương đương qua góc kép. Độ mạnh của tensor giảm khi vùng ảnh thiếu tương phản hoặc có nhiều hướng, nên một vùng mờ ít tác động lên điểm. Sau khi khớp, từng biên có thể chuyển sang ứng viên mới nếu bằng chứng có hướng tăng đủ trên toàn đoạn. Các hàng gần hai đầu được nhân trọng số 1,4 và hai biên cuối vẫn phải giữ đúng thứ tự. [Mã đo hướng](../src/lane_curvature/directional_evidence.py) · [Mã chọn biên](../src/lane_curvature/proposed.py)

López và cộng sự dùng hướng ridge và độ mạnh ridge khi khớp cặp vạch bằng RANSAC. P dùng ý tưởng chấm theo hướng tiếp tuyến trong phép quét parabol hiện có, rồi kiểm tra từng biên với ứng viên tâm sơn. Một thử nghiệm trước đây dựa trên quy hoạch động của Jiao và cộng sự nối các độ lệch theo hàng và cho phép hai biên có phần hiệu chỉnh bậc ba riêng. Trên DEV của lần thử đó, cấu hình nối điểm 12 px tăng Acc@5 cong rõ từ 47,84% lên 48,33% và tăng sai số đầu mút từ 31,07 lên 31,47 px. [López và cộng sự](https://portalrecerca.uab.cat/en/publications/robust-lane-markings-detection-and-road-geometry-computation/) · [Jiao và cộng sự](https://arxiv.org/abs/1903.02765)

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
