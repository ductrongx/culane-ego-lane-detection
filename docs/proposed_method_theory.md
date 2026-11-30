# Ngưỡng thích nghi cục bộ (B2 — `adaptive_local`)

> [!quote] Bản chất
> So mỗi pixel với **trung bình vùng quanh nó** thay vì một ngưỡng chung cho cả ảnh. Thuộc họ ngưỡng cục bộ kinh điển: Niblack ($t = \mu_W + k\sigma_W$), Sauvola ($t = \mu_W(1 + k(\sigma_W/R - 1))$), Bradley & Roth (trung bình cục bộ qua ảnh tích phân). B2 tương đương `cv2.adaptiveThreshold(..., ADAPTIVE_THRESH_MEAN_C)` nhưng chỉ tính trung bình trên mặt đường.

## Công thức

**(1) Trung bình cục bộ có mặt nạ** (tích chập chuẩn hoá):
$$
\mu_W(x) = \frac{\sum_{y \in W(x)} I(y)\,M(y)}{\sum_{y \in W(x)} M(y)} = \frac{\text{box}(I \cdot M)}{\text{box}(M)}
$$

**(2) Luật quyết định:**
$$
\text{ổ gà}(x) \iff I(x) < \mu_W(x) - c
$$

| Kí hiệu | Ý nghĩa | Giá trị trong code |
| --- | --- | --- |
| $W(x)$ | Cửa sổ $b \times b$ quanh pixel $x$ | $b = 75$ |
| $M$ | Mặt nạ mặt đường (1 = mặt đường) | `lane_mask` |
| $c$ | Độ lệch tối thiểu (offset, hằng số cộng) | $c = 5$ mức xám |

- **Tốc độ:** $O(1)$ mỗi pixel nhờ box filter, không phụ thuộc $b$.
- Chia cho $\text{box}(M)$ để pixel ngoài mặt đường (lề, cỏ) không kéo lệch $\mu_W$ ở mép làn.

## Cơ chế theo mô hình $I = R \cdot L$

Giả sử chiếu sáng $L$ gần như hằng số trong $W$, khi đó $\mu_W(I) = L\,\mu_W(R)$ và:
$$
I < \mu_W(I) - c \iff R < \mu_W(R) - \frac{c}{L}
$$

- **Vì sao thắng Otsu:** độ sáng chung $L$ được chuẩn hoá theo từng vùng → chịu được chiếu sáng biến thiên **chậm** (nắng nghiêng, gần sáng xa tối), và không bị ép chia đôi histogram.

## So sánh B2 với Otsu (B0) trên cơ sở lý thuyết

| Baseline | Ngưỡng tính từ đâu? | Bao nhiêu ngưỡng? |
| --- | --- | --- |
| B0 Otsu | histogram cả ảnh | 1 cho cả ảnh |
| B1 Otsu + kiểm tra 2 đỉnh | histogram cả ảnh (+ được từ chối) | 1 hoặc không có |
| **B2 Cục bộ ⭐** | **trung bình ô 75×75** | **1 cho MỖI pixel** |
| B3 Trung vị | $0.9 \times$ trung vị mặt đường | 1 cho cả ảnh |

### Khác biệt 1 — Phạm vi ngưỡng: hằng số $t$ vs hàm $t(x)$
$$
\text{Otsu: } I(x) \le t^* \qquad\qquad \text{B2: } I(x) < t(x) = \mu_W(x) - c
$$
Otsu dùng **một số** cho cả ảnh; B2 dùng **một bản đồ ngưỡng** thay đổi theo vị trí.

### Khác biệt 2 — Giả định chiếu sáng (mô hình $I = R \cdot L$)
Viết luật quyết định theo phản xạ $R$:
$$
\text{Otsu: } R(x) \le \frac{t^*}{L(x)} \qquad\qquad \text{B2: } R(x) < \mu_W(R) - \frac{c}{L(x)}
$$
- **Otsu:** ngưỡng trên $R$ là $t^*/L(x)$ — đổi theo chiếu sáng. Trong bóng $L$ nhỏ → ngưỡng trên $R$ rất lớn → **cả vùng bóng** thỏa điều kiện → tô hết. Otsu đúng chỉ khi $L$ **hằng số trên toàn ảnh**.
- **B2:** phần chính $\mu_W(R)$ không phụ thuộc $L$; chỉ còn số hạng nhỏ $c/L$. B2 cần $L$ hằng số **chỉ trong ô $W$** — giả định yếu hơn nhiều.

### Khác biệt 3 — Hàm mục tiêu và lỗi ép chia đôi
- **Otsu** tối ưu $t^* = \arg\max_t\ \omega_0\omega_1(\mu_0 - \mu_1)^2$. Thừa số $\omega_0\omega_1 = \omega_0(1-\omega_0)$ lớn nhất tại $\omega_0 = 0.5$ → thiên vị chia đôi. Histogram 1 đỉnh Gauss (đường lành) cho $t^* = \mu$ → **tô 50% mặt đường** dù không có ổ gà.
- **B2** không tối ưu gì. Trên đường lành đồng nhất, $I(x) \approx \mu_W(x)$ nên $I < \mu_W - c$ **không thỏa** → mặt nạ gần rỗng. Không có cơ chế ép chia đôi.

### Khác biệt 4 — Mất cân bằng lớp (ổ gà ≈ 1.5% mặt đường)
- **Otsu:** lớp ổ gà quá nhỏ ($\omega_0 \approx 0.015$ → $\omega_0\omega_1 \approx 0.015$ so với $0.25$ khi chia đôi) → không thắng được nghiệm chia đôi.
- **B2:** chỉ cần ổ gà nhỏ hơn ô. Nếu ổ gà chiếm tỉ lệ $\rho$ diện tích ô và tối hơn đường $\Delta$ mức xám thì
$$
\mu_W = I_{\text{đường}} - \rho\,\Delta
$$
pixel ổ gà bị tô khi $\Delta - \rho\Delta > c \iff \Delta(1-\rho) > c$. Tỉ lệ toàn ảnh không quan trọng, chỉ cần $\rho$ nhỏ (ổ gà nhỏ hơn ô).

### Khác biệt 5 — Thông tin sử dụng
- **Otsu:** chỉ histogram → **bỏ vị trí** (pixel tối giữa vùng phẳng hay giữa vùng lởm chởm đều như nhau).
- **B2:** dùng **lân cận không gian** $W(x)$ → biết pixel "tối so với xung quanh".

### Khác biệt 6 — Tham số và chi phí
| | Otsu (B0) | B2 |
| --- | --- | --- |
| Tham số | Không có (tự động) | $b$, $c$ — phải chọn trên DEV |
| Chi phí | $O(N + 256)$ | $O(N)$ nhờ box filter |

### Đối chiếu thực nghiệm (DEV `tier_1`, notebook 02 §6.1)
| | Precision | IoU | Sai số % hư hỏng |
| --- | --- | --- | --- |
| B0 Otsu | 0.04 (≈ tỉ lệ diện tích ổ gà → ngang đoán ngẫu nhiên) | 0.04 | ~49 |
| B2 | **0.23** | **0.10** | **2.8** |

Khớp Khác biệt 3: B0 tô ~nửa mặt đường; B2 không bị ép chia đôi.

## 3 điểm gãy

**Gãy 1 — Bỏ sót ổ gà trong bóng (FN).** Ngưỡng thật trên phản xạ là $c/L$. Trong bóng $L = k L_0$ nên ngưỡng phóng to $1/k$ lần ($k = 0.4$ → ổ gà phải tối hơn **2.5 lần** mới bị bắt). Nguyên nhân: $c$ là hằng số **cộng**, còn bóng tác động theo phép **nhân**.

**Gãy 2 — Dải báo nhầm dọc mép bóng (FP).** Xét mép bóng sắc, phía nắng sáng $I_n$, phía bóng sáng $I_s$. Pixel trong bóng cách mép $d$ có cửa sổ trùm một phần vùng nắng:
$$
\mu_W = I_s + (I_n - I_s)\left(\frac12 - \frac{d}{b}\right), \quad 0 \le d < \frac{b}{2}
$$
Pixel bị tô khi $\mu_W - I_s > c$:
$$
d < b\left(\frac12 - \frac{c}{I_n - I_s}\right) \approx \frac{b}{2} \quad \text{(bóng đậm)}
$$
→ một dải FP rộng gần $b/2$ phía trong bóng. Kiểm chứng số ($I_n = 150$, $k = 0.4$, $b = 75$, $c = 5$): công thức cho $d < 33.3$ px, mô phỏng 1 chiều cho dải 200 → 232 (33 px).

**Gãy 3 — Đốm bóng nhỏ hơn cửa sổ (FP).** Bóng lá lốm đốm cỡ ổ gà đúng là "tối hơn xung quanh" → bị tô y như ổ gà. Luật (2) chỉ dùng độ tối, không phân biệt được hai trường hợp.

# Ngưỡng cục bộ trong miền log (B2_log — đề xuất)

> [!quote] Ý tưởng
> Sửa **Gãy 1** bằng cách so sánh theo **tỉ lệ** thay vì hiệu: lấy $\ln$ trước rồi mới áp luật của B2.

## Công thức

$$
\text{ổ gà}(x) \iff \ln I(x) - \mu_W(\ln I)(x) < -c'
$$

tương đương $I(x) / \text{geomean}_W(I) < e^{-c'}$ (so với trung bình nhân cục bộ).

## Vì sao $L$ triệt tiêu

$\ln I = \ln R + \ln L$. Nếu $L$ hằng số trong $W$ thì $\mu_W(\ln L) = \ln L$, do đó:
$$
\ln I - \mu_W(\ln I) = \ln R - \mu_W(\ln R)
$$
→ luật quyết định **chỉ còn phụ thuộc phản xạ $R$**, không phụ thuộc độ đậm của bóng. Ổ gà trong bóng được xử lý giống ổ gà ngoài nắng (sửa Gãy 1).

## Giới hạn (dự đoán có thể kiểm chứng)

- **Gãy 2 vẫn còn.** Tại mép bóng, $\ln L$ nhảy bậc $-\ln k$; áp lại công thức dải mép với $I_n - I_s$ thay bằng $-\ln k$:
$$
d < b\left(\frac12 - \frac{c'}{-\ln k}\right) \approx \frac{b}{2}
$$
Mô phỏng ($k = 0.4$, $c' = 0.05$): dải 200 → 232, **y như B2**.
- **Gãy 3 vẫn còn:** đốm bóng nhỏ vẫn là "tối hơn xung quanh" về tỉ lệ.
- **Dự đoán thí nghiệm:** trên bóng nhân tạo $k \to 0.4$, recall trong bóng của B2_log cao hơn B2; FP dọc mép bóng gần như không đổi.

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

## Homomorphic là dạng tổng quát của B2_log

Chọn $\gamma_H = 1,\ \gamma_L = 0$ trong dạng không gian:
$$
g = \ln I - G_\sigma * \ln I
$$
Đây chính là đại lượng $\ln I - \mu_W(\ln I)$ của B2_log, chỉ khác nhân làm mờ (Gauss $G_\sigma$ thay cho box $W$). Vậy:

- **B2_log** = homomorphic ($\gamma_L = 0$) + ngưỡng trên $g$
- **P** = homomorphic + đo độ nhám $\sigma_W$ trên $g$ + ngưỡng

| Bước | Thêm gì | Sửa gì |
| --- | --- | --- |
| B0 Otsu | Ngưỡng toàn cục | (điểm xuất phát) |
| B2 | Ngưỡng theo trung bình cục bộ | Chiếu sáng không đều |
| B2_log | $\ln$ trước (≡ homomorphic $\gamma_L = 0$) | Ngưỡng phụ thuộc $L$ → bỏ sót trong bóng |
| P | Đo $\sigma_W$ thay vì độ lệch so với trung bình | Ổ gà sáng hơn đường, đốm bóng tối đều |
| P+ | Xử lý mép bóng | Dải FP rộng ≈ $b/2$ (B2, B2_log, P đều mắc) |

$\gamma_L > 0$ giữ lại một phần thành phần chiếu sáng; khi $\gamma_L = 0$, $\gamma_H > 1$ chỉ nhân cả $g$ lên một hằng số nên không đổi kết quả của luật ngưỡng (sau khi chỉnh $c'$ tương ứng), nhưng ảnh hưởng tới $\sigma_W$ ở bước P.

# P_row — toàn bộ pipeline (phương pháp đề xuất)

Code: `src/pothole_shadow/proposed/baseline.py` (`p_row`; bảng tra `PROPOSED`). Giao diện giống mọi baseline:
`p_row(image_rgb, lane_mask, return_steps=False)` → mặt nạ bool hoặc `SegResult`.

**Ý chính:** đổi câu hỏi từ "chỗ nào **tối**?" (B0–B3) sang "chỗ nào **nhám**?". Bóng làm tối nhưng không làm nhám thêm — nếu khử được chiếu sáng trước thì bóng "vô hình".

| Bước | Công thức | Tham số (đã chốt trên DEV) | Vì sao |
| --- | --- | --- | --- |
| ① Tiền xử lý | RGB → xám, Gauss $3 \times 3$ | `blur_ksize = 3` | bớt nhiễu cảm biến; mạnh hơn sẽ xoá kết cấu đá dăm |
| ② Khử chiếu sáng | $x = \ln(I+1) - \ln\big(\text{median}_k(I)+1\big)$ | $k = 15$ | $I = R \cdot L$ → $\ln$ đổi nhân thành cộng → trừ nền giữ viền xoá $\ln L$ |
| ③ Độ nhám | $\sigma_W = \sqrt{E_W[x^2] - E_W[x]^2}$, $E_W$ chỉ trên pixel mặt đường | $w = 31$ | phẳng → $\sigma_W$ nhỏ, lởm chởm → lớn |
| ④ Ngưỡng | $\sigma_W / \tilde m(y) > 2$ **VÀ** $\sigma_W > 0.05$ | `rel_thr = 2`, `fixed_thr = 0.05` | tương đối: chống phối cảnh; tuyệt đối: ảnh không ổ gà |
| ⑤ Hậu xử lý | mở $7$, đóng $7$ (elip), cắt theo làn, bỏ vùng $< 300$ px | dùng chung với B0–B3 | xoá đốm lẻ, lấp lỗ |

$\tilde m(y)$ ở bước ④: xem "Ước lượng $m(y)$ trong cài đặt" ở mục chuẩn hoá theo hàng.

## Vì sao bước ② dùng median mà không dùng Gauss / đồng hình
Single-Scale Retinex (Jobson và cs. 1997; phân tích lại: Petro, Sbert, Morel, *Multiscale Retinex*, IPOL 2014, https://doi.org/10.5201/ipol.2014.107) dùng nền Gauss: $R = \log I - \log(I * G_\sigma)$. Bước ② là SSR với nền **median**. Hai khác biệt:
- **Mép bóng sắc:** Gauss làm bậc thang chiếu sáng thành dốc → phần dư có gờ (halo) → $\sigma_W$ vọt dọc mép bóng (FP). Median giữ nguyên bậc thang lớn hơn $k/2$ → phần dư $\approx 0$ ở mép.
- **Vị trí log:** với Gauss, $\log(I * G) \ne (\log I) * G$ (trung bình cộng vs trung bình nhân). Với median hai cách **trùng nhau** vì median giao hoán với hàm đơn điệu: $\text{median}(\ln I) = \ln \text{median}(I)$.

Kiểm chứng (`experiments/p_row_ablation`, A-2, A-3; DEV + bóng nhân tạo $k = 0.4$):

| Bước ② | Độ giữ F1 soft / sharp | % đường trong bóng tô nhầm soft / sharp |
| --- | --- | --- |
| Đồng hình ($\gamma_L$ 0.5, $\gamma_H$ 1.5, $\sigma$ 30) | .18 / .16 | 12.9 / 12.7 |
| SSR Gauss thuần ($\gamma$ 0 / 1, $\sigma$ 30) | .16 / .13 | 11.7 / 12.0 |
| SSR Gauss thuần ($\sigma$ 4.3 = 15/$\sqrt{12}$, cùng thang median 15) | .56 / .15 | 2.6 / 11.1 |
| **Median 15 (P_row)** | **.92 / .53** | **1.2 / 3.0** |

→ $\gamma$ gần như không đóng góp; thang $\sigma$ nhỏ giúp với bóng mềm; **chính median** tạo khác biệt ở mép bóng sắc.

## Bước nào "chịu lực" (ablation A-1, DEV)
| Bỏ bước | F1 không bóng | Độ giữ F1 bóng sharp |
| --- | --- | --- |
| (đầy đủ) | **.363** | **.53** |
| ② $\ln$ + median | .309 | .03 |
| ④ vế theo hàng | .228 | .71 (nhưng tô nhầm trong bóng 9.9%) |
| ④ vế $\sigma_W > 0.05$ | .344 | .53 (ảnh không ổ gà để trống: 5.5% → 0%) |
| ⑤ hậu xử lý | .359 | .53 |
| B2 (baseline chính) | .181 | .38 |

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
    - P_row thay Homomorphic bằng **trừ nền median** ($x = \ln I - \text{median}_{15}(\ln I)$) để xử lý điểm gãy 1 bên dưới — xem "Vì sao bước ② dùng median" (A-3).
- **2 điểm gãy (Break points) cần lưu ý:**
    1. _Biên bóng đổ sắc nét:_ Lọc Homomorphic chỉ khử được ánh sáng biến thiên mượt, còn rìa bóng đổ gắt tạo ra bước nhảy bậc thang làm $\sigma_W$ tăng vọt thành một dải nhiễu dọc theo viền bóng (FP).
    2. _Nhiễu cảm biến trong bóng quá tối:_ Khi cường độ sáng $I$ tụt xuống dưới ngưỡng sàn nhiễu $I^*$, nhiễu đọc/lượng tử hóa bị khuếch đại trong miền log, khiến nền đường tối trông như bị nhám (FP).
# Chuẩn hoá độ nhám theo hàng (P_row) — vì sao gom theo hàng ngang

> [!quote] Luật ngưỡng của P_row
> $$
> \text{ổ gà}(x,y) \iff \frac{\sigma_W(x,y)}{m(y)} > 2 \ \ \textbf{VÀ}\ \ \sigma_W(x,y) > 0.05,
> \qquad m(y) = \text{median}\{\sigma_W(x', y) : (x', y) \in \text{mặt đường}\}
> $$
> Vế trái (tương đối) trả lời "**ở đâu** nhám bất thường"; vế phải (tuyệt đối) trả lời "**có** gì bất thường không" — mọi ngưỡng tương đối đều luôn tìm thấy gì đó trên đường lành.

## Ước lượng $m(y)$ trong cài đặt
Công thức trên là dạng lý tưởng. Code (`row_relative`) tính $\tilde m(y)$ qua 4 bước:
1. **Trung vị hàng:** $m(y) = \text{median}\{\sigma_W(x', y) : (x', y) \in \text{mặt đường}\}$; hàng có $< 20$ pixel đường (`min_px`) → NaN (quá ít để tin).
2. **Nội suy hàng thiếu:** NaN được lấp bằng nội suy tuyến tính từ hai hàng tốt gần nhất,
   $m(y) = m(y_1) + \big(m(y_2) - m(y_1)\big)\dfrac{y - y_1}{y_2 - y_1}$; ở hai đầu ảnh (không có hàng tốt phía ngoài) chép giá trị hàng tốt gần nhất.
   Hợp lý vì theo Bổ đề 2, $b(y)$ đổi **từ từ** theo khoảng cách. Không ảnh nào có hàng tốt → trả 0 (không tô gì).
3. **Làm trơn:** $\tilde m = G_{10} * m$ dọc theo $y$ (Gauss $\sigma = 10$ hàng): bớt nhiễu giữa các hàng sát nhau và giảm việc ổ gà lớn kéo trung vị của chính hàng nó lên (hàng đó "mượn" các hàng lành lân cận).
4. **Chia:** $r(x, y) = \sigma_W(x, y) / \max(\tilde m(y), 10^{-6})$.

Bước 2–3 có mặt trong mọi thí nghiệm P_row. Đo riêng (A-4, `experiments/p_row_ablation/analysis.md`): **không bước nào chịu lực** —
bỏ nội suy (điền trung vị toàn ảnh) đổi F1 ≤ 0.0001 (không ảnh DEV nào có hàng 1–19 pixel đường; NaN chỉ là các hàng ngoài làn);
bỏ làm trơn giảm F1 .3627 → .3614. Vậy công thức lý tưởng $m(y)$ ở trên mô tả trung thực P_row.

## Đặt bài toán
Gọi $b(x,y)$ là độ nhám của **đường lành** tại vị trí đó. Bộ chuẩn hoá lý tưởng là $m = b(x,y)$: đường lành cho tỉ số $\approx 1$, ổ gà cho tỉ số $\gg 1$.
Lấy trung vị trên một tập pixel $N$ (hàng, cột hoặc ô vuông) thì $m$ lệch khỏi $b(x,y)$ vì hai nguồn:
1. **Lệch nền:** các pixel trong $N$ có nền khác nền tại $(x,y)$.
2. **Nhiễm:** trong $N$ có thứ không phải nền (ổ gà, vạch sơn, ...). Trung vị chỉ chịu được khi phần nhiễm $< 50\%$.

## Bổ đề 1 — Mỗi hàng ảnh là một đường cùng khoảng cách
**Giả thiết:** mặt đường phẳng; camera cố định trên xe, độ cao $h$, tiêu cự $f$, không nghiêng ngang (roll $= 0$).
Theo mô hình camera lỗ kim, điểm trên mặt đường cách camera $Z$ hiện ở hàng
$$
y - y_{\text{chân trời}} = \frac{f\,h}{Z} \quad\Longrightarrow\quad Z = \frac{f\,h}{y - y_{\text{chân trời}}}
$$
$Z$ **chỉ phụ thuộc $y$**: mọi pixel cùng hàng cách camera bằng nhau. Một cột chạy qua mọi $y$ nên chứa mọi khoảng cách từ sát xe tới chân trời.

## Bổ đề 2 — Độ nhám nền chỉ phụ thuộc hàng
Đường lành là kết cấu **đồng nhất trên mặt đất** (hạt đá cỡ $g$ như nhau). Trên ảnh:
- một hạt đá rộng $g\,f/Z$ pixel → ở xa hạt nhỏ lại;
- cửa sổ $w \times w$ pixel phủ mảng đất rộng $\approx w\,Z/f$ → ở xa gom nhiều hạt hơn, cộng thêm độ mờ ống kính → kết cấu bị làm phẳng.

Do đó $\sigma_W$ của đường lành giảm khi $Z$ tăng và
$$
b(x,y) = b\big(Z(y)\big) = b(y)
$$
(Đo trên 50 ảnh DEV không ổ gà: trung vị $\sigma_W$ ≈ 0.027 ở xa, ≈ 0.052 ở gần.)

## Nguồn 1 — Lệch nền: hàng bằng 0, cột lệch có hệ thống
$$
m_{\text{hàng}} = \text{median}_{x'}\, b(y) = b(y)
\qquad\qquad
m_{\text{cột}} = \text{median}_{y'}\, b(y') \approx b(y_{\text{giữa}})
$$
Với cột, đường lành tại hàng $y$ có tỉ số $b(y) / b(y_{\text{giữa}}) \ne 1$:
- **gần camera** $b(y) > b(y_{\text{giữa}})$ → đường lành đã có tỉ số $> 1$ → dễ vượt 2 → **tô nhầm (FP)**;
- **xa camera** $b(y) < b(y_{\text{giữa}})$ → mẫu số bị thổi phồng → ổ gà khó vượt 2 → **bỏ sót (FN)**.

## Nguồn 2 — Nhiễm: theo hướng của vật trên đường
| Vật | Hướng trên mặt đất | Hướng trên ảnh | Hại cho |
| --- | --- | --- | --- |
| Vạch sơn, mép làn | dọc đường | gần dọc (hội tụ về điểm tụ) | **cột** (cột trùng vạch: nhiễm gần 100%) |
| Vệt bánh xe, nứt dọc | dọc | gần dọc | **cột** |
| Bóng cột điện, nứt ngang, khe nối | ngang | ngang | **hàng** |
| Ổ gà | gọn, không hướng | dẹt theo chiều dọc (phối cảnh nén chiều dọc) | cả hai đều nhỏ |

Trên đường bộ, vật **dọc** phổ biến (vạch sơn, mép làn có ở hầu hết ảnh); vật ngang chỉ thỉnh thoảng → hàng ít bị nhiễm hơn trong trường hợp thường gặp.
Riêng ổ gà **không** quyết định thắng thua: phần ổ gà trong hàng lẫn trong cột thường $< 50\%$; ở xa đường hẹp lại nên cột thậm chí có thể nhỉnh hơn.

## Kết luận
| | Hàng ngang | Cột dọc |
| --- | --- | --- |
| Lệch nền (phối cảnh) | **0** (Bổ đề 1, 2) | có hệ thống: gần → FP, xa → FN |
| Nhiễm bởi vật dọc (phổ biến) | rất ít | có thể ≈ 100% |
| Nhiễm bởi vật ngang (ít gặp) | có thể nhiều | ít |
| Nhiễm bởi ổ gà | nhỏ | nhỏ |

> Hàng ngang trùng với **đường cùng khoảng cách** của camera nên nền đồng nhất, và **cắt ngang** các cấu trúc dọc phổ biến trên đường nên ít bị nhiễm.

**Hệ quả kiểm chứng được:** (a) cột thua nhiều nhất ở **recall vùng xa camera**; (b) cột có lợi trên ảnh có bóng/vết nằm ngang.
Đối chiếu: `experiments/p_neighborhood/analysis.md` (DEV: F1 hàng .363, cột .289; recall nửa xa .400 so với .289).

**Ô vuông** ($b \times b$ quanh $x$) không lệch nền nếu ô nhỏ, nhưng bị **nhiễm bởi chính ổ gà** khi ô không đủ lớn so với vùng nhám của ổ gà (lỗi $\rho$, xem mục B2) — ô 75 px gần như mất hết ổ gà lớn.

## So sánh các cách gom pixel (vùng lân cận $N$ của bộ chuẩn hoá)

Mọi biến thể dùng chung: $g = \ln I - \text{median}_{15}(\ln I)$, $\sigma_W$ ô $31 \times 31$, vế tuyệt đối $\sigma_W > 0.05$, hậu xử lý (mở 7, đóng 7, bỏ vùng $< 300$ px). Chỉ khác vế tương đối:

| Tên | Vùng lân cận | Luật (vế tương đối) |
| --- | --- | --- |
| **P_row** | hàng $y$ | $\dfrac{\sigma_W(x,y)}{m_{\text{hàng}}(y)} > 2,\quad m_{\text{hàng}}(y) = \text{median}_{x'}\,\sigma_W(x',y)$ |
| P_col | cột $x$ | $\dfrac{\sigma_W(x,y)}{m_{\text{cột}}(x)} > 2,\quad m_{\text{cột}}(x) = \text{median}_{y'}\,\sigma_W(x,y')$ |
| P_cross | chữ thập: hàng $y$ ∪ cột $x$ | $\dfrac{\sigma_W(x,y)}{\text{median}\{\sigma_W \text{ trên hàng } y \cup \text{cột } x\}} > 2$ |
| P_and | hàng và cột | $\dfrac{\sigma_W}{m_{\text{hàng}}(y)} > 2 \ \textbf{VÀ}\ \dfrac{\sigma_W}{m_{\text{cột}}(x)} > 2$ |
| P_or | hàng hoặc cột | $\dfrac{\sigma_W}{m_{\text{hàng}}(y)} > 2 \ \textbf{HOẶC}\ \dfrac{\sigma_W}{m_{\text{cột}}(x)} > 2$ |
| P_sq$b$ | ô vuông $b \times b$ quanh $(x,y)$ | $\dfrac{\sigma_W(x,y)}{\text{median}\{\sigma_W(x',y') : \lvert x'-x\rvert, \lvert y'-y\rvert \le b/2\}} > 2$, $b \in \{75, 151, 301\}$ |

Mọi trung vị chỉ lấy trên pixel mặt đường. $m_{\text{hàng}}$, $m_{\text{cột}}$ được làm trơn Gauss ($\sigma = 10$) dọc theo chiều còn lại.

**Kết quả** (DEV, 393 ảnh có ổ gà + 200 ảnh không ổ gà, không bóng — `experiments/p_neighborhood`):

| | Precision | Recall | **F1** | Recall nửa xa | Recall nửa gần | % ảnh không ổ gà để trống | % tô nhầm (ảnh không ổ gà) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| B2 (độ tối) | .194 | .170 | .181 | .185 | .163 | 9.0 | 1.86 |
| **P_row** | .376 | .350 | **.363** | **.400** | .329 | 5.5 | 3.27 |
| P_col | .317 | .266 | .289 | .289 | .256 | 7.5 | 2.67 |
| P_cross | .375 | .323 | .347 | .349 | .312 | 5.0 | 2.93 |
| P_and | **.423** | .230 | .298 | .265 | .215 | **12.0** | **1.40** |
| P_or | .315 | **.386** | .347 | **.424** | **.370** | 4.5 | 4.53 |
| P_sq75 | .358 | .077 | .127 | .107 | .065 | 25.0 | .54 |
| P_sq151 | .418 | .230 | .296 | .292 | .204 | 12.5 | 1.45 |
| P_sq301 | .391 | .321 | .353 | .398 | .289 | 5.5 | 2.50 |

- **Không cách nào thắng P_row về F1.** Trộn hàng/cột chỉ dịch điểm trên đường đánh đổi precision–recall:
  P_and ≈ P_sq151 (ít tô nhầm, mất recall), P_or tăng recall nhưng tô nhầm nhiều nhất, P_cross nằm giữa P_col và P_row
  (phần cột mang lệch phối cảnh vào — recall nửa xa tụt .400 → .349).
- **Ô vuông nhỏ hỏng vì lỗi $\rho$**: recall ổ gà lớn của P_sq75 chỉ .05 (P_row .30).
- Dùng P_and khi ứng dụng cần ít báo động giả (precision .423, tô nhầm trên đường sạch 1.40%).

## Điểm gãy (giả thiết bị phá)
- **Đường dốc / lượn sóng:** mặt đường không phẳng → hàng không còn là đường cùng khoảng cách.
- **Camera nghiêng ngang (roll ≠ 0):** đường cùng khoảng cách thành đường xiên → cần xoay ảnh hoặc gom theo đường xiên.
- **Bóng lá dày (đốm nhỏ, mép dày đặc)** — điểm gãy đã dự đoán, đo và giải thích:
  - *Dự đoán* (trước khi chạy, `experiments/synthetic_shadow/protocol.md`): bóng dapple làm P_row tụt nhiều nhất trong 3 loại bóng.
  - *Đo*: ở $k = 0.4$, recall P_row .318 → .061, độ giữ F1 .29 (bóng mềm .92). Độ nhám nền phồng: trung vị hàng ×3.55, cột ×3.10 (S-3).
  - *Đã thử sửa, không được*: đổi vùng gom (cột, chữ thập, VÀ, HOẶC) → recall .048–.070 (S-3);
    đổi cách đo độ nhám sang $\sqrt{\lambda_{\min}}$ của tensor cấu trúc → AUC .699 so với .694 của $\sigma_W$ (`experiments/roughness_measure`).
  - *Giải thích*: mép đốm lá có ở mọi hướng và dày đặc → **độ nhám của chính đường lành tăng thật**, không phải vài pixel nhiễu,
    nên mọi trung vị đều phồng. Đốm lá (~10–20 px) **trùng thang kích thước** với kết cấu ổ gà và nhỏ hơn ô đo 31 px,
    nên trong ô các mép cong trông đẳng hướng như kết cấu — cả $\sigma_W$ lẫn $\lambda_{\min}$ đều không tách được.
    Đây là giới hạn của hướng "đo độ nhám trong cửa sổ cỡ ổ gà".
  - *Mức độ trong dữ liệu thật*: hiếm — 4/22 ảnh có bóng (EVAL tier 2–3 + extra) có độ vụn gần dapple (`experiments/shadow_edge_profile`).

# Hậu xử lý (Otsu $\rightarrow$ Hình thái học $\rightarrow$ Lọc hình dạng)

> [!NOTE] P_row dùng phần nào
> P_row **không** dùng Otsu (thay bằng ngưỡng tương đối + tuyệt đối ở bước ④) và **không** lọc hình dạng (solidity, elongation). Hậu xử lý thực tế, dùng chung với B0–B3 (`core/postprocess.py`): mở elip $7 \times 7$ → đóng elip $7 \times 7$ → cắt theo mặt đường → bỏ thành phần liên thông $< 300$ px. Phần Otsu và lọc hình dạng dưới đây là lý thuyết cho các biến thể khác (`texture_segment` khi không đặt ngưỡng, `region_filter.py`).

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


