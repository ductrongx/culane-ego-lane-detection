# TỔNG QUAN CÁC NGHIÊN CỨU VỀ PHÁT HIỆN Ổ GÀ BẰNG XỬ LÝ ẢNH



## 1. Phạm vi và cách đọc tài liệu

Tài liệu này tổng hợp bốn nguồn liên quan đến phát hiện hư hỏng mặt
đường, tập trung vào các phương pháp xử lý ảnh truyền thống. Cần phân
biệt hai loại nguồn: (i) bộ dữ liệu có ảnh và mặt nạ nhãn để đánh giá;
và (ii) nghiên cứu đề xuất thuật toán phát hiện. Các con số hiệu năng
trong những bài báo khác nhau không thể so sánh trực tiếp nếu chúng được
đo trên tập ảnh, quy trình gán nhãn và cách tính metric khác nhau.

Các chi tiết chưa xác minh được từ nguồn gốc được đánh dấu rõ ràng. Đặc
biệt, số lượng ảnh và kết quả định lượng của Buza et al. không được
khẳng định trong bản này.

## 2. Các nguồn và phương pháp liên quan

### 2.1. Passos et al. (2020) --- bộ dữ liệu ảnh đường và mặt nạ phân đoạn

Passos và cộng sự công bố bộ dữ liệu "Cracks and potholes in road
images", gồm 2.235 ảnh đường được thu thập tại Espírito Santo, Rio
Grande do Sul và Distrito Federal, Brazil. Bộ dữ liệu cung cấp ba mặt nạ
nhị phân tương ứng với đường/mặt đường, vết nứt và ổ gà. Thông tin phiên
bản dữ liệu mô tả nguồn ảnh có liên quan đến DNIT và việc loại bỏ một số
ảnh có người, phương tiện hoặc lỗi trong quá trình ghi ảnh \[1\].

Đối với bài tập, giá trị chính của nguồn này là dữ liệu và ground truth
dạng pixel mask. Đây không phải bằng chứng rằng một thuật toán SVM, KNN
hay MLP cụ thể đã được benchmark trong chính công bố dữ liệu. Vì vậy,
nên trích dẫn Passos et al. khi mô tả nguồn dữ liệu, số lượng ảnh và
nhãn; không gán cho nguồn này các kết quả phân loại chưa được xác minh.

### 2.2. Koch và Brilakis (2011) --- phân đoạn, hình học và texture

Koch và Brilakis đề xuất phương pháp phát hiện ổ gà trên ảnh mặt đường
asphalt. Nghiên cứu sử dụng 120 ảnh, gồm ổ gà có hình dạng/kích thước
khác nhau, các dạng hư hỏng khác và vùng mặt đường không hư hỏng, trong
điều kiện chiếu sáng đa dạng, kể cả bóng đổ. Quy trình gồm phân đoạn
vùng ứng viên, xem xét đặc trưng hình học/hình dạng, sau đó so sánh
texture bên trong vùng ứng viên với texture của mặt đường xung quanh.
Giả định quan trọng là vùng ổ gà thường có texture thô/hạt hơn bề mặt
asphalt nguyên vẹn \[2\].

Bài báo báo cáo accuracy 86%, precision 82% và recall 86% trên bộ ảnh
thí nghiệm của chính nghiên cứu \[2\]. Đây là baseline nghiên cứu đáng
tham khảo vì kết hợp thông tin phân đoạn, hình học và texture thay vì
chỉ dựa vào một ngưỡng cường độ sáng. Tuy nhiên, các kết quả này không
thể xem là kết quả kỳ vọng trên bộ dữ liệu Passos nếu chưa chạy lại
thuật toán trên cùng tập kiểm thử.

### 2.3. Buza et al. (2013) --- Otsu và spectral clustering

Buza và cộng sự giới thiệu hướng phát hiện ổ gà sử dụng xử lý ảnh kết
hợp spectral clustering. Các tổng quan ngành mô tả pipeline có sử dụng
ngưỡng Otsu và spectral clustering để trích xuất vùng mặt đường bị hư
hỏng \[3\]. Hướng tiếp cận đáng quan tâm vì Otsu cung cấp bước phân
ngưỡng tự động, trong khi spectral clustering hỗ trợ gom nhóm vùng ảnh
dựa trên quan hệ tương đồng.

Chưa đủ bằng chứng đáng tin cậy để khẳng định các con số thường được
nhắc đến như 50 ảnh hoặc độ chính xác ước lượng diện tích 81%. Cũng cần
đọc bài báo gốc để xác định đầu ra là mặt nạ phân đoạn pixel, vùng ứng
viên hay ước lượng diện tích. Không nên dùng các con số này trong báo
cáo nếu chưa kiểm tra được nguồn gốc.

### 2.4. Ryu et al. (2015) --- hệ thống ITS và quản lý đường

Ryu và cộng sự xây dựng hệ thống phát hiện ổ gà dựa trên ảnh thu từ
phương tiện khảo sát. Nghiên cứu mô tả việc kết hợp lọc hình thái,
ngưỡng histogram và đặc trưng hình học; các tổng quan phương pháp cũng
ghi nhận ordered histogram intersection \[4\]. Dữ liệu thực nghiệm được
thu từ 150 video clip khảo sát đường tại Hàn Quốc trong giai đoạn tháng
5--6 năm 2014 \[4\].

Kết quả bài báo gốc báo cáo cho phương pháp đề xuất là accuracy 73,5%,
precision 80,0% và recall 73,3%. Bài báo cũng cho thấy bóng đổ và hình
dạng có thể dẫn đến phát hiện nhầm; rung động khi ghi hình ảnh hưởng đến
dữ liệu \[4\]. Các số liệu 86% accuracy, 82% precision, 86% recall và mô
tả "90 ảnh" không được xác nhận cho nghiên cứu này, vì vậy không sử dụng
trong bản tổng hợp.

## 3. So sánh nhanh

  -----------------------------------------------------------------------
  Nguồn             Vai trò           Nội dung đã xác   Điểm cần lưu ý
                                      minh              
  ----------------- ----------------- ----------------- -----------------
  Passos et         Bộ dữ liệu        2.235 ảnh; ba     Dùng làm dữ
  al. (2020) \[1\]                    loại mask: mặt    liệu/ground
                                      đường, vết nứt, ổ truth; không gán
                                      gà                benchmark chưa
                                                        xác minh

  Koch & Brilakis   Thuật toán        Phân đoạn, hình   120 ảnh; Acc 86%,
  (2011) \[2\]                        học, shape cues   Prec 82%, Rec 86%
                                      và so sánh        trên dữ liệu
                                      texture           riêng

  Buza et           Thuật toán        Otsu thresholding Chưa xác minh số
  al. (2013) \[3\]                    và spectral       ảnh, metric và
                                      clustering        dạng đầu ra chi
                                                        tiết

  Ryu et al. (2015) Hệ thống          Lọc hình thái,    150 video clip;
  \[4\]                               ngưỡng histogram, Acc 73,5%, Prec
                                      hình học; ordered 80,0%, Rec 73,3%;
                                      histogram         nhạy với bóng đổ
                                      intersection      
  -----------------------------------------------------------------------

## 4. Đề xuất baseline cho bài tập

### 4.1. Baseline cơ bản: Otsu + morphology + connected components

Một baseline dễ triển khai và giải thích:

1.  Chuyển ảnh sang grayscale.
2.  Xác định ROI nếu bài toán cho phép và mô tả rõ ROI.
3.  Áp dụng Otsu thresholding.
4.  Dùng morphological opening/closing để giảm nhiễu và nối vùng.
5.  Lọc connected components theo diện tích/kích thước.
6.  Tạo binary mask và so sánh với ground-truth mask.

Đây là baseline thực nghiệm do nhóm xây dựng từ các kỹ thuật xử lý ảnh
truyền thống, không nên gọi là bản tái hiện đầy đủ phương pháp Buza et
al. nếu chưa đối chiếu bài báo gốc.

### 4.2. Baseline thứ hai: Koch-inspired

Nếu thời gian cho phép, có thể xây dựng baseline thứ hai lấy cảm hứng từ
Koch và Brilakis: tạo vùng ứng viên bằng phân đoạn; lọc theo hình học;
trích xuất đặc trưng texture của vùng ứng viên và vùng asphalt lân cận;
sau đó quyết định vùng nào có khả năng là ổ gà.

Nếu chỉ triển khai một phần pipeline, cần ghi rõ đây là "Koch-inspired
modified baseline", không tuyên bố tái hiện chính xác toàn bộ phương
pháp gốc.


## Tài liệu tham khảo

\[1\] B. T. Passos, M. J. Cassaniga, A. M. R. Fernandes, K. B. Medeiros,
and E. Comunello, "Cracks and potholes in road images," *Mendeley Data*,
Version 3, 2020, doi: 10.17632/t576ydh9v8.3.

\[2\] C. Koch and I. Brilakis, "Pothole detection in asphalt pavement
images," *Advanced Engineering Informatics*, vol. 25, no. 3,
pp. 507--515, Aug. 2011, doi: 10.1016/j.aei.2011.01.002. https://www.researchgate.net/publication/220371471_Pothole_detection_in_asphalt_pavement_images

\[3\] E. Buza, S. Omanovic, and A. Huseinovic, "Pothole detection with
image processing and spectral clustering," in *Proc. 2nd International
Conference on Information Technology and Computer Networks*, 2013. https://www.researchgate.net/publication/263438152_Pothole_Detection_with_Image_Processing_and_Spectral_Clustering

\[4\] S.-K. Ryu, T. Kim, and Y.-R. Kim, "Image-based pothole detection
system for ITS service and road management system," *Mathematical
Problems in Engineering*, vol. 2015, Art. no. 968361, 2015, doi:
10.1155/2015/968361. https://www.researchgate.net/publication/283188383_Image-Based_Pothole_Detection_System_for_ITS_Service_and_Road_Management_System
