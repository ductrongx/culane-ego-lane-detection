# Phát hiện hai biên làn xe trên đường cong

Bài tập lớn môn Xử lý ảnh và Thị giác máy tính. B0 khớp đường thẳng từ các điểm vạch ứng viên. P tìm cặp biên bằng bằng chứng ảnh và giả thuyết cong.

## Chạy lại E1–E4

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe scripts\prepare_culane.py
.\.venv\Scripts\python.exe experiments\lane_curvature\assignment.py
```

Lệnh chuẩn bị tải ảnh và nhãn vào `data/`, rồi bổ sung mức 3 đến 110 ảnh cho mỗi tập. Có thể chạy lại lệnh trên bộ đã tải. Bộ chạy thí nghiệm ghi các bảng, hình minh họa và cấu hình đã khóa vào `result/e1` đến `result/e4`. [Thiết kế thí nghiệm và kết quả](docs/lane_curvature_assignment.md) · [Nguồn và cách lọc CULane](docs/culane_data.md)

Phần cài đặt B0 và P nằm trong `src/lane_curvature/`. [Chạy app và demo](LANE_PROJECT.md)

## Chạy Web Demo (FE)

Chạy bằng 1 lệnh từ thư mục gốc (sau khi đã tạo `.venv` và tải dữ liệu):

```bash
.venv/bin/python web_demo/server.py
```

Trên Windows PowerShell dùng `.\.venv\Scripts\python.exe web_demo\server.py`, sau đó mở `http://127.0.0.1:8765`. (Nếu cần tạo lại danh sách ảnh từ `data/manifest.csv`, chạy `.venv/bin/python scripts/build_web_demo_library.py` trước.)

[Notebook chạy và xem B0 với P trên ảnh EVAL](notebooks/test_b0_vs_p.ipynb)
