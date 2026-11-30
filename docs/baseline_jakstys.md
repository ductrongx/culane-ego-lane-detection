# Baseline Jakštys · Phân vùng ổ gà từ ảnh cắt

[Jakštys và cộng sự (2016)](https://doi.org/10.5755/j01.itc.45.3.13446) đề xuất xác định đường bao ổ gà bằng các tia phát từ tâm ảnh và đường đi ngắn nhất. Bài báo dùng 105 ảnh chụp bằng camera thiết bị di động. Phương pháp được tái hiện ở đây là **Proposed-Adaptive** trong bảng 1. Snake khởi tạo bằng ellipse là phương pháp đối chiếu trong cùng bài. [PDF bài báo, mục 3.2–5](https://itc.ktu.lt/index.php/ITC/article/download/13446/8079)

## Cách gọi

```python
from pothole_shadow.baselines import jakstys_baseline

result = jakstys_baseline(
    image_rgb, lane_mask, mode="boxes", boxes=[[120, 80, 95, 60]], return_steps=True
)
mask = result.mask
```

Wrapper nhận ảnh RGB `uint8`, mặt nạ `LANE` và box dạng `[x, y, rộng, cao]` trên ảnh gốc. Mỗi box được cắt theo mép ảnh, xử lý độc lập quanh tâm ảnh cắt, rồi ghép mask về ảnh gốc trong `LANE`. Box rỗng cho mask rỗng. Chế độ `lane` dùng hình chữ nhật bao `LANE` làm một vùng xử lý duy nhất, nên phụ thuộc vào giả định tâm vùng nằm trong ổ gà. Khi có nhiều ổ gà, chế độ box phù hợp với giả định một ổ gà chính trong mỗi crop.

Mặc định wrapper giữ hậu xử lý chung ở mức đồng nhất `open_ksize=1, close_ksize=1, min_area=1`. Khi bật `return_steps`, ảnh trung gian của mỗi box có tiền tố `box_N_`.

## Các bước

1. **Nhị phân hóa ảnh cắt.** Đổi RGB sang xám. Ảnh cắt rộng hơn 700 px được thu nhỏ bằng nội suy láng giềng gần nhất như bài báo. Ảnh cắt nhỏ giữ nguyên kích thước. Ngưỡng thích nghi Gaussian đưa vùng tối thành ứng viên trong `LANE`.
2. **Quét tia Bresenham.** Nối tâm ảnh cắt với từng pixel dọc viền. Trên mỗi tia, mỗi đoạn pixel tối liên tiếp tạo một ứng viên ở đầu xa tâm nhất. Lưu độ dài đoạn tối $D_i$. Khi nhiều tia gặp cùng một điểm đầu mút, giữ điểm ở tia giữa theo thứ tự góc.
3. **Nối thành đường bao.** Tạo cạnh giữa mọi cặp ứng viên trên hai tia có ứng viên kề nhau. Chi phí giữ đúng trọng số của bài báo, với $d_{ij}$ là khoảng cách giữa hai điểm, còn $d_{ic}$ và $d_{jc}$ là khoảng cách đến tâm.

   $$
   \ell_{ij}=0.6(D_i+D_j)+0.25d_{ij}+0.15(d_{ic}+d_{jc})
   $$

   Bản triển khai nhân đôi nhóm tia đầu ở cuối đồ thị và chạy Dijkstra để chọn đường đi có chi phí nhỏ nhất quay về đúng điểm xuất phát.

4. **Lọc và tô mask.** Duyệt đường bao theo góc, từ điểm hiện tại chọn điểm gần nhất trong tối đa 10 điểm phía trước. Nếu phép lọc làm đường bao mất vùng tâm, dùng đường bao gốc nếu nó vẫn chứa tâm. Nếu không còn đường bao chứa tâm, trả mask rỗng. Tô phần trong đường bao, đưa mask về kích thước ảnh gốc và giới hạn trong vùng xử lý.

Mặc định triển khai dùng cửa sổ ngưỡng thích nghi **31×31** và offset **3 mức xám** cho crop camera xe. Đây là tham số của bản tái hiện trên repo. Bài báo báo tỷ lệ diện tích dự đoán so với diện tích nhãn vẽ tay. E1 dùng precision, recall và IoU theo pixel.

## Thử nghiệm

[Notebook Jakštys trong box](../notebooks/06_baseline_jakstys_box.ipynb) hiển thị tâm, ngưỡng tối, điểm ứng viên, đường bao và mask. [Thiết kế E1](E1_EXPERIMENT.md)

```powershell
.venv/Scripts/python.exe experiments/e1_diagnostic.py --wang-mode boxes --jakstys-mode boxes --no-synthetic --output-dir experiments/outputs/e1_wang_jakstys_boxes
```

Hai thuật toán nhận cùng box nới 20% mỗi phía trong `data/boxes.json`. Box được sinh từ nhãn ổ gà, nên phép đo đánh giá độ khớp của mask sau khi đã biết vị trí.

### E1 trên 171 ảnh camera xe với bóng thật

| Mức bóng | Số ảnh | IoU gộp Wang | Precision Jakštys | Recall Jakštys | IoU gộp Jakštys |
| --- | ---: | ---: | ---: | ---: | ---: |
| Ít hoặc không bóng | 157 | 0,265 | 75,4% | 37,8% | 0,336 |
| Bóng vừa | 10 | 0,188 | 51,7% | 39,9% | 0,291 |
| Bóng nặng | 4 | 0,108 | 87,9% | 26,1% | 0,252 |
| **Toàn tập EVAL** | **171** | **0,251** | **74,1%** | **37,2%** | **0,329** |

So với Wang ở `beta=0.2`, Jakštys tăng recall gộp từ **27,5% lên 37,2%**. Số ảnh đạt IoU ≥ 0,5 tăng từ **43 lên 92**. IoU cao hơn ở **129 ảnh** và thấp hơn ở **42 ảnh**. Jakštys có thể bỏ sót mép của ổ gà lớn khi các đoạn tối gần tâm tạo ra đường đi ngắn hơn, như ảnh **992866**. Nhóm bóng nặng có 4 ảnh. [Báo cáo E1](../experiments/outputs/e1_wang_jakstys_boxes/e1_summary.md) · [So sánh ảnh ít bóng](../experiments/outputs/e1_wang_jakstys_boxes/wang_jakstys_it_bong.png) · [So sánh ảnh có bóng](../experiments/outputs/e1_wang_jakstys_boxes/wang_jakstys_co_bong.png)

## Tài liệu tham khảo

V. Jakštys, V. Marcinkevičius, P. Treigys và J. Tichonov (2016), *Detection of the Road Pothole Contour in Raster Images*, Information Technology and Control, 45(3). [DOI](https://doi.org/10.5755/j01.itc.45.3.13446)
