# Hai đề tài mở rộng: nông nghiệp, xử lý ảnh cổ điển

Tài liệu này lưu hai đề tài làm thêm ngoài hai đề tài giao thông đang có trong repo (ổ gà dưới bóng đổ, hai biên làn trên đường cong). Hai đề tài được chọn theo khung của [hướng dẫn bài tập lớn](../Computer_Vision%2032.pdf):

- Bộ ba **tác vụ + dữ liệu ảnh thật công khai + một thách thức C** nằm trong bảng chiều khó (Mục 3.1).
- Toàn bộ baseline và phương pháp đề xuất P là **kỹ thuật xử lý ảnh cổ điển** (OpenCV, scikit-image, NumPy). Không dùng deep learning, không cần GPU, mỗi ảnh xử lý trong khoảng một giây trên laptop.
- Cường độ của C **đo được bằng một con số trên từng ảnh hoặc từng đối tượng**, nên chia được ít nhất ba tầng cho E1–E4.
- P nối trực tiếp về các chương của môn học (Ch.2–Ch.4) và có chỗ để suy dẫn định lượng điểm gãy (Mức 3 của thang tính mới).

| | Đề tài 1: Hàng cây dưới áp lực cỏ dại | Đề tài 2: Đếm táo khi quả chồng che |
| --- | --- | --- |
| Lĩnh vực | Robot nông nghiệp, dẫn hướng theo hàng | Ước lượng năng suất vườn cây ăn quả |
| Dataset | CRDLD v3.0 (Đại học Lincoln) [2] | MinneApple (Đại học Minnesota) [8] |
| Chiều khó C | Nền lộn xộn: cỏ dại mọc giữa hàng | Che khuất: quả dính chùm, che lẫn nhau |
| Baseline | ExG → Otsu → Hough | Ngưỡng màu → đếm thành phần liên thông |
| P | Radon + lọc thông dải Fourier theo chu kỳ hàng | Distance transform + h-maxima + watershed có marker, h thích nghi theo bán kính quả |
| Chương chính | Ch.2 (Fourier, biến đổi hình học), Ch.3 (Hough) | Ch.4 (phân đoạn, watershed), Ch.2 (hình thái học) |
| Điểm mạnh | Dùng lại được bộ khớp đường và Hough của đề tài làn | Phân tầng C lấy thẳng từ mask nhãn, điểm gãy suy dẫn được bằng hình học |

---

## Đề tài 1: Phát hiện hàng cây trồng dưới áp lực cỏ dại

> **Một câu tóm tắt:** Từ ảnh camera gắn trước robot chạy trên ruộng, ước lượng vị trí và hướng các hàng cây để robot đi giữa hàng. Hệ thống phải làm được cả khi **cỏ dại mọc dày giữa các hàng**, lúc cỏ và cây dính thành một mảng xanh liền và các phương pháp thông thường không còn tách ra được hàng nào là hàng cây.

### 1.1. Bối cảnh thực tế

- Robot làm cỏ, phun thuốc hoặc cắt tỉa cần đi **đúng giữa hai hàng cây** để không đè lên cây. GPS RTK đắt, và vẫn sai khi hàng được gieo lệch so với bản đồ, nên dẫn hướng bằng camera là cách phổ biến [2], [3].
- Ruộng cần robot làm cỏ nhất cũng chính là ruộng **nhiều cỏ nhất**. Đây là nghịch lý thực tế: điều kiện cần hệ thống nhất lại là điều kiện làm hệ thống hỏng.
- **Người dùng:** bộ điều khiển dẫn hướng của robot, nhận góc lệch và độ lệch ngang của hàng giữa so với trục xe.

### 1.2. Bài toán

| | Mô tả |
| --- | --- |
| **Đầu vào** | Một ảnh RGB từ camera trước robot (Intel RealSense D435i trên robot Husky [2]) |
| **Đầu ra** | Đường thẳng của hàng giữa (`center_row`) và các hàng kề (`left_row_1`, `right_row_1`), biểu diễn bằng góc và vị trí cắt đáy ảnh |
| **Bài toán lõi được chấm** | Tách tín hiệu hàng cây khỏi tín hiệu cỏ dại trước bước khớp đường |

### 1.3. Dataset: CRDLD v3.0

| Mục | Nội dung |
| --- | --- |
| Tên | CropRow Detection Lincoln Dataset (CRDLD), bản v3.0 |
| Nguồn | [github.com/JunfengGaolab/CropRowDetection](https://github.com/JunfengGaolab/CropRowDetection), ảnh tải qua Google Drive theo hướng dẫn trong repo |
| Bài báo gốc | de Silva và cộng sự [2] (bản dataset trước: [3]) |
| Thiết bị | Intel RealSense D435i gắn trước robot Husky, ruộng ở Lincoln (Anh) |
| Quy mô | 1.505 ảnh củ cải đường (1.075 train, 430 test) và 245 ảnh ngô (175 train, 70 test), tổng 1.750 ảnh. Bản lịch sử có 2.000 ảnh. |
| Nhãn | File LabelMe JSON. Mỗi hàng là một polyline có nhãn vị trí (`center_row`, `left_row_1`, `right_row_1`, …). Script `codes/prepare_dataset.py` sinh mask hàng (trắng 255 trên nền đen, nét rộng 6 px). |
| Điều kiện ruộng | 11 loại (a–k): Horizontal Shadow, Front Shadow, Small Crops, Large Crops, **Sparse Weed**, **Dense Weed**, Sunny, Cloudy, Discontinuities, Slope/Curve, Tyre Tracks. Bảng 2 trong repo ghép các loại này thành 50 lớp dữ liệu. |
| Giấy phép | **Repo không ghi giấy phép.** Báo cáo phải trích dẫn [2] và ghi rõ chưa có giấy phép công bố. Nên email tác giả nếu định phát hành lại ảnh mẫu. |

**Chia DEV/EVAL:** dùng tập train gốc làm DEV (chọn tham số, E2) và tập test gốc làm EVAL (E1, E3, E4). Nhãn điều kiện được gán theo **lớp** (thứ tự tên file trong bản lịch sử), không phải cho từng ảnh, nên cần một bước map ảnh → lớp → loại điều kiện theo Bảng 2.

### 1.4. Thách thức C: nền lộn xộn do cỏ dại

**Cách C xuất hiện trong ảnh:** sau khi tách thực vật khỏi đất bằng chỉ số màu, pixel cỏ và pixel cây trồng **cùng màu xanh**. Chỉ số màu không phân biệt được hai loại này. Khi cỏ dày, dải đất trống giữa hai hàng (thứ tạo ra cấu trúc hàng) bị lấp đầy.

**Đo cường độ C trên từng ảnh.** Dùng mask thực vật `V` (ExG + Otsu, cùng bước với baseline) và mask dải hàng `R` (polyline nhãn nong ra thành dải rộng `w` px, chọn `w` theo bề rộng tán cây trên DEV):

```
W = |V ∩ ¬R| / |V|            tỷ lệ thực vật nằm NGOÀI dải hàng (chủ yếu là cỏ)
r = mật độ V giữa hàng / mật độ V trong hàng      tương phản hàng–khe
```

- `W` là chỉ số chính để phân tầng. `r` dùng cho dự đoán điểm gãy ở mục 1.8.
- **Ba tầng:** chia EVAL theo phân vị của `W` tính trên DEV (ví dụ ít cỏ / vừa / dày), rồi đối chiếu với nhãn Sparse Weed / Dense Weed của dataset. Hai cách phân tầng phải khớp nhau phần lớn; chỗ lệch được ghi vào báo cáo.
- Nếu tầng nặng không đủ ảnh, gộp thêm lớp Dense Weed từ ngô và báo riêng theo loại cây.

**Giả định thu hẹp (cố định các chiều khó khác):**

| Chiều khó | Cách cố định | Vì sao chấp nhận được |
| --- | --- | --- |
| Góc nhìn và tỷ lệ | Camera gắn cứng trên robot, độ cao và góc nghiêng không đổi → dùng một homography cố định | Đúng với cách thu dữ liệu của [2] |
| Hình dạng hàng | Tập chính loại lớp Slope/Curve, chỉ giữ hàng thẳng | Giữ C là cỏ, không lẫn với độ cong |
| Ánh sáng, bóng đổ | Loại hai lớp Horizontal/Front Shadow khỏi tập chính, hoặc giữ tỷ lệ bóng như nhau giữa các tầng | Để chứng minh ở E1 rằng baseline hỏng vì cỏ, không phải vì bóng |
| Loại cây | Tập chính chỉ dùng củ cải đường, ngô để kiểm tra khái quát | Khoảng cách hàng và hình dạng tán khác nhau giữa hai loại cây |

### 1.5. Hạn chế F của cách làm thông thường

Pipeline chuẩn trong tài liệu là chỉ số màu → nhị phân hóa → Hough hoặc hồi quy tuyến tính [1], [4]. Dưới tác động của C:

1. Otsu trên ExG tách **thực vật khỏi đất**, không tách **cây khỏi cỏ**. Mọi pixel cỏ đều vào mask.
2. Mỗi pixel cỏ bỏ một phiếu vào bộ tích lũy Hough. Cỏ giữa hàng sinh các đỉnh giả và **làm phẳng đỉnh thật** vì khe đất (nơi đáng lẽ không có phiếu) đã bị lấp.
3. Biểu hiện quan sát được: góc hàng giữa lệch nhiều độ, đường bị kéo về phía mảng cỏ lớn, hoặc chọn nhầm đường chéo qua hai hàng. Montalvo và cộng sự [1] mô tả đúng hiện tượng này: khi cỏ dày, cỏ và cây gộp thành một mảng nên trọng tâm và các đặc trưng dải bị xác định sai. Nhóm của de Silva [2], [3] cũng báo cỏ dày giữa hàng và hàng đứt đoạn là hai điều kiện khó nhất.

### 1.6. Baseline

- **B0 (baseline chính):** ExG = 2G − R − B [5] → Otsu [6] → mở hình thái học bỏ nhiễu → Hough chuẩn [7] → chọn đường mạnh nhất gần giữa ảnh làm `center_row`, hai đường kề làm `left_row_1`, `right_row_1`.
- **B1 (đối chứng có tài liệu):** thay Hough bằng chia dải ngang + trọng tâm dải + hồi quy bình phương tối thiểu, theo hướng của [1]. B1 cho thấy F không phải do riêng Hough.

### 1.7. Phương pháp đề xuất P: lọc thông dải theo chu kỳ hàng

**Ý tưởng:** hàng cây là **cấu trúc lặp đều** (song song, cách đều nhau một khoảng `d`), còn cỏ phân bố **gần như ngẫu nhiên**. Trong miền tần số, năng lượng của hàng tập trung tại tần số `f₀ = 1/d` và các họa tần, còn năng lượng của cỏ trải đều trên phổ. Lọc thông dải quanh `f₀` giữ phần lớn tín hiệu hàng và chỉ giữ một phần nhỏ tín hiệu cỏ.

**Pipeline:**

1. ExG + Otsu, giống B0, để thành phần mới là thứ duy nhất khác biệt.
2. **Biến đổi phối cảnh về góc nhìn từ trên xuống (IPM)** bằng homography cố định (Ch.2, biến đổi hình học). Sau bước này các hàng thành đường song song cách đều `d`. Homography ước lượng một lần trên DEV từ điểm tụ của các polyline nhãn.
3. **Chiếu theo nhiều góc (biến đổi Radon):** với mỗi góc `θ` trong khoảng hẹp quanh hướng tiến, tính profile chiếu `p_θ(x)`. Đây là họ hàng trực tiếp của Hough (Ch.3).
4. **Lọc thông dải Fourier** (Ch.2): biến đổi FFT `p_θ`, giữ dải `[f₀ − B, f₀ + B]` cùng họa tần thứ hai. `f₀` lấy từ khoảng cách hàng đo trên DEV, cho phép dao động ±15% để chịu sai lệch gieo hạt.
5. **Chọn góc** `θ*` có năng lượng trong dải lớn nhất, và lấy vị trí hàng từ các đỉnh của profile đã lọc.
6. **Khớp lại trong ảnh gốc:** chỉ giữ pixel thực vật nằm trong dải ±`w/2` quanh vị trí hàng vừa tìm, chiếu ngược về ảnh phối cảnh, rồi khớp robust (Huber/IRLS, dùng lại code đề tài làn).

**Cơ chế (vì sao P xử lý được C):** C làm hỏng baseline qua đại lượng **tỷ lệ tín hiệu hàng trên tín hiệu cỏ trong bộ tích lũy**. P tác động vào đúng đại lượng đó. Gọi `E_c` là năng lượng hàng và `E_w` là năng lượng cỏ trong profile. Nếu cỏ xấp xỉ nhiễu trắng không gian thì sau lọc chỉ còn khoảng `E_w · 2B/f_max` năng lượng cỏ, còn phần lớn `E_c` được giữ. Tỷ lệ tín hiệu/nhiễu tăng khoảng `f_max/(2B)` lần.

**Vị trí trên thang tính mới:** Vidović và cộng sự [4] đã dùng bước "phát hiện mẫu lặp đều" kết hợp quy hoạch động. Phần nhóm tự làm: chuyển sang góc nhìn từ trên xuống rồi lọc thông dải trong miền Fourier kết hợp tìm góc bằng Radon; suy dẫn tỷ lệ tín hiệu/nhiễu và điểm gãy; kiểm chứng trên dữ liệu phân tầng theo `W`. Mức mục tiêu: **Mức 3**.

### 1.8. Dự đoán điểm gãy (viết trước khi chạy EVAL)

- Lọc thông dải chỉ cứu được khi profile vẫn còn dao động tại `f₀`. Biên độ thành phần `f₀` tỷ lệ với **hiệu mật độ thực vật trong hàng và giữa hàng**, nên tỷ lệ với `1 − r`.
- **P gãy khi `r → 1`:** khe giữa hàng bị cỏ lấp gần bằng mật độ trong hàng. Khi đó mask gần như toàn màu xanh và không còn chu kỳ nào để lọc.
- **Điều kiện gãy định lượng:** biên độ tại `f₀` rơi xuống dưới mức nhiễu nền của cỏ trong dải `2B`. Nhóm đo mức nhiễu trên DEV rồi **ghi con số `r_gãy` cụ thể vào báo cáo trước khi chạy E4**.
- **Các điểm gãy phụ dự kiến:**
  - Cỏ mọc thành hàng song song (ví dụ dọc vết bánh xe, lớp Tyre Tracks) sinh chu kỳ giả.
  - Hàng đứt đoạn dài (lớp Discontinuities) làm giảm `E_c`.
  - Khoảng cách hàng lệch quá ±15% khỏi `f₀` đã giả định.

### 1.9. Thước đo

- **Sai số góc** của `center_row` (độ) và **sai số vị trí ngang** tại đáy ảnh (px), so với polyline nhãn.
- **Tỷ lệ thành công:** sai số góc ≤ 5° **và** sai số ngang ≤ ngưỡng chọn trên DEV. Báo thêm chỉ số kết hợp góc và vị trí theo cách của [3] để so được với tài liệu.
- Báo theo **từng tầng `W`**, kèm số ảnh mỗi tầng. Báo riêng hàng giữa và hàng kề.

### 1.10. Kế hoạch bốn thí nghiệm

| Mã | Dữ liệu | Nội dung |
| --- | --- | --- |
| E1 | EVAL, 3 tầng `W` | B0, B1 theo tầng. Ít nhất 3 ảnh hỏng tiêu biểu kèm ảnh bộ tích lũy Hough. Kiểm tra tỷ lệ ảnh bóng, cây nhỏ/lớn giữa các tầng để chứng minh nguyên nhân là cỏ. |
| E2 | DEV | Khảo sát bề rộng dải `B` ∈ {hẹp, vừa, rộng}, dải góc Radon, bề rộng dải giữ pixel `w`. Ảnh trung gian: mask ExG, ảnh nhìn từ trên xuống, profile thô, phổ, profile đã lọc, kết quả khớp. |
| E3 | EVAL | (a) Bỏ lọc thông dải, giữ Radon trên profile thô. (b) Bỏ IPM, lọc trên ảnh phối cảnh. (c) Bỏ cả hai, tương đương B0. Nếu (a) không tụt về gần B0 thì lọc tần số không phải thứ đang xử lý C. |
| E4 | EVAL + làm nặng có kiểm soát | Báo theo `r` trên ảnh thật. Thêm đối chứng có kiểm soát: dán các mảng cỏ **cắt từ ảnh thật khác** vào khe giữa hàng với mật độ tăng dần cho đến khi P hỏng. So `r_gãy` quan sát được với dự đoán ở mục 1.8. |

### 1.11. Rủi ro và việc cần kiểm tra trước khi chốt

- [ ] Tải dataset, map ảnh → lớp → loại điều kiện. Đếm số ảnh Dense Weed trong EVAL sau khi loại Slope/Curve và hai lớp bóng.
- [ ] **Chạy thử B0 trên khoảng 30 ảnh mỗi tầng.** Nếu B0 không tụt rõ ở tầng cỏ dày thì C chưa đủ mạnh, cần đổi ngưỡng tầng hoặc đổi dataset.
- [ ] Kiểm tra camera có thật sự cố định giữa các lần thu (homography dùng chung được không).
- [ ] Giấy phép dataset chưa rõ (xem mục 1.3).

---

## Đề tài 2: Đếm táo trên cây khi quả chồng che nhau

> **Một câu tóm tắt:** Từ ảnh chụp tán cây trong vườn táo, đếm số quả để ước lượng năng suất trước thu hoạch. Hệ thống phải đếm đúng cả khi **nhiều quả dính chùm và che lẫn nhau**, lúc cách làm thông thường đếm cả chùm thành một quả.

### 2.1. Bối cảnh thực tế

- Chủ vườn cần ước lượng sản lượng sớm để thuê nhân công, đặt kho lạnh và ký hợp đồng bán. Hiện nay việc này thường làm bằng cách **đếm tay trên vài cây mẫu rồi nhân lên**, vừa chậm vừa sai lệch lớn [9], [10].
- Đếm từ ảnh (điện thoại, camera trên xe chạy dọc hàng cây) cho phép phủ toàn vườn. Táo mọc thành chùm tự nhiên, nên **đếm thiếu do dính chùm là lỗi hệ thống**, không phải lỗi ngẫu nhiên.
- **Người dùng:** chủ vườn hoặc kỹ sư nông học, nhận số quả theo ảnh, theo cây, theo hàng.

### 2.2. Bài toán

| | Mô tả |
| --- | --- |
| **Đầu vào** | Một ảnh RGB 1280×720 chụp tán cây táo trong điều kiện ánh sáng tự nhiên |
| **Đầu ra** | Số quả trong ảnh và vị trí (tâm) từng quả |
| **Bài toán lõi được chấm** | Tách một vùng quả dính chùm thành đúng số quả bên trong |

### 2.3. Dataset: MinneApple

| Mục | Nội dung |
| --- | --- |
| Tên | MinneApple: A Benchmark Dataset for Apple Detection and Segmentation [8] |
| Nguồn | Mã: [github.com/nicolaihaeni/MinneApple](https://github.com/nicolaihaeni/MinneApple). Dữ liệu: [conservancy.umn.edu/handle/11299/206575](https://conservancy.umn.edu/handle/11299/206575) |
| Thiết bị, thời gian | Video từ điện thoại Samsung Galaxy S4 tại Horticultural Research Center, Đại học Minnesota, từ 6/2015 đến 9/2016. Lấy mỗi khung thứ 5 cho tập train, mỗi khung thứ 30 cho tập test. |
| Tập phát hiện/phân đoạn | 670 ảnh train có **mask từng quả (instance)**, 1280×720. 331 ảnh test. Khoảng 41.000 quả được gán nhãn, từ 1 đến 120 quả mỗi ảnh, trung bình khoảng 41. |
| Tập đếm | Các patch nhỏ cắt quanh vùng nghi có quả bằng một bộ phát hiện GMM, mỗi patch gán tay một số đếm. Phần chữ trong bài ghi 13.000 patch train và 2.874 patch test, nhưng Bảng I ghi số khác (64.597 / 5.764). **Hai số này mâu thuẫn**, cần kiểm tra khi tải về. |
| Nhãn test | **Không công bố.** Phải nộp kết quả lên máy chủ CodaLab. |
| Giấy phép | Mã nguồn: MIT. Giấy phép riêng của dữ liệu cần xem trên trang UMN Conservancy (chưa đọc được trong lúc soạn tài liệu này). |

**Chia DEV/EVAL:** vì nhãn test bị ẩn, cả DEV lẫn EVAL đều lấy từ **670 ảnh train có mask**. Ảnh là khung trích từ video (mỗi khung thứ 5) nên các ảnh liền nhau gần như trùng nhau. **Phải chia theo chuỗi video hoặc theo cây**, không chia ngẫu nhiên từng ảnh, để tránh rò rỉ giữa DEV và EVAL. Dùng tập phát hiện có mask làm dữ liệu chính, vì từ mask tính được chính xác cường độ C. Tập đếm chỉ dùng làm kiểm tra phụ.

### 2.4. Thách thức C: che khuất do quả dính chùm

**Cách C xuất hiện trong ảnh:** hai hay nhiều quả chạm hoặc chồng lên nhau tạo thành **một vùng màu liền**. Ngưỡng màu không thấy được ranh giới giữa các quả vì hai quả cùng màu. Ranh giới chỉ còn thể hiện qua **hình dạng**: vùng có eo thắt giữa các khối tròn.

**Đo cường độ C từ mask nhãn (không cần gán nhãn thêm):**

1. Hợp tất cả mask quả trong ảnh thành một mask, rồi tách thành phần liên thông. Mỗi thành phần là một **cụm**. Số quả nhãn nằm trong cụm là **kích thước cụm `k`**.
2. Với mỗi cặp quả chạm nhau trong cụm, tính **độ chồng chuẩn hóa** `s/r`: `s` là khoảng cách hai tâm, `r` là bán kính tương đương (√(diện tích/π)) của quả nhỏ hơn.

**Ba tầng (đơn vị chấm là cụm):** `k = 1` (quả đứng riêng), `k = 2–3`, `k ≥ 4`. Đơn vị cụm giữ các chiều khó khác (ánh sáng, nền lá) gần như như nhau giữa các tầng vì các cụm cùng nằm trên những ảnh như nhau. Đây là lập luận chính cho E1.

**Giả định thu hẹp:**

| Chiều khó | Cách cố định | Vì sao chấp nhận được |
| --- | --- | --- |
| Biến thiên màu (táo xanh lẫn lá) | Tập chính chỉ dùng ảnh **táo đỏ**, táo xanh để ở phần thảo luận | Với táo xanh, bước tách màu tự hỏng trước khi tới được C. Linker và cộng sự [9] phải xử lý riêng bài toán đó. |
| Ánh sáng | Báo riêng ảnh nắng gắt nếu tách được, vì nắng trực tiếp gây nhiều dương tính giả [9] | Tránh lẫn lỗi do ánh sáng với lỗi do dính chùm |
| Tỷ lệ | Ước lượng bán kính quả **ngay trong từng ảnh** (xem P) thay vì giả định một kích thước | Khoảng cách tới tán cây thay đổi giữa các chuỗi |
| Che bởi lá | Không cố định được. Ghi nhận như yếu tố nhiễu, đo riêng lỗi đếm thừa | Lá che làm một quả vỡ thành hai mảnh, sai theo chiều ngược lại với C |

### 2.5. Hạn chế F của cách làm thông thường

- Pipeline chuẩn: tách màu quả → hình thái học → đếm thành phần liên thông. Mỗi cụm `k` quả cho **đúng 1 thành phần**, nên lỗi đếm thiếu của một cụm là **chính xác `k − 1`**. Đây là hạn chế F dự đoán được trước bằng lý thuyết và E1 kiểm chứng trực tiếp.
- Biến thể "đếm theo diện tích" (diện tích thành phần chia cho diện tích một quả trung vị) giảm lỗi này nhưng hỏng khi quả che nhau (diện tích nhìn thấy nhỏ hơn diện tích thật) và khi kích thước quả thay đổi.

### 2.6. Baseline

- **B0 (baseline chính):** chuyển sang Lab, ngưỡng trên kênh a* (đỏ–xanh lá) bằng Otsu [6] → mở/đóng hình thái học → bỏ vùng quá nhỏ → **số thành phần liên thông** là số quả, tâm thành phần là vị trí quả.
- **B1 (đối chứng mạnh hơn):** cùng mask với B0, số quả của mỗi thành phần = làm tròn (diện tích / diện tích trung vị của các thành phần nhỏ trong ảnh). Có B1 thì P không chỉ thắng một baseline quá yếu.
- **B2 (đối chứng có tài liệu):** Hough tròn trên ảnh cạnh của mask [13], hướng đã được Bargoti và Underwood [10] so sánh với watershed.

### 2.7. Phương pháp đề xuất P: watershed có marker, h thích nghi theo bán kính

**Ý tưởng:** quả táo gần tròn. Trong một cụm, mỗi quả tạo một **đỉnh** trong ảnh khoảng cách (distance transform). Hai quả chạm nhau để lại một **eo thắt** tạo thành **yên ngựa** giữa hai đỉnh. Tách cụm đúng nghĩa là tìm đúng số đỉnh, rồi dùng watershed chia vùng theo các đỉnh đó.

**Pipeline:**

1. Mask quả giống B0, để thành phần mới là thứ duy nhất khác biệt.
2. **Distance transform Euclid** trên mask (Ch.2/Ch.4). Mỗi pixel nhận giá trị bằng khoảng cách tới nền gần nhất.
3. **Ước lượng bán kính quả trong ảnh:** lấy trung vị bán kính tương đương của các thành phần **gần tròn** (độ tròn 4πA/P² cao), đó là các quả đứng riêng. Gọi là `r̂`.
4. **Marker bằng h-maxima** [14]: giữ các cực đại vùng có độ nổi ≥ `h`, với `h = α · r̂` (α chọn trên DEV). Tham số tỷ lệ theo `r̂` giúp cùng một α dùng được cho ảnh chụp xa và gần. Đây là phần thích nghi của nhóm.
5. **Watershed có marker** [11], [12] trên ảnh khoảng cách đảo dấu, giới hạn trong mask (Ch.4). Mỗi lưu vực là một quả.
6. Bỏ lưu vực quá nhỏ so với `r̂` (mảnh vỡ do lá che). Số lưu vực là số quả, tâm lưu vực là vị trí quả.

**Cơ chế (vì sao P xử lý được C):** C xóa ranh giới **màu** giữa các quả nhưng không xóa được ranh giới **hình dạng**. Distance transform biến hình dạng thành độ cao: tâm quả là đỉnh, eo thắt là thung lũng. h-maxima biến câu hỏi "có bao nhiêu quả" thành câu hỏi "có bao nhiêu đỉnh nổi hơn `h`". Đại lượng P tác động vào là **độ sâu yên ngựa giữa hai đỉnh**. Baseline bỏ qua hoàn toàn đại lượng này.

**Vị trí trên thang tính mới:** Bargoti và Underwood [10] đã dùng watershed để đếm táo trên bản đồ xác suất từ mạng MLP/CNN. Phần nhóm tự làm: dùng mask màu cổ điển thay mạng nơ-ron; chọn `h` thích nghi theo bán kính ước lượng trong ảnh; **suy dẫn điều kiện tách được** (mục 2.8) rồi kiểm chứng theo `s/r` trên nhãn thật. Mức mục tiêu: **Mức 3**.

### 2.8. Dự đoán điểm gãy (suy dẫn hình học, viết trước khi chạy EVAL)

Xét hai đĩa tròn bán kính `r`, tâm cách nhau `s` với `r ≤ s < 2r`, mask là hợp của hai đĩa:

- Tại mỗi tâm, distance transform bằng `r` (khoảng cách tới biên của chính đĩa đó không đổi khi hợp thêm đĩa kia).
- Tại trung điểm hai tâm (yên ngựa), distance transform bằng `√(r² − s²/4)`.
- Độ sâu yên ngựa: `Δ = r − √(r² − s²/4)`.

h-maxima giữ được hai đỉnh riêng khi `Δ > h`. Thay `h = α r` và giải ra:

```
s/r  >  2 · √(2α − α²)
```

Ví dụ với α = 0,15: hai quả **chỉ tách được khi s/r > 1,05**, tức tâm hai quả phải cách nhau hơn khoảng một bán kính. Chồng sâu hơn thì P đếm hai quả thành một.

- **Dự đoán có thể kiểm chứng:** tỷ lệ cặp quả được tách đúng giảm mạnh khi `s/r` đi qua ngưỡng `2√(2α − α²)` tính bằng α đã khóa trên DEV.
- **Đánh đổi:** α nhỏ cho ngưỡng thấp hơn (tách được chồng sâu hơn), nhưng nhiễu biên mask sinh đỉnh giả và đếm thừa trên quả đứng riêng. E2 phải trình bày đánh đổi này.
- **Điểm gãy phụ dự kiến:** quả bị lá che thành hình không tròn (đỉnh lệch, sinh hai đỉnh trên một quả); bán kính chênh lệch nhiều trong cùng cụm (công thức trên giả định hai bán kính bằng nhau); cụm `k ≥ 4` có quả nằm hoàn toàn sau quả khác (không còn đỉnh nào để tìm).

### 2.9. Thước đo

- **Theo cụm (chính):** sai số đếm tuyệt đối `|ĉ − k|` và tỷ lệ đếm đúng tuyệt đối, theo từng tầng `k`.
- **Theo cặp (cho E4):** tỷ lệ cặp quả chạm nhau được tách thành hai lưu vực, theo các khoảng `s/r`.
- **Theo ảnh:** MAE và sai số tương đối của tổng số quả.
- **Theo quả:** precision / recall / F1, ghép tâm dự đoán với mask nhãn (tâm nằm trong mask, ghép một-một).

### 2.10. Kế hoạch bốn thí nghiệm

| Mã | Dữ liệu | Nội dung |
| --- | --- | --- |
| E1 | EVAL, 3 tầng `k` | B0, B1, B2 theo tầng. Kiểm tra lỗi B0 có đúng bằng `k − 1` như dự đoán. Ít nhất 3 cụm hỏng tiêu biểu từ các chuỗi khác nhau. Chứng minh nguyên nhân là dính chùm (so độ sáng và tỷ lệ lá giữa các tầng). |
| E2 | DEV | Khảo sát α ∈ {0,05; 0,15; 0,30}, kích thước phần tử hình thái học, ngưỡng bỏ lưu vực nhỏ. Ảnh trung gian: ảnh gốc, mask a*, distance transform (bản đồ nhiệt), marker h-maxima, lưu vực watershed, kết quả đếm. |
| E3 | EVAL | (a) Bỏ watershed, giữ mask, tương đương B0. (b) Thay h-maxima bằng cực đại cục bộ thô (không ngưỡng `h`). (c) Thay `h = α r̂` bằng `h` cố định cho mọi ảnh. (a) kiểm tra watershed có phải thứ xử lý C. (c) kiểm tra phần thích nghi có đóng góp thật. |
| E4 | EVAL, phân theo `s/r` | Gom các cặp quả chạm nhau theo khoảng `s/r` (ví dụ 1,8 → 0,6). Vẽ tỷ lệ tách đúng theo `s/r` và đánh dấu ngưỡng dự đoán `2√(2α − α²)`. Đây là điểm gãy **trên dữ liệu thật**, không cần ảnh tổng hợp. |

### 2.11. Rủi ro và việc cần kiểm tra trước khi chốt

- [ ] Tải dataset, xác định cách nhận biết **chuỗi video / cây** từ tên file để chia DEV/EVAL không rò rỉ.
- [ ] Xác định ảnh nào là táo đỏ, ảnh nào là táo xanh (bài báo có nhắc cả hai loại).
- [ ] Đếm số cụm mỗi tầng trong EVAL. Tầng `k ≥ 4` phải có đủ cụm (ít nhất vài chục, từ nhiều chuỗi).
- [ ] **Chạy thử B0 trên khoảng 30 cụm mỗi tầng.** Kỳ vọng lỗi tăng theo `k`. Nếu bước tách màu đã hỏng nặng ngay ở tầng `k = 1` thì phải sửa bước tách màu (hoặc thu hẹp thêm) trước khi bàn tới C.
- [ ] Đọc giấy phép dữ liệu trên trang UMN Conservancy.
- [ ] Xác nhận mâu thuẫn số patch của tập đếm (13.000 trong phần chữ, 64.597 trong Bảng I) nếu có dùng tập đếm.

---

## Tài liệu tham khảo và phần trích xuất liên quan

Định dạng IEEE. Cột "Kiểm tra" ghi mức độ đã xác minh khi soạn tài liệu: **(đã xác minh)** là đã đối chiếu tên, tác giả, nơi đăng, DOI qua trang nhà xuất bản hoặc chỉ mục; **(cần kiểm tra)** là thông tin lấy từ chỉ mục thứ cấp hoặc trí nhớ, phải mở bản gốc trước khi đưa vào báo cáo.

### Đề tài 1

**[1]** M. Montalvo, G. Pajares, J. M. Guerrero, J. Romeo, M. Guijarro, A. Ribeiro, J. J. Ruz, and J. M. Cruz, "Automatic detection of crop rows in maize fields with high weeds pressure," *Expert Systems with Applications*, vol. 39, no. 15, pp. 11889–11897, 2012, doi: 10.1016/j.eswa.2012.02.117. *(tên, tác giả, tập, trang đã xác minh; DOI lấy từ chỉ mục thứ cấp, cần kiểm tra)* [Bản PDF](https://docta.ucm.es/bitstreams/af9f1582-8593-4e6d-94aa-9ce9ee288df6/download)
- **Liên quan:** bài báo cổ điển gần nhất với đề tài. Phát biểu đúng hạn chế F: khi cỏ dày, cỏ và cây gộp thành một mảng nên trọng tâm và đặc trưng dải bị xác định sai. Dùng tri thức trước về hình học hàng và hồi quy tuyến tính.
- **Kế thừa:** cách đặt vấn đề, B1 theo hướng dải + trọng tâm + hồi quy.
- **Khác biệt:** P dùng tính lặp đều của hàng trong miền tần số thay vì tri thức trước về vị trí dải.

**[2]** R. de Silva, G. Cielniak, G. Wang, and J. Gao, "Deep learning-based crop row detection for infield navigation of agri-robots," *Journal of Field Robotics*, 2023, doi: 10.1002/rob.22238. *(đã xác minh; truy cập mở CC BY-NC)* [arXiv:2209.04278](https://arxiv.org/abs/2209.04278)
- **Liên quan:** bài báo gốc của CRDLD. Mô tả thiết bị thu (RealSense D435i trên Husky) và các điều kiện ruộng. Pipeline của tác giả: U-Net phân đoạn hàng, rồi Hough khớp đường.
- **Kế thừa:** dataset, nhãn polyline, danh mục điều kiện ruộng để đối chiếu phân tầng.
- **Khác biệt:** thay U-Net bằng bộ lọc tần số cổ điển giải thích được bằng cơ chế. Dùng U-Net của họ (nếu có) chỉ làm mốc tham khảo, không phải thành phần xử lý C.

**[3]** R. de Silva, G. Cielniak, and J. Gao, "Towards agricultural autonomy: Crop row detection under varying field conditions using deep learning," arXiv:2109.08247, 2021. *(tên và mã arXiv đã xác minh; danh sách tác giả cần kiểm tra)* [arXiv](https://arxiv.org/abs/2109.08247)
- **Liên quan:** bản dataset trước (2.000 ảnh tăng cường từ 500 ảnh gốc). Báo **cỏ dày giữa hàng và hàng đứt đoạn là hai điều kiện khó nhất**. Đề xuất chỉ số kết hợp sai số góc và vị trí.
- **Kế thừa:** chỉ số kết hợp để báo cáo so được với tài liệu. Bằng chứng độc lập rằng C là thách thức thật.

**[4]** I. Vidović, R. Cupec, and Ž. Hocenski, "Crop row detection by global energy minimization," *Pattern Recognition*, vol. 55, pp. 68–86, 2016, doi: 10.1016/j.patcog.2016.01.013. *(đã xác minh)*
- **Liên quan:** ba bước: phát hiện thực vật, **phát hiện mẫu lặp đều**, tìm mô hình hàng tối ưu bằng quy hoạch động. So sánh với hai phương pháp dựa Hough và một phương pháp hồi quy tuyến tính.
- **Kế thừa:** ý tưởng khai thác tính lặp đều của hàng. Đây là tiền lệ phải trích dẫn khi trình bày P.
- **Khác biệt:** P lọc thông dải trong miền Fourier trên ảnh nhìn từ trên xuống, kết hợp Radon để tìm góc, và có suy dẫn tỷ lệ tín hiệu/nhiễu cùng điểm gãy theo `r`.

**[5]** D. M. Woebbecke, G. E. Meyer, K. Von Bargen, and D. A. Mortensen, "Color indices for weed identification under various soil, residue, and lighting conditions," *Transactions of the ASAE*, vol. 38, no. 1, pp. 259–269, 1995. *(tên, tập, số, trang đã xác minh; danh sách tác giả cần kiểm tra)*
- **Liên quan:** nguồn gốc chỉ số ExG = 2G − R − B. Cho thấy chỉ số này tách tốt thực vật khỏi đất, dưới cả nắng lẫn bóng.
- **Vai trò:** bước đầu của B0 và P. Đồng thời giải thích vì sao chỉ số màu **không** tách được cỏ khỏi cây (cả hai đều là thực vật xanh).

**[6]** N. Otsu, "A threshold selection method from gray-level histograms," *IEEE Transactions on Systems, Man, and Cybernetics*, vol. 9, no. 1, pp. 62–66, 1979, doi: 10.1109/TSMC.1979.4310076. *(cần kiểm tra)* Dùng cho cả hai đề tài.

**[7]** R. O. Duda and P. E. Hart, "Use of the Hough transformation to detect lines and curves in pictures," *Communications of the ACM*, vol. 15, no. 1, pp. 11–15, 1972, doi: 10.1145/361237.361242. *(cần kiểm tra)* Nền tảng của B0 (Ch.3).

### Đề tài 2

**[8]** N. Häni, P. Roy, and V. Isler, "MinneApple: A benchmark dataset for apple detection and segmentation," *IEEE Robotics and Automation Letters*, 2020, doi: 10.1109/LRA.2020.2965061. *(DOI đã xác minh qua trang arXiv; tập, số, trang cần kiểm tra trên IEEE Xplore)* [arXiv:1909.06441](https://arxiv.org/abs/1909.06441)
- **Liên quan:** bài báo gốc của dataset. Chứa toàn bộ thông tin ở mục 2.3: thiết bị, thời gian, cách trích khung, số ảnh, cách gán nhãn (hai người gán, người thứ ba phân xử), nhãn test bị ẩn.
- **Kế thừa:** dataset, mask từng quả để tính `k` và `s/r`.
- **Khác biệt:** baseline của tác giả là Faster/Mask R-CNN, U-Net, CNN đếm. Đề tài này dùng pipeline cổ điển và đánh giá theo tầng cụm thay vì AP trên cả ảnh.

**[9]** R. Linker, O. Cohen, and A. Naor, "Determination of the number of green apples in RGB images recorded in orchards," *Computers and Electronics in Agriculture*, vol. 81, pp. 45–57, 2012, doi: 10.1016/j.compag.2011.11.007. *(đã xác minh)*
- **Liên quan:** pipeline cổ điển đếm táo: chọn pixel theo màu và độ mịn, phát triển vùng hạt giống, tách đường viền thành cung, ghép cung với mô hình tròn. Tìm được trên 85% quả nhìn thấy, nhưng **nắng trực tiếp và bão hòa màu sinh nhiều dương tính giả**. Bản hội nghị nêu rằng phần lớn quả bị che một phần bởi quả khác và lá.
- **Kế thừa:** bằng chứng rằng che khuất là thách thức thật. Lý do thu hẹp sang táo đỏ và tách riêng ảnh nắng gắt.
- **Khác biệt:** P dùng hình dạng qua distance transform và watershed thay vì ghép cung đường viền.

**[10]** S. Bargoti and J. P. Underwood, "Image segmentation for fruit detection and yield estimation in apple orchards," *Journal of Field Robotics*, 2017. *(nội dung đã xác minh qua bản arXiv; tập và trang cần kiểm tra)* [arXiv:1610.08120](https://arxiv.org/abs/1610.08120)
- **Liên quan:** phân đoạn pixel quả bằng MLP/CNN, rồi so sánh **watershed** và **Hough tròn** để tách và đếm quả. Watershed cho kết quả tốt nhất (F1 phát hiện 0,858; tương quan số đếm r² = 0,826 khi kết hợp CNN + watershed).
- **Kế thừa:** lựa chọn watershed làm lõi của P và Hough tròn làm B2. Đây là tiền lệ trực tiếp phải trích dẫn.
- **Khác biệt:** thay bản đồ xác suất từ mạng nơ-ron bằng mask màu cổ điển; `h` thích nghi theo bán kính trong ảnh; suy dẫn và kiểm chứng ngưỡng tách `s/r`.

**[11]** L. Vincent and P. Soille, "Watersheds in digital spaces: An efficient algorithm based on immersion simulations," *IEEE Transactions on Pattern Analysis and Machine Intelligence*, vol. 13, no. 6, pp. 583–598, 1991, doi: 10.1109/34.87344. *(cần kiểm tra)* Thuật toán watershed dùng trong P (Ch.4).

**[12]** J. B. T. M. Roerdink and A. Meijster, "The watershed transform: Definitions, algorithms and parallelization strategies," *Fundamenta Informaticae*, vol. 41, no. 1–2, pp. 187–228, 2000. *(cần kiểm tra; đây là tài liệu watershed mà [10] trích dẫn)*

**[13]** T. J. Atherton and D. J. Kerbyson, "Size invariant circle detection," *Image and Vision Computing*, vol. 17, no. 11, pp. 795–803, 1999. *(cần kiểm tra; đây là tài liệu Hough tròn mà [10] trích dẫn)* Nền tảng của B2.

**[14]** P. Soille, *Morphological Image Analysis: Principles and Applications*, 2nd ed. Berlin, Germany: Springer, 2003. *(cần kiểm tra)* Định nghĩa h-maxima và tái dựng hình thái học dùng để tạo marker trong P.

### Nguồn dữ liệu và trang tham khảo

- CRDLD: <https://github.com/JunfengGaolab/CropRowDetection>
- MinneApple, mã nguồn và đánh giá: <https://github.com/nicolaihaeni/MinneApple>
- MinneApple, dữ liệu: <https://conservancy.umn.edu/handle/11299/206575>
- MinneApple, máy chủ CodaLab: [phát hiện](https://competitions.codalab.org/competitions/21718), [phân đoạn](https://competitions.codalab.org/competitions/21694), [đếm](https://competitions.codalab.org/competitions/21719)
