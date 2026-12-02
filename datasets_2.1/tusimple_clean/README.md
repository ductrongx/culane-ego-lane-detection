# TuSimple clean subset

Tải bằng script có sẵn:

```bash
SSL_CERT_FILE="$PWD/.venv/lib/python3.14/site-packages/certifi/cacert.pem" \
.venv/bin/python - <<'PY'
import importlib.util
spec = importlib.util.spec_from_file_location("hao_dl", "scripts/hao_lane_detection/hao_download_lane_data.py")
mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
mod.download_tusimple_subset(300)
PY
```

Sau đó dựng manifest:

```bash
.venv/bin/python scripts/linh/make_tusimple_clean.py
```

Kết quả: **252 frame** hợp lệ, trong đó 250 `near_straight`, 2 `mild_curve`.

Nguồn: mirror HuggingFace `dotblue/TuSimple`, giấy phép Apache-2.0. Ảnh gốc 1280×720, nhãn `h_samples` 240..710.

Lưu ý: các detector hiện tại trong repo được tune cho CULane 1640×590. Trên TuSimple, `observe()` chọn nhầm guide phải và prior bề rộng CULane không đúng, nên kết quả không dùng trực tiếp để so sánh. Cần retune `_guide_grids` và prior bề rộng/tâm làn nếu muốn dùng TuSimple.
