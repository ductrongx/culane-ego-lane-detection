# Kết quả E1–E4 trên CULane

Lượt chạy dùng `data/manifest.csv` với 502 ảnh DEV và 502 ảnh EVAL. Acc@5 là tỷ lệ điểm nhãn có sai số ngang tối đa 5 px.

| Tầng EVAL | Ảnh | B0 Acc@5 | P Acc@5 | P − B0 |
|---|---:|---:|---:|---:|
| Gần thẳng | 269 | 57,57% | 73,55% | +15,98 điểm % |
| Cong nhẹ | 123 | 56,61% | 64,02% | +7,41 điểm % |
| Cua rõ | 110 | 35,37% | 45,81% | +10,43 điểm % |
| Toàn tập | 502 | 52,47% | 65,13% | +12,66 điểm % |

- **E1** chấm đủ 502 ảnh EVAL và tìm được 50 bộ ba ghép theo camera, độ sáng và tín hiệu sơn. Trong 30 ảnh cua rõ qua bộ lọc, B0 đạt 55,15% và P đạt 68,03%. Trong 80 ảnh cua rõ bị gắn cờ, B0 đạt 27,95% và P đạt 37,47%. [Bảng điểm](e1/summary.csv) · [Ca lỗi thật](e1/real_failure_examples.png) · [Ảnh đối chứng](e1/controlled_failure_examples.png)
- **E2** khảo sát bảy tham số trên 32 ảnh DEV phân tầng, gồm 8 ảnh cua rõ, và 8 cảnh DEV được tăng độ cong. Giới hạn cong được chọn là 16 px. [Bảng tham số](e2/summary.csv) · [Cấu hình](e2/selected_params.json) · [Ảnh trung gian](e2/pipeline_stages.png)
- **E3** tắt nối đầu xa ở cả hai nhánh. Trên 110 ảnh cua rõ, bỏ khớp cong làm Acc@5 giảm từ 45,29% xuống 44,34%. [Bảng điểm](e3/summary.csv) · [Biểu đồ](e3/ablation.png)
- **E4** đo điểm gãy của B0 tại +8 px và P tại +20 px trên cùng 20 cảnh qua 11 mức tăng độ cong. [Điểm gãy](e4/breakpoint.json) · [Đồ thị](e4/curvature_sweep.png)

[Cách chạy thí nghiệm](../docs/lane_curvature_assignment.md#quy-trình-tái-lập) · [Chuẩn bị dữ liệu](../docs/culane_data.md)
