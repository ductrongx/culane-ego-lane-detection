"""A-2 — P_row với bước ② đổi sang lọc đồng hình (spatial / tần số) thay median; cùng DEV + bóng nhân tạo như A-1."""
from functools import partial

import pandas as pd

import run_ablation as A
from pothole_shadow.proposed import texture_segment

# σ, γ_L, γ_H để mặc định (30, 0.5, 1.5) — không tinh chỉnh.
A.METHODS = {
    "B2": A.METHODS["B2"],
    "P_row (median)": A.METHODS["P_row"],
    "P_row homo spatial": partial(texture_segment, **{**A.FULL, "illum": "homomorphic"}),
    "P_row homo freq": partial(texture_segment, **{**A.FULL, "illum": "homomorphic_freq"}),
}

if __name__ == "__main__":
    pd.set_option("display.width", 200)
    _, table_a = A.run_dev_mixed()
    table_a.to_csv(A.OUT_DIR / "homomorphic_dev_mixed_summary.csv", index=False)
    print("== A: DEV không bóng\n", table_a.round(3).to_string(index=False))
    _, table_b = A.run_synthetic()
    table_b.to_csv(A.OUT_DIR / "homomorphic_synthetic_summary.csv")
    print("\n== B: bóng nhân tạo k = 0.4\n", table_b.round(3).to_string())
