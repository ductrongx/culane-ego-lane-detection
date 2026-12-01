#ComputerVision 

> [!quote]
> - Hướng ***lane cong*** của Hạo: tìm hai biên làn trên CULane, C = ***độ cong*** (theo `src/lane_curvature` của Đức)
> - Pipeline ***v0.2*** thắng Đức cả 3 tầng: +11,7 / +8,1 / +7,0 điểm Acc@5 (cong rõ KTC [2,4; 11,2])

# Mở gì trước
- `hao_BAO_CAO.md` -> báo cáo đầy đủ theo cấu trúc thầy, có hình, đọc ngay trên GitHub
- [Notebook E1–E4](../../notebooks/hao_08_lane_curvature.ipynb) có ảnh trung gian từng bước và cần dữ liệu.
- [Nhật ký thí nghiệm](../../experiments/hao_lane_detection/EXPERIMENTS.md) có kế hoạch và kết quả của 5 thí nghiệm.

# Cấu trúc
```
src/hao_lane_detection/
  pipeline.py            pipeline v0 -> v0.1 -> v0.2
  baseline.py            đầu vào cho B0
  proposed.py            cấu hình v0.2 và khớp P
  demo_plugin.py         adapter Lane Demo
experiments/hao_lane_detection/
  EXPERIMENTS.md         nhật ký 5 thí nghiệm
  e1_oracle_guide/       hao_run_e1.py     + results/ tóm tắt
  e2_pipeline_v0/        hao_run_v0.py     (--plot-only)
  e3_ablation_v0/        hao_run_e3.py
  v0_1_curvature/        hao_run_v0_1.py   (--confirm-only)
  e4_breakpoint_v0_2/    hao_run_e4.py     (--only old|perspective)
scripts/hao_lane_detection/
  hao_download_lane_data.py   tải TuSimple + OpenLane (khám phá, không dùng để chấm)
  hao_paper_breakpoints.py    đo cơ chế gãy W / G / L / D trên nhãn
docs/hao_lane_detection/literature/survey.md
```
- Dữ liệu CULane và CSV từng ảnh được tạo lại bằng script.

# Chạy lại
- Chuẩn bị CULane bằng `scripts/06_prepare_culane.py`. Các script của Hạo đọc trực tiếp `data_2/manifest.csv`.
- Chạy theo thứ tự `e1 -> e2 -> e3 -> v0_1 -> e4` (lệnh đầy đủ: mục ***Chạy lại*** trong báo cáo)
- Mở Lane Demo và chọn **Package → hao_lane_detection** để xem B0 và P v0.2 trên ảnh hoặc từng khung video.
