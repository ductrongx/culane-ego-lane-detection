# CULane clean subset

Sinh từ `data_2/manifest.csv` bằng:

```bash
.venv/bin/python scripts/linh/make_clean_culane.py --min-brightness 90
```

Điều kiện:

- giữ ảnh `visibility_status == auto_pass_needs_review`
- độ sáng trung bình xám `> 90`
- giữ nguyên nhãn `ego_x_640` và phân tầng gốc

Kết quả: **882 ảnh** — DEV 525, EVAL 357.

EVAL 357 ảnh dùng để báo cáo; kết quả nằm ở `experiments/linh/clean90/`.

Nguồn ảnh vẫn là CULane, dùng phi thương mại, không phân phối lại dữ liệu gốc.
