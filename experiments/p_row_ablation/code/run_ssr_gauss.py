"""A-3 — Tách γ / thang σ / Gauss-vs-median trong bước ② (protocol.md §A-3); cùng DEV + bóng nhân tạo như A-1."""
from functools import partial

import pandas as pd

import run_ablation as A
from pothole_shadow.proposed import texture_segment

SSR = {**A.FULL, "illum": "homomorphic", "gamma_l": 0.0, "gamma_h": 1.0}   # g = ln I − G_σ*(ln I)
A.METHODS = {
    "B2": A.METHODS["B2"],
    "homo (0.5/1.5, s30)": partial(texture_segment, **{**A.FULL, "illum": "homomorphic"}),
    "G-30": partial(texture_segment, **SSR, sigma=30.0),
    "G-4": partial(texture_segment, **SSR, sigma=15 / 12 ** 0.5),
    "P_row (median)": A.METHODS["P_row"],
}

if __name__ == "__main__":
    pd.set_option("display.width", 200)
    _, table_a = A.run_dev_mixed()
    table_a.to_csv(A.OUT_DIR / "ssr_gauss_dev_mixed_summary.csv", index=False)
    print("== A: DEV không bóng\n", table_a.round(3).to_string(index=False))
    _, table_b = A.run_synthetic()
    table_b.to_csv(A.OUT_DIR / "ssr_gauss_synthetic_summary.csv")
    print("\n== B: bóng nhân tạo k = 0.4\n", table_b.round(3).to_string())
