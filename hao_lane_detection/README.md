#ComputerVision 

> [!quote]
> - Hướng ***lane cong*** của Hạo: tìm hai biên làn trên CULane, C = ***độ cong*** (theo `src/lane_curvature` của Đức)
> - Pipeline ***v0.2*** thắng Đức cả 3 tầng: +11,7 / +8,1 / +7,0 điểm Acc@5 (cong rõ KTC [2,4; 11,2])
> - ***Chế độ video*** v0.3 -> v0.5: mất đường ~0, nhảy giảm mạnh, đường cong theo cua (chỉ đo độ ổn định, video không nhãn)

# Mở gì trước
- `hao_BAO_CAO.md` -> báo cáo đầy đủ theo cấu trúc thầy, có hình, đọc ngay trên GitHub
- `../notebooks/hao_08_lane_curvature.ipynb` -> ảnh trung gian từng bước, E1–E4 (cần data, xoá output trước khi commit)
- `experiments/EXPERIMENTS.md` -> kế hoạch (viết trước) + kết quả của 5 thí nghiệm

# Cấu trúc
```
hao_pipeline.py          pipeline v0 -> v0.2 (CULane) + v0.3 -> v0.5 (chế độ video), một file
experiments/
  EXPERIMENTS.md         nhật ký thí nghiệm E1–E7
  e1_oracle_guide/       hao_run_e1.py     + results/ tóm tắt
  e2_pipeline_v0/        hao_run_v0.py     (--plot-only)
  e3_ablation_v0/        hao_run_e3.py
  v0_1_curvature/        hao_run_v0_1.py   (--confirm-only)
  e4_breakpoint_v0_2/    hao_run_e4.py     (--only old|perspective)
  e5_video_temporal/     hao_run_e5.py     (E5–E7 video: --variants v0.2..v0.5 --bottom-y --video TÊN=ĐƯỜNG_DẪN)
scripts/
  hao_download_lane_data.py   tải TuSimple + OpenLane (khám phá, không dùng để chấm)
  hao_paper_breakpoints.py    đo cơ chế gãy W / G / L / D trên nhãn
literature/survey.md     6 bài báo đã đọc, số liệu theo bảng / hình
```
- `data/`, `to_human/`, ảnh CULane, CSV từng ảnh ***không*** lên git -> script tự tạo lại

# Chạy lại
- Data: `scripts/06_prepare_culane.py` của Đức -> chuyển `data_2/{dev,eval,manifest.csv}` vào `data/culane/`
- Chạy theo thứ tự `e1 -> e2 -> e3 -> v0_1 -> e4` (lệnh đầy đủ: mục ***Chạy lại*** trong báo cáo)
- Không sửa file của Đức, chỉ import
