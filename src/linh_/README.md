# `linh_` lane method

Method xử lý ảnh cổ điển cho hai biên làn ego tại 22 hàng `215..320` trong hệ 640×360.

- `method.py`: **Linh adaptive curvature selector** — chọn giữa P và hyperbola RANSAC theo độ vồng B1, mức lệch đầu xa, và prior bề rộng/tâm làn; co phần ngoại suy dưới nắp ca-pô.
- Tham số khóa trên DEV (E2): gate 6.0 px, far 80 px, geometry margin 0, P bend 8 px, hyperbola inlier 4 px.
- EVAL 400 ảnh: **62.38% Acc@5** (B0 49.81%, P 60.29%); tập sạch 357 ảnh: **63.36%**.
- `demo_plugin.py`: adapter cho Lane Demo.
- Không train, không checkpoint.

## Chạy demo

```bash
.venv/bin/python scripts/run_lane_demo.py
```

Chọn package **`linh_`**, video **`culane_clean_eval.mp4`**:

- Trái: **B0 · Khớp đường thẳng**
- Phải: **Linh · Adaptive curvature selector**

## Dataset và kết quả

- Cài data: `datasets_2.1/README.md`
- Kết quả thực nghiệm: `experiments/linh/README.md`
- Gallery EVAL sạch: `datasets_2.1/culane_clean/gallery_results.html`
