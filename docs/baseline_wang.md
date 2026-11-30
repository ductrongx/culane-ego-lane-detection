# Baseline Wang cho phân đoạn ổ gà

Wang et al. [1] kết hợp hai dấu hiệu thường gặp ở ổ gà trên mặt đường asphalt. Vùng ổ gà thường tối hơn mặt đường xung quanh và có kết cấu thô hơn. Năng lượng wavelet đo mức biến thiên theo nhiều hướng, còn cường độ xám giúp làm nổi các vùng tối có kết cấu.

## Thuật toán trong repo

Các ngưỡng và kích thước kernel trong mô tả dưới đây là cấu hình tham chiếu ban đầu. Xem mục **Hiệu chỉnh trên DEV** để dùng cấu hình đã dò.

Bài báo mô tả công thức năng lượng, thứ tự các phép hình thái và mục tiêu MRF. Bản Python dùng Haar, chuẩn hóa trong `LANE`, tập trung vào vùng đường mà bộ dữ liệu cung cấp. Giá trị khởi đầu của kernel trung vị, kernel mở/giãn ứng viên, hệ số MRF và số lượt ICM là lựa chọn triển khai. Cộng một hằng số nhỏ vào đường chéo hiệp phương sai giúp xử lý cụm RGB suy biến.

`wang_wavelet(image_rgb, lane_mask, return_steps=True)` nhận ảnh RGB `uint8` và mặt nạ `LANE` cùng kích thước. Gọi $p$ là một pixel và $\Omega$ là tập pixel thuộc `LANE`. Pipeline gồm hai giai đoạn. Bước 1–3 tìm một vùng ứng viên. Nếu vùng đó đạt các ngưỡng hình học, bước 4–5 mới tạo mặt nạ chi tiết.

Trong thí nghiệm, gọi `wang_baseline` hoặc `BASELINES["B4_wang"]` theo cùng giao diện với B0–B3.

```python
from pothole_shadow.baselines import wang_baseline

mask = wang_baseline(image_rgb, lane_mask, mode="lane")
mask_box = wang_baseline(image_rgb, lane_mask, mode="boxes", boxes=[[120, 80, 95, 60]])
```

`mode="lane"` là mặc định. `mode="boxes"` nhận tọa độ `[x, y, rộng, cao]` theo ảnh gốc, chạy Wang riêng cho từng box giao `LANE` và hợp các mask. Danh sách box rỗng trả mask rỗng. Hàm dùng [tiền xử lý chung](../src/pothole_shadow/core/preprocessing.py) và hỗ trợ `blur_ksize`, `open_ksize`, `close_ksize`, `min_area` như các baseline khác. Các tham số này mặc định bằng `1` vì Wang đã có lọc trung vị và tinh chỉnh mask riêng. `return_steps=True` trả `SegResult`; ảnh trung gian trong chế độ box có tiền tố `box_1_`, `box_2_`, v.v.

### Bước 1. Tính bản đồ năng lượng wavelet

Chuyển RGB sang ảnh xám rồi lọc trung vị $3\times3$, thu được ảnh $G$. Ở mỗi mức Haar, lấy từng khối $2\times2$ có các giá trị $a,b$ ở hàng trên và $c,d$ ở hàng dưới. Hệ số xấp xỉ và ba hệ số chi tiết của khối là

$$
A=\frac{a+b+c+d}{2},\qquad
D_1=\frac{a+b-c-d}{2},\qquad
D_2=\frac{a-b+c-d}{2},\qquad
D_3=\frac{a-b-c+d}{2}.
$$

Dùng ảnh xấp xỉ $A$ làm đầu vào cho mức kế tiếp. Tại mức $j=2,3$, tính độ lớn chi tiết $M_j=\sqrt{D_1^2+D_2^2+D_3^2}$. Nội suy song tuyến tính $M_j$ về kích thước ảnh gốc để được $\widetilde M_j$. Công thức năng lượng kết hợp texture và độ sáng là

$$
E_0(p)=\frac{\widetilde M_2(p)+\widetilde M_3(p)}{2\max(G(p),1)},\qquad
E(p)=\frac{E_0(p)}{\max_{q\in\Omega}E_0(q)}.
$$

Đặt $E(p)=0$ ngoài $\Omega$. Nếu vùng đường rỗng hoặc cực đại bằng 0, bản đồ trả về toàn 0. Đầu ra là `wavelet_energy` trong $[0,1]$. Ở cùng độ lớn chi tiết, mẫu số nhỏ làm vùng tối có năng lượng cao hơn. Mép bóng cũng có thể làm tử số tăng vì cường độ thay đổi đột ngột qua mép.

### Bước 2. Tạo vùng ứng viên bằng Otsu và hình thái học

Đưa $E(p)<0{,}3$ về 0, thu được $E_t$. Lượng tử hóa về 8 bit bằng $Q(p)=\operatorname{round}(255E_t(p))$. Tính histogram của $Q$ trong $\Omega$. Otsu chọn ngưỡng $t$ sao cho phương sai giữa hai lớp lớn nhất

$$
t=\arg\max_s\ \omega_0(s)\omega_1(s)[\mu_0(s)-\mu_1(s)]^2.
$$

Ở đây $\omega_i$ là tỉ lệ pixel và $\mu_i$ là mức trung bình của từng lớp khi chia theo ngưỡng $s$. Mặt nạ thô `threshold_mask` gồm các pixel $p\in\Omega$ có $Q(p)>t$. Mở rồi giãn mặt nạ bằng kernel elip $5\times5$, giới hạn lại theo `LANE` và giữ **thành phần liên thông lớn nhất** $C$, lưu tại `candidate`.

### Bước 3. Kiểm tra hình học của vùng ứng viên

Gọi $S=|C|$ là số pixel của vùng. Từ moment trung tâm bậc hai, lập ma trận tọa độ của các pixel quanh trọng tâm

$$
\mathbf K=\frac{1}{S}
\begin{bmatrix}
\mu_{20} & \mu_{11}\\
\mu_{11} & \mu_{02}
\end{bmatrix}.
$$

Với trọng tâm $(\bar x,\bar y)$, moment được tính bằng $\mu_{ij}=\sum_{(x,y)\in C}(x-\bar x)^i(y-\bar y)^j$. Từ hai trị riêng $\lambda_{\min}\leq\lambda_{\max}$ của $\mathbf K$, chiều dài hai trục của ellipse tương đương là $L_{\min}=4\sqrt{\lambda_{\min}}$ và $L_{\max}=4\sqrt{\lambda_{\max}}$. Bản triển khai dùng ba đại lượng sau.

| Đại lượng | Công thức | Điều kiện mặc định |
| --- | --- | --- |
| Diện tích ellipse | $A_e=\pi L_{\max}L_{\min}/4$ | $A_e>15\,000$ px² |
| Tỉ lệ trục | $e=L_{\max}/L_{\min}$ | $e>0{,}17$ |
| Độ đặc | $\rho=L_{\max}^2/(4\pi A_e)$ | $\rho>0{,}12$ |

Vùng rỗng hoặc suy biến bị loại. Vùng hợp lệ phải qua **cả ba** điều kiện. Nếu trượt một điều kiện, hàm trả mặt nạ rỗng. Công thức và điều kiện lấy từ phương trình (11)–(12), các ngưỡng tham chiếu lấy từ Bảng 1 của [1]. Với tỉ lệ trục được in trong (11), $e\ge 1$ cho mọi ellipse hợp lệ, nên ngưỡng 0,17 không loại thêm ứng viên. Script giữ ngưỡng này khi dò các tham số còn lại. Ngưỡng $A_e$ tính theo pixel nên phụ thuộc kích thước ảnh.

### Bước 4. Tinh chỉnh nhãn bằng MRF

Sau khi $C$ qua bộ lọc, chạy MRF trên toàn bộ vùng xử lý `LANE`. Chạy k-means với $k=2$ trên năng lượng $E$ để khởi tạo nhãn. Cụm có tâm năng lượng cao hơn nhận nhãn $1$ (ổ gà), cụm còn lại nhận nhãn $0$ (nền). Kết quả khởi tạo là `mrf_initial`.

Với mỗi nhãn $i$, ước lượng trung bình $\boldsymbol m_i$ và hiệp phương sai $\boldsymbol\Sigma_i$ của vector màu RGB từ cụm khởi tạo. Code cộng $4\mathbf I_3$ vào hiệp phương sai để ma trận khả nghịch. Chi phí gán pixel có vector màu $\mathbf x_p$ vào lớp $i$ là âm log của mật độ Gaussian sau khi bỏ hằng số chung

$$
U_p(i)=\frac12\left[
(\mathbf x_p-\boldsymbol m_i)^\mathsf T
\boldsymbol\Sigma_i^{-1}
(\mathbf x_p-\boldsymbol m_i)+\log\det\boldsymbol\Sigma_i
\right].
$$

ICM cập nhật mỗi pixel bằng nhãn có tổng chi phí thấp hơn

$$
\ell_p\leftarrow \arg\min_{i\in\{0,1\}}
\left[
U_p(i)+\beta\sum_{q\in N_8(p)}\mathbf 1[i\ne\ell_q]
\right].
$$

$N_8(p)$ chỉ gồm các láng giềng hợp lệ trong `LANE`. Số hạng thứ hai phạt việc gán nhãn khác với láng giềng, với $\beta=0{,}8$ mặc định. Nếu hai chi phí bằng nhau, giữ nhãn cũ. Dừng khi nhãn ổn định hoặc sau tối đa 12 lượt. Đầu ra là `mrf_mask`.

### Bước 5. Làm sạch và trả mặt nạ

Đóng hình thái học với kernel elip $7\times7$, cắt theo `LANE` và giữ thành phần lớn nhất. Đóng tiếp với kernel $37\times37$ để lấp lỗ lớn hơn rồi cắt lại theo `LANE`. Co với kernel $21\times21$ để bỏ phần mảnh, giữ lõi liên thông lớn nhất, rồi giãn bằng cùng kernel. Tô kín biên ngoài bằng contour và giới hạn theo `LANE` để trả mask Boolean cùng kích thước ảnh gốc (`final_mask`). `outer_edge` lưu biên Canny của mask. Paper dùng biên Canny ở bước cuối. Contour của mask được dùng để tạo vùng kín cho phép chấm IoU pixel.

## Lịch sử hiệu chỉnh trên DEV

Lượt dò tham số chạy Wang trên `LANE` của ảnh gốc DEV có tỉ lệ bóng ước lượng bằng 0. Bộ ước lượng có thể bỏ sót bóng. Nhóm dùng 160 ảnh để chọn tham số, cân bằng 80 ảnh có ổ gà và 80 ảnh không có ổ gà. Hai tuyến DF 020 và ES 259 được giữ riêng, lấy tổng cộng 70 ảnh cân bằng để kiểm tra tham số sau khi chốt. Tập EVAL của repo dành cho đánh giá tiếp theo.

Ở vòng đầu, script dò kernel trung vị, ngưỡng năng lượng, kernel tạo ứng viên và các ngưỡng hình học. Sáu tổ hợp có F1 của vùng ứng viên cao nhất vào vòng hai. Vòng này chọn cấu hình theo **micro-F1 của mặt nạ cuối trên 160 ảnh gốc**, gồm cả ảnh không có ổ gà. Lưới gồm các ngưỡng hình học, trọng số MRF và kernel đóng, co/giãn. Sau khi chốt, script kiểm tra chất lượng mask trên ảnh gốc của hai tuyến giữ riêng. Đây là bước kiểm tra điều kiện cơ sở trước khi kết luận về điểm gãy do bóng.

Cấu hình thắng trên tập dò được lưu trong `WANG_DEV_PARAMS`.

```python
from pothole_shadow.baselines import WANG_DEV_PARAMS, wang_wavelet

mask = wang_wavelet(image_rgb, lane_mask, **WANG_DEV_PARAMS)
```

Trong cấu hình đã hiệu chỉnh, Otsu vẫn chọn ngưỡng khi `energy_floor=0`. Kernel trung vị và kernel tạo ứng viên đều có kích thước 9×9. Diện tích ellipse tối thiểu là 600 px². Kernel co và giãn cuối có kích thước 11×11. Lời gọi không truyền `WANG_DEV_PARAMS` sử dụng ngưỡng tham chiếu của bản tái hiện hiện tại.

### Kết quả bản tái hiện hiện tại

Cấu hình thắng trong 3.456 tổ hợp của vòng phân vùng cuối đạt **micro-F1 0,108** trên 160 ảnh dùng để dò. Trên 70 ảnh DEV giữ riêng, micro-F1 là **0,045** và **0/35** ảnh có ổ gà đạt IoU ≥ 0,5. Dùng các ngưỡng tham chiếu của bản tái hiện cho micro-F1 **0,000** trên cùng 70 ảnh.

Rà bằng mắt trên ảnh thu nhỏ phát hiện một số bóng bị bộ ước lượng bỏ sót. Sau khi loại các ca có bóng rõ hoặc còn nghi ngờ, đánh giá lại cấu hình đã chốt trên **47 ảnh**, gồm 23 ảnh có ổ gà và 24 ảnh đường lành. Wang đạt **micro-F1 0,036** và **0/23** ảnh có ổ gà đạt IoU ≥ 0,5. Kết quả chưa đủ để dùng Wang làm mốc phân vùng tốt trước khi thêm bóng.

### Kết quả lịch sử của bản triển khai trước

Micro-F1 trên 160 ảnh dùng để dò là **0,073**. Trên 70 ảnh DEV giữ riêng, cấu hình Wang ban đầu có F1 bằng 0 trên ảnh gốc. Trên cùng ảnh gốc, B2 đạt **0,032** và P_row đạt **0,157**.

| Điều kiện trên 70 ảnh giữ riêng | Micro-F1 của Wang đã hiệu chỉnh |
| --- | ---: |
| Ảnh gốc ít bóng theo ước lượng | 0,065 |
| Bóng mềm | 0,013 |
| Bóng sắc | 0,015 |
| Bóng lá | 0,006 |

Trên ảnh gốc, Wang có precision **0,039**, recall **0,195** và báo nhầm trên **15/35** ảnh không có ổ gà. Phủ bóng làm F1 giảm thêm, trong khi chất lượng phân đoạn trước khi phủ bóng vẫn thấp.

## Chọn Wang trong khung cho thí nghiệm bóng đổ

Nhóm chọn **Wang trong bounding box cho trước** để đo mức suy giảm chất lượng phân vùng trên ảnh camera xe khi thêm bóng. Mỗi lần chạy chỉ cho phép dự đoán trong phần giao của một box với `LANE`, rồi hợp các mask. Giữ cùng box cho ảnh gốc và ảnh có bóng. Cấu hình hiện tại dùng ngưỡng diện tích ellipse **250 px²**, median **9×9**, MRF **`beta=0.2`** và kernel co **7×7** ở bước tinh chỉnh, không giãn thêm mask đầu ra. Trên 23 ảnh DEV đối chiếu, giảm `beta` từ `0.8` xuống `0.2` đưa IoU gộp từ `0.391` lên `0.444` và cải thiện IoU trên 18 ảnh. [Notebook Wang trong khung](../notebooks/05_baseline_wang_box.ipynb) · [Khung khoanh tay trên 10 ảnh DEV](../notebooks/fixtures/wang_dev_boxes.json)

Script [sinh box từ mask](../scripts/05_export_pothole_boxes.py) mặc định nới **20% mỗi phía**, giới hạn theo mép ảnh, rồi ghi vào `data/boxes.json`. Những box đã sửa bằng app giữ tọa độ đã lưu. Để tái lập cấu hình box ôm sát của lượt E1 đầu tiên, dùng `--padding 0` và xuất vào thư mục riêng.

Lượt thăm dò ban đầu dùng ngưỡng ellipse **500 px²** và kernel co **11×11** cho Wang trong khung. Trên cùng 10 ảnh DEV có ổ gà thuộc tuyến DF 020, các mask được chấm trong toàn bộ `LANE`, kể cả pixel ổ gà nằm ngoài khung. Bóng thử là một dải chéo có hệ số sáng `k = 0.4`.

| Phương pháp | Micro-IoU ảnh gốc | Micro-IoU có bóng |
| --- | ---: | ---: |
| Tô cả khung | 0,289 | 0,289 |
| Wang trên `LANE` | 0,056 | 0,055 |
| **Wang trong khung, 500 px²** | **0,334** | **0,109** |
| GrabCut trong khung | 0,135 | 0,192 |

Wang trong khung có điểm xuất phát cao hơn tô cả khung và GrabCut trên nhóm ảnh này. Khi thêm bóng, mask Wang giảm rõ dù tọa độ box giữ nguyên. Micro-IoU của GrabCut tăng khi thêm bóng, nhưng IoU giảm ở 7/10 ảnh. Có ca GrabCut tô theo dải bóng và tình cờ phủ thêm pixel ổ gà. Cả Wang trong khung và GrabCut đều có 0/10 ảnh gốc đạt IoU ≥ 0,5, nên đây là kết quả thăm dò. Lượt E1 bên dưới đánh giá Wang trên các mức bóng quan sát được trong ảnh gốc.

Các thử nghiệm trước đó còn gồm **Siriborvornratanakul** (lọc contour bằng tương phản và độ sắc biên), **Random Forest**, **Random Forest + min-cut**, **Boosted Trees** và **Yousaf-inspired** (SIFT, SVM và normalized cut). Trên nhóm 47 ảnh DEV đã rà bóng, các phương pháp này chạy trên `LANE`. Random Forest và Boosted Trees chỉ đạt IoU ≥ 0,5 ở tối đa 2/23 ảnh có ổ gà. Ba phương pháp còn lại đạt 0/23. Kết quả này thuộc bài toán tìm và phân vùng trên làn đường. Quyết định chọn Wang trong khung dựa trên phép so sánh 10 ảnh với cùng khung ở bảng trên.

### Kết quả E1 với bóng thật trên 171 ảnh EVAL

Hai lượt chạy dùng cùng 171 ảnh camera xe gốc có ổ gà, cùng box sinh từ mask nhãn và nới 20% mỗi phía, ngưỡng ellipse 250 px², median 9×9, kernel cuối 7×7 và không giãn thêm mask. Lượt chạy dùng `--no-synthetic`. Bảng so sánh `beta=0.8` với `beta=0.2`, tính precision, recall và IoU bằng cách gộp số pixel đúng, tô lố và bỏ sót trong từng nhóm. Vì box được sinh từ nhãn, số liệu đo chất lượng phân vùng khi đã có khung. [Thiết kế E1](E1_EXPERIMENT.md)

| Mức bóng | Số ảnh | Precision 0,8 → 0,2 | Recall 0,8 → 0,2 | IoU 0,8 → 0,2 |
| --- | ---: | ---: | ---: | ---: |
| Ít hoặc không bóng (`tier_1`) | 157 | 82,8% → 77,8% | 22,3% → 28,6% | 0,213 → 0,265 |
| Bóng vừa (`tier_2`) | 10 | 22,3% → 46,9% | 9,1% → 23,9% | 0,069 → 0,188 |
| Bóng nặng (`tier_3`) | 4 | 33,4% → 41,0% | 9,2% → 12,8% | 0,078 → 0,108 |
| **Toàn tập EVAL** | **171** | **75,7% → 74,1%** | **20,9% → 27,5%** | **0,196 → 0,251** |

IoU tăng trên **109 ảnh**, giữ nguyên trên **18 ảnh** và giảm trên **44 ảnh**. Số ảnh đạt IoU ≥ 0,5 tăng từ **32 lên 43**, đều thuộc nhóm ít hoặc không bóng. Số ảnh có mask rỗng tăng từ **16 lên 17**. Hai nhóm bóng vừa và bóng nặng có 10 và 4 ảnh, nên các điểm này chỉ mô tả kết quả trên hai nhóm đã đo. [Báo cáo lượt `beta=0.8`](../experiments/outputs/e1_wang_boxes_no_dilate/e1_summary.md) · [Báo cáo lượt `beta=0.2`](../experiments/outputs/e1_wang_boxes_beta02/e1_summary.md) · [So sánh mask ít bóng](../experiments/outputs/e1_wang_boxes_beta02/wang_anh_it_bong.png) · [So sánh mask bóng vừa và nặng](../experiments/outputs/e1_wang_boxes_beta02/wang_anh_co_bong.png)

## Tài liệu tham khảo

[1] P. Wang, Y. Hu, Y. Dai, and M. Tian, “Asphalt Pavement Pothole Detection and Segmentation Based on Wavelet Energy Field,” *Mathematical Problems in Engineering*, vol. 2017, Art. no. 1604130, 2017. [doi:10.1155/2017/1604130](https://doi.org/10.1155/2017/1604130).
