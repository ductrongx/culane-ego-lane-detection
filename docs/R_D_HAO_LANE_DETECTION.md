#ComputerVision 

> [!quote]
> - Phát hiện ***vạch kẻ làn*** trên ảnh dashcam có ***bóng cây / xe***
> - Lấy pipeline bài cũ làm baseline -> đổi 1 bước bằng kiến thức CV classical

# Bài cũ
- **Aly 2008:** `IPM` -> lọc Gaussian bậc 2 -> Hough -> RANSAC, chạy trên ảnh xám -> ***baseline***
	- mép bóng bị nhận nhầm thành vạch
- **Chang 2011:** ảnh bất biến ***log-chroma*** (giống [[TODO - Research Paper|bên ổ gà]]) -> Canny -> Hough
	- vạch trắng & nhựa xám đều không màu -> mất luôn ***vạch trắng***
- **Yoo & Kim 2021:** hat filter trên `IPM` -> gần ý mình nhất
- Álvarez 2011, Haloi 2015, Son 2017 -> related work
- [Aly 2008](https://arxiv.org/abs/1411.7113), [Chang 2011](https://pure.bit.edu.cn/en/publications/lane-detection-based-on-illumination-invariant-image), [Yoo 2021](https://pmc.ncbi.nlm.nih.gov/articles/PMC8271487)

# Ý của mình
> [!note] Log -> bóng thành bậc cộng
> $$
> I = R \cdot S \;\Rightarrow\; \log I = \log R + \log S
> $$
- $R$ : phản xạ (sơn / nhựa)
- $S$ : chiếu sáng (bóng)

> [!note] White top-hat
> $$
> T = f - (f \circ B), \quad B = 1 \times w
> $$
- $f \circ B$ : ***opening*** -> giữ bậc rộng, xóa vạch hẹp hơn $w$
- mép bóng = bậc -> $T = 0$
- vạch -> $T = \log(R_\text{sơn} / R_\text{nhựa})$ -> ***không phụ thuộc*** bóng đậm hay nhạt
- khác Yoo 2021 -> miền log + chứng minh mép bóng = 0 + dự đoán điểm gãy

# Điểm gãy (đoán trước)
- ***Bóng lốm đốm***: dải nắng hẹp hơn $w$ -> giống vạch -> FP
- ***Bóng quá tối***: nhựa gần mức nhiễu -> log khuếch đại nhiễu -> FN
- mép bóng cắt ngang vạch trong cửa sổ $w$ -> $S$ không hằng -> phản hồi méo

# Thử tổng hợp
- 1 hàng `IPM`: vạch ×2.5, bóng ×0.3 -> `src/lane_filters.py`

| | ***Vạch nắng*** | ***Vạch trong bóng*** | ***Mép bóng*** |
|---|---|---|---|
| ***Log top-hat*** | 0.910 | 0.897 | 0.000 |
| ***Aly*** | 31.1 | 9.3 | 7.3 |

- Aly: mép bóng ≈ vạch trong bóng -> 1 ngưỡng không tách được
- thử: `width=15` -> `5` (< bề rộng vạch 6 px) -> vạch mất -> bắt buộc $w >$ bề rộng vạch

> [!important] Problem
> - mới là ảnh tổng hợp, chưa có ảnh thật
> - chưa đọc Küçükmanisa 2019 -> có thể trùng ý

# Next
- dataset ***Caltech Lanes*** (~1225 frame, nhiều bóng cây) -> chờ đồng ý tải
- chia strata theo mức bóng -> E1 đến E4

