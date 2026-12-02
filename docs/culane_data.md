# CULane cho thí nghiệm làn cong trên đường thoáng

Script tải ảnh và nhãn từ bộ CULane. DEV lấy từ train và validation chính thức. EVAL lấy từ hai nhóm Normal và Curve của test chính thức. Video nguồn của hai tập tách biệt. CULane dùng được cho nghiên cứu phi thương mại theo giấy phép của tác giả. [Trang bộ dữ liệu và giấy phép](https://xingangpan.github.io/projects/CULane.html)

```powershell
.\.venv\Scripts\python.exe scripts\prepare_culane.py
```

Script chuẩn bị bộ gốc nếu thư mục chưa có manifest, sau đó thêm ảnh cua rõ cho đủ 110 ảnh mỗi tập. Nếu đã có bộ gốc, script chỉ thêm các ảnh còn thiếu và dùng lại bộ nhớ đệm trong `data/.source`. Có thể xuất một bản vào thư mục trống.

```powershell
.\.venv\Scripts\python.exe scripts\prepare_culane.py --output data/.copy --cache-dir data/.source
```

Script yêu cầu hai biên có nhãn liên tục từ hàng 200 tới 300 ở kích thước 640 × 360. Dải này nằm cao hơn dải 215–320 trước đây để giảm phần ca-pô lẫn vào vùng chấm. Ánh sáng được đo ngay trên phần mặt đường ở giữa hai biên. Ít nhất 32% số hàng trên mỗi biên phải có tín hiệu vạch trắng hoặc vàng, xuất hiện ở ít nhất hai trong ba đoạn của dải đo. YOLOX-Nano kiểm tra xe hoặc người che vùng đang chấm. YOLOX-Nano chỉ tham gia bước lọc ảnh đầu vào. [Mô hình lọc vật cản](https://github.com/Megvii-BaseDetection/YOLOX/releases/tag/0.1.1rc0)

Bộ gốc có 400 ảnh mỗi tập và dùng danh sách cua rõ đã rà bằng mắt trong `configs/culane_reviewed_curves.txt`. Ngưỡng gần thẳng là dưới 1,5 px. Cong nhẹ là từ 1,5 px đến dưới 3,5 px. Cua rõ cần độ cong trung bình từ 3,5 px và cả hai biên phải uốn cùng chiều.

Khi bổ sung, script đọc danh sách đường dẫn CULane do Linh chọn trong `configs/culane_curve_sources.csv`, tải nhãn CULane gốc và tính lại độ cong trên dải 200–300. Ảnh vẫn thuộc tập chính thức ban đầu. Nếu danh sách thiếu ảnh đạt hình học, đủ sáng và thoáng, script xét thêm từ CULane trong tập tương ứng. Script ưu tiên ảnh ít vật cản và ít lỗi sàng lọc, sau đó ưu tiên danh sách đã chọn trong các ca đồng hạng.

Cột `origin` phân biệt bộ gốc, danh sách Linh và phần CULane bổ sung. Các ảnh mới chưa được rà bằng mắt. Ảnh có vấn đề ở bộ lọc tự động được ghi `supplement_needs_review` trong `visibility_status`, kèm từng lý do trong `screening_flags`. Có thể đặt `--clear-target 0` khi tạo một bộ chỉ gồm phần gốc.

`data/manifest.csv` ghi đường dẫn ảnh, nhãn hai biên trên dải đo, nhãn CULane gốc, video nguồn và điểm kiểm tra vạch sơn. `data/summary.json` ghi số mẫu và số lần loại ở từng bước. Bốn thí nghiệm mặc định đọc `data/manifest.csv`.

## Bộ đã xuất

| Tập | Gần thẳng | Cong nhẹ | Cua rõ | Tổng |
|---|---:|---:|---:|---:|
| DEV | 269 | 123 | 110 | 502 |
| EVAL | 269 | 123 | 110 | 502 |

Trong 110 ảnh cua rõ của mỗi tập, DEV có 8 ảnh gốc, 29 ảnh từ danh sách Linh và 73 ảnh bổ sung từ CULane. EVAL có 8 ảnh gốc, 32 ảnh từ Linh và 70 ảnh bổ sung từ CULane. Bộ lọc gắn cờ 27 ảnh mới ở DEV và 80 ảnh mới ở EVAL để kiểm tra vạch sơn, ánh sáng hoặc vật cản.

Kết quả E1–E4 đã được chạy lại trên bản mở rộng này. [Bảng kết quả](../result/README.md)
