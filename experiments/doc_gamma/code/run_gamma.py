"""H-G1 — chạy lại quy trình H-M2 với tham số homomorphic của docs/proposed_method_theory.md."""
import sys
from pathlib import Path

HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parents[2] / "illum_fixed_thr" / "code"))
import run_fixed  # noqa: E402

# Ghi đè biến toàn cục của H-M2: tune()/test() đọc VARIANTS và OUT lúc chạy.
run_fixed.OUT = HERE.parents[1] / "results"
run_fixed.VARIANTS = {
    "hp3.3_doc": {"illum": "homomorphic", "sigma": 3.3, "gamma_l": 0.5, "gamma_h": 1.5},
    "hp3.3_gl0": {"illum": "homomorphic", "sigma": 3.3, "gamma_l": 0.0, "gamma_h": 1.0},
    "med15": {"illum": "median", "median_k": 15},
}

if __name__ == "__main__":
    run_fixed.main()
