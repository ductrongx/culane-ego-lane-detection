# Homophopic Filtering

## Biến đổi
Biến đổi từ phép nhân $I = R \times L$
- $R$: dùng để thể hiện tính chất của chất liệu vật thể muốn quan sát
- $L$: Thể hiện điều kiện của môi trường

> [!quote] Mục đích
> Tách các thành phần ở trên để có thể tách ra hoàn toàn các thành phần để có thể biến đổi giữ hai thành phần môi trường và vật thể có thể giúp cho quá trình processing có thể tối ưu đc các biến đổi của môi trường và vật thể

Sau khi biến đổi các thành phần thành các thành phần như $\ln{I} = \ln{R} + \ln{L}$ 
Chuyển đổi sang thành dạng Fourier để có thể biến dổi các thành phàn trên sau khi biến đổi thì có các thành phần sau
1. Biến đổi thành dạng Fourier
$$
FT(u, v) = FT_r(u, v) + FT_l(u, v)
$$
2. Thêm $H(u, v)$ để biến đổi các tần số thấp và cao 
$$
S(u, v) = H(u, v) F_r(u, v) + H(u, v) F_l(u, v)
$$

sau khi biến đổi các thành phần trên biến đổi thành thì mình inverse lại các thành phần trên thành
dạng ban đầu gồm các thành phàn
$$
s(x, y) = IFT\{H(u, v) F_r(u, v)\} + IFT\{H(u, v) F_l(u, v)\}
$$
sau đấy thành dạng expotinal để quay lại giá trị ban đầu
$$
e^{s(x, y)} = e^{IFT\{H(u, v) F_r(u, v)\} + IFT\{H(u, v) F_s(u, v)\}} = e^{s_r(x, y) + s_l(x, y)}
$$
=> 
$$
g(x, y) = g_l(x, y) \times g_r(x, y)
$$

## $H(u, v)$ ảnh hưởng đến cách biến đổi tần số


$$
H(u,v) = \gamma_L + (\gamma_H - \gamma_L)\left(1 - e^{-D^2(u,v) / 2D_0^2}\right)
$$

- $D(u,v)$: khoảng cách tới tâm phổ (độ lớn của tần số)
- $D_0$: ranh giới giữa tần số thấp và tần số cao
- $\gamma_L < 1$: nén tần số thấp (chủ yếu là $L$), làm bóng nhạt đi
- $\gamma_H > 1$: tăng tần số cao (chủ yếu là $R$), làm kết cấu mặt đường nổi hơn

Hạn chế: biên bóng sắc (cột điện) cũng là tần số cao nên không bị loại hoàn toàn.


$H(u, v)$ có thể viết lại thành "hằng số trừ Gaussian":

$$H = \gamma_H - (\gamma_H - \gamma_L)\, e^{-D^2 / 2D_0^2}$$

Biến đổi ngược về miền không gian:

$$g = \gamma_H f - (\gamma_H - \gamma_L)\,(G_\sigma * f), \quad f = \ln I, \quad \sigma = \frac{M}{2\pi D_0} \approx 3.3 \text{ px } (M = 512,\ D_0 = 25)$$

### Chú thích kí hiệu

| Kí hiệu    | Ý nghĩa                                           |
| ---------- | ------------------------------------------------- |
| $f$        | Ảnh sau khi lấy log, $f = \ln I$                  |
| $g$        | Ảnh sau khi lọc (vẫn ở miền log)                  |
| $H$        | Bộ lọc trong miền tần số, viết đầy đủ là $H(u,v)$ |
| $u, v$     | Toạ độ tần số, gốc ở tâm phổ                      |
| $D$        | Khoảng cách tới tâm phổ, $D = \sqrt{u^2 + v^2}$   |
| $D_0$      | Mốc chuyển giữa tần số thấp và cao                |
| $\gamma_L$ | Hệ số nhân ở tần số thấp (nén bóng)               |
| $\gamma_H$ | Hệ số nhân ở tần số cao (tăng chi tiết)           |
| $G_\sigma$ | Nhân Gaussian có tổng bằng 1 (làm mờ)             |
| $M$        | Kích thước một cạnh ảnh sau khi pad               |
| px         | Đơn vị pixel                                      |

# Đo độ nhám bằng Độ lệch chuẩn cục bộ (Local Standard Deviation - $\sigma_W$)


> [!quote] Bản chất
> 
> Là thước đo kết cấu thống kê bậc nhất, tính độ phân tán mức xám trong cửa sổ trượt $W$ kích thước $w \times w$: 
> $$\sigma_W(x,y) = \sqrt{\mathbb{E}_W[I^2] - \mu_W^2}$$


- **Tốc độ:** Tính được trong thời gian $O(1)$ mỗi pixel (không phụ thuộc kích thước cửa sổ $w$) nhờ bộ lọc hộp (box filter) hoặc ảnh tích phân (integral image).
- **Ý nghĩa vật lý:** Mặt đường nhựa nguyên vẹn đã qua mài mòn có kết cấu đồng nhất ($\sigma_W$ thấp); lòng ổ gà bị bong tróc cốt liệu, lởm chởm và có gờ sâu nên độ biến thiên cường độ cao ($\sigma_W$ cao).
- **Chọn kích thước cửa sổ $w$:** $w$ cần lớn hơn kích thước hạt đá/cốt liệu (để không bắt nhầm mặt đường thường thành nhám) nhưng nhỏ hơn chiều rộng ổ gà tối thiểu (để không làm mờ biên và mất ổ gà nhỏ).

> [!NOTE] Hạn chế của $\sigma_W$
> Theo mô hình ảnh $I = R \cdot L$ (Phản xạ $\times$ Chiếu sáng), trong vùng bóng đổ ($L$ giảm $k$ lần), $\sigma_W(I)$ cũng bị giảm $k$ lần $\rightarrow$ ổ gà nằm trong bóng tối bị nhận nhầm là "mịn" (False Negative - FN).
    
- **Khắc phục bằng miền Log & Hệ số biến thiên (CV):**
    - Trong miền log ($\ln I = \ln R + \ln L$), nếu ánh sáng $L$ biến thiên chậm thì $\sigma_W(\ln I) \approx \sigma_W(\ln R)$ (bất biến với độ sáng). Bộ lọc thông cao **Homomorphic** giúp triệt tiêu thành phần $\ln L$ biến thiên chậm này trước khi tính $\sigma_W$.
- **2 điểm gãy (Break points) cần lưu ý:**
    1. _Biên bóng đổ sắc nét:_ Lọc Homomorphic chỉ khử được ánh sáng biến thiên mượt, còn rìa bóng đổ gắt tạo ra bước nhảy bậc thang làm $\sigma_W$ tăng vọt thành một dải nhiễu dọc theo viền bóng (FP).
    2. _Nhiễu cảm biến trong bóng quá tối:_ Khi cường độ sáng $I$ tụt xuống dưới ngưỡng sàn nhiễu $I^*$, nhiễu đọc/lượng tử hóa bị khuếch đại trong miền log, khiến nền đường tối trông như bị nhám (FP).
# Hậu xử lý (Otsu $\rightarrow$ Hình thái học $\rightarrow$ Lọc hình dạng)

> [!quote] Otsu 
> Tự động tìm ngưỡng tách nền mịn và vùng nhám (cần thêm điều kiện kiểm tra độ tách biệt giữa hai lớp để tránh sinh lỗi giả trên ảnh không có ổ gà). 
- **Toán tử hình thái học (Morphology):** Thực hiện **Opening** trước để xóa nhiễu hạt và các dải mảnh (vết nứt, viền bóng đổ), sau đó dùng **Closing** để lấp đầy các lỗ hổng bên trong vùng ổ gà.
- **Connected Components & Lọc hình dạng:** Loại bỏ các vùng không phải ổ gà (như vết nứt kéo dài, vạch sơn, nắp cống) dựa trên diện tích tối thiểu, độ đặc (solidity) và độ thuôn dài (elongation).

Chọn ngưỡng $t$ sao cho phương sai **giữa hai lớp** (mịn / nhám) lớn nhất:

$$\sigma_B^2(t) = \omega_0\,\omega_1\,(\mu_0-\mu_1)^2, \qquad t^* = \arg\max_t \sigma_B^2(t)$$

$\omega_i$, $\mu_i$: tỉ lệ pixel và trung bình của lớp $i$.

**Độ tách biệt:** $\eta = \sigma_B^2(t^*) / \sigma_T^2 \in [0,1]$, với $\sigma_T^2$ là phương sai toàn ảnh.

Otsu **luôn** trả về một ngưỡng, kể cả khi không có ổ gà. Dữ liệu một đỉnh dạng Gauss vẫn có $\eta = 2/\pi \approx 0.64$, nên mốc $\eta$ phải được hiệu chỉnh trên ảnh không có ổ gà. Otsu cũng dễ lệch khi một lớp chiếm quá ít pixel.

## Hình thái học (Matheron, Serra)
Với mặt nạ $A$ và phần tử cấu trúc $B$ (ô vuông):

- **Opening** $A \circ B = (A \ominus B) \oplus B$: hợp của mọi vị trí $B$ nằm lọt trong $A$, nên vùng không chứa nổi $B$ bị xoá.
- **Closing** $A \bullet B = (A \oplus B) \ominus B$: lấp khe và lỗ nhỏ mà $B$ không lọt vào được.

Chọn cỡ $B$: **bề rộng dải cần xoá < cỡ $B$ < ổ gà nhỏ nhất cần giữ**.

## Thành phần liên thông và đặc trưng hình dạng
Gom pixel 8-liên thông thành từng vùng, rồi đo:

| Đặc trưng | Công thức | Loại được |
|---|---|---|
| Diện tích | $A$ = số pixel | Đốm nhiễu nhỏ |
| Solidity | $A / A_{\text{bao lồi}}$ | Vùng lõm, phân nhánh (vết nứt) |
| Elongation | $\sqrt{\lambda_1/\lambda_2}$ | Dải dài (biên cột, vạch sơn) |

$\lambda_1 \ge \lambda_2$: trị riêng của ma trận hiệp phương sai toạ độ pixel (moment bậc hai). Hình tròn cho giá trị 1, hình chữ nhật $a \times b$ ($a \ge b$) cho $a/b$.

**Hạn chế:** lý thuyết định nghĩa các đặc trưng, không cho sẵn giá trị ngưỡng. Nắp cống tròn cần thêm đặc trưng khác (kết cấu, màu) hoặc mô hình học.


