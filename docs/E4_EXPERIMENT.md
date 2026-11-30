# Thí Nghiệm E4: Kiểm Thử Chịu Tải Bóng Đổ Nhân Tạo & Tìm Điểm Gãy (Stress-Test)

## 1. Mục tiêu & Thiết lập Thí nghiệm

Thí nghiệm **E4** nhằm đánh giá giới hạn chịu đựng của phương pháp đề xuất **P** (cấu hình đã chốt sau E2: `texture_segment` với chuẩn hóa chiếu sáng `median_k = 15`, cửa sổ kết cấu `win = 31`, `rel_thr = 2`, `fixed_thr = 0.05`) khi cường độ bóng đổ tăng dần từ mức đối chứng không bóng nhân tạo đến bóng cực đậm.

### 1.1. Thiết kế kiểm soát biến số (Controlled Stress-Test)
* **Tập dữ liệu:** $N = 213$ ảnh có ổ gà thuộc tập đánh giá độc lập **EVAL**.
* **Cố định hình thái vùng bóng:** Sử dụng hàm `synthetic_shadow(lane_mask, seed, cover=0.35, blob_sigma=40.0, edge_sigma=2.0)` với `seed` băm cố định theo từng `sample_id`. Mỗi ảnh chỉ sinh **duy nhất một hình dạng và vị trí bóng** xuyên suốt các mức thử nghiệm để loại bỏ nhiễu ngẫu nhiên.
* **Dải cường độ chiếu sáng ($k$):** Áp dụng mô hình nhân $I'(x) = I(x) \cdot L(x)$ qua hàm `apply_shadow(image, soft_mask, k)` với:
  $$k \in \{1.0 \text{ (đối chứng)}, \; 0.8, \; 0.6, \; 0.4, \; 0.2\}$$
  ($k$ càng nhỏ tương ứng bóng đổ càng tối và độ tương phản chiếu sáng tại biên bóng càng gắt).

---

## 2. Tiêu chí Xác định Điểm Gãy (Khóa trước khi chạy thực nghiệm)

Để đảm bảo tính khách quan khoa học, điểm gãy chính thức ($k^*$) của phương pháp **P** được định nghĩa là mức $k$ đầu tiên (theo chiều giảm $0.8 \rightarrow 0.2$) vi phạm ít nhất một trong các ngưỡng suy giảm tương đối so với mốc đối chứng $k = 1.0$:

| Mã tiêu chí | Chỉ số theo dõi | Ngưỡng kích hoạt điểm gãy | Ý nghĩa vật lý & thuật toán |
| :--- | :--- | :--- | :--- |
| **C1** | `Macro-F1` | Giảm $\ge 25\%$ so với $k = 1.0$ | Chất lượng phân đoạn tổng thể suy sụp rõ rệt. |
| **C2** | `Macro-IoU` | Giảm $\ge 25\%$ so với $k = 1.0$ | Mức độ trùng khớp hình học vùng ổ gà bị phá vỡ. |
| **C3** | `Micro Shadow FP Rate` | Vượt quá $5.0\%$ diện tích vùng bóng | Bóng đổ bắt đầu gây bùng phát báo nhầm diện rộng (lỗi FP). |
| **C4** | `Macro-Recall` | Giảm $\ge 30\%$ so với $k = 1.0$ | Ổ gà bị nhấn chìm vào vùng tối sâu, mất đặc trưng kết cấu. |

---

## 3. Kết quả Thực nghiệm theo Mức Bóng

Bảng dưới đây tổng hợp số lượng ảnh và các chỉ số đánh giá của cấu hình **P (E2)** trên toàn bộ **213 ảnh EVAL** qua 5 mức chiếu sáng:

| Hệ số $k$ | Số ảnh (`n_images`) | Macro Precision | Macro Recall | Macro F1 | Macro IoU | Micro Shadow FP Rate | Biến thiên F1 so với $k=1.0$ | Trạng thái |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| **1.0** *(Đối chứng)* | 213 | 0.1576 | 0.7321 | 0.1972 | 0.1239 | 4.18% | $0.00\%$ | Mốc chuẩn |
| **0.8** *(Bóng nhẹ)* | 213 | 0.1597 | 0.7332 | 0.2001 | 0.1260 | 4.18% | $+1.45\%$ | **Ổn định** |
| **0.6** *(Bóng vừa)* | 213 | 0.1457 | 0.7345 | 0.1877 | 0.1159 | 4.38% | $-4.84\%$ | **Ổn định** |
| **0.4** *(Bóng đậm)* | 213 | 0.1193 | 0.7316 | 0.1619 | 0.0965 | 4.83% | $-17.91\%$ | Bắt đầu suy giảm Precision |
| **0.2** *(Bóng cực đậm)* | 213 | 0.0904 | 0.7210 | 0.1297 | 0.0748 | **6.03%** | **$-34.24\%$** | **ĐIỂM GÃY ($k^* = 0.2$)** |

### Nhận xét định lượng từ đường cong chịu tải:
1. **Vùng kháng bóng vững chắc ($k = 1.0 \rightarrow 0.6$):** Khi độ sáng trong vùng bóng giảm tới $40\%$ ($k = 0.6$), `Macro-Recall` hoàn toàn không suy giảm ($0.7321 \rightarrow 0.7345$), `Macro-F1` chỉ biến động nhẹ $-4.84\%$ và `Micro Shadow FP Rate` được kìm hãm quanh mức $4.18\% - 4.38\%$. Điều này chứng minh bộ lọc chuẩn hóa chiếu sáng `median` ($15 \times 15$) triệt tiêu hiệu quả sự suy giảm cường độ sáng biến thiên chậm của bóng đổ.
2. **Ngưỡng chuyển tiếp ($k = 0.4$):** `Macro-Recall` vẫn giữ vững ở mức $0.7316$, nhưng `Macro-Precision` bắt đầu giảm $24.3\%$ (từ $0.1576$ xuống $0.1193$) do nhiễu biên bóng bắt đầu xuất hiện trong bản đồ kết cấu cục bộ.
3. **Điểm gãy chính thức ($k^* = 0.2$):** Tại $k = 0.2$, hệ thống vi phạm đồng thời hai tiêu chí **C1** (`Macro-F1` giảm $34.24\% \ge 25\%$), **C2** (`Macro-IoU` giảm $39.63\% \ge 25\%$) và **C3** (`Micro Shadow FP Rate` tăng vọt lên $6.03\% > 5.0\%$).

---

## 4. Đối chiếu Thực nghiệm với Dự đoán Điểm Gãy tại `TOPIC.md §9.3`

| # | Dự đoán trong `TOPIC.md §9.3` | Cơ chế lý thuyết đã dự đoán | Bằng chứng thực nghiệm từ E4 | Kết luận đối chiếu |
| :---: | :--- | :--- | :--- | :--- |
| **1** | **Mép bóng sắc** (`edge_sigma` nhỏ) | Chiếu sáng biến thiên đột ngột tại ranh giới bóng vi phạm giả định *"chiếu sáng biến thiên chậm"*, tạo ra dải báo nhầm (FP) chạy dọc biên bóng với bề rộng tỉ lệ với kích thước bộ lọc. | Với `edge_sigma = 2.0`, khi $k$ giảm xuống $0.4$ và $0.2$, bước nhảy cường độ tại biên bóng trở nên quá lớn khiến bộ lọc `median_k = 15` không làm phẳng kịp. Kết quả là `Macro-Precision` sụt giảm mạnh ($0.1576 \rightarrow 0.0904$) và `Shadow FP Rate` vượt $6.03\%$, quan sát rõ các viền FP đỏ chạy dọc ranh giới bóng trong thư mục `breakpoint_visuals/`. | **Khớp hoàn toàn với dự đoán.** Lỗi ở $k$ thấp chủ yếu đến từ sự bùng phát FP tại mép bóng sắc (làm tụt Precision) thay vì mất dấu ổ gà. |
| **2** | **Bóng lá lốm đốm cỡ ổ gà** (`blob_sigma` nhỏ) | Khi kích thước đốm bóng tương đương kích thước ổ gà, thành phần chiếu sáng và thành phần phản xạ bề mặt trùng thang tần số không gian nên bộ lọc không tách được. | Trong lượt chạy chuẩn với `blob_sigma = 40.0` (mảng bóng lớn hơn nhiều so với ổ gà), bộ lọc `median_k = 15` tách bạch tốt hai thang tần số nên giữ vững `Macro-F1` qua $k = 0.8$ ($0.2001$) và $k = 0.6$ ($0.1877$). | **Phù hợp cơ chế tần số.** Xác nhận rằng khi quy mô mảng bóng lớn hơn cửa sổ lọc, giả định tách tần số hoạt động đúng như thiết kế. |
| **3** | **Bóng quá đậm** ($k$ tiến về $0$) | Khi cường độ sáng trong bóng tiệm cận mức đen, biên độ biến thiên độ xám của kết cấu bề mặt bị nén chặt và bị nhiễu cảm biến lấn át, làm mất khả năng phân biệt ổ gà. | Tại $k = 0.2$, `Macro-Recall` bắt đầu có dấu hiệu đi xuống ($0.7345 \rightarrow 0.7210$) do độ tương phản kết cấu trong lõi bóng bị nén lại gần mức $0$. Tuy nhiên, nhờ chuẩn hóa tương đối (`rel_thr`), mức giảm Recall ($-1.5\%$) nhẹ hơn nhiều so với mức giảm Precision ($-42.6\%$). | **Đúng xu hướng nhưng thứ yếu hơn cơ chế #1.** Phương pháp P kháng suy giảm Recall tốt hơn dự kiến; nguyên nhân gãy chính ở $k = 0.2$ là bùng phát FP tại biên bóng. |

---

## 5. Tài nguyên Đầu ra Lưu trữ tại `experiments/outputs/e4/`

* `breakpoint_criteria.json`: Định nghĩa tiêu chí điểm gãy đã khóa trước khi chạy thí nghiệm.
* `e4_summary_by_k.csv`: Bảng tổng hợp số lượng ảnh và toàn bộ chỉ số đánh giá theo từng mốc $k \in \{1.0, 0.8, 0.6, 0.4, 0.2\}$.
* `e4_per_image_metrics.csv`: Kết quả chi tiết trên từng mẫu ảnh EVAL kèm `seed` cố định để tái lập.
* `e4_breakpoint_evaluation.csv`: Bảng chấm điểm đạt/vi phạm từng tiêu chí tại mỗi mức $k$.
* `e4_stress_curve.png`: Biểu đồ đường cong suy giảm chỉ số phân đoạn, tỉ lệ báo nhầm trong bóng và cường độ sáng theo $k$.
* `breakpoint_visuals/`: Bộ ảnh trực quan đối chiếu từng trường hợp tiêu biểu giữa mốc đối chứng ($k = 1.0$) và điểm gãy ($k^* = 0.2$).