"""v0.1 – thành phần xử lý độ cong: dò k_c, tol trên DEV (P_tan), khoá, chấm EVAL 5 biến thể + KTC bootstrap theo clip.

Chạy: .venv/bin/python -I hao_lane_detection/experiments/v0_1_curvature/hao_run_v0_1.py [--limit N]
Chỉ bước xác nhận DEV (chốt v0.2): thêm --confirm-only
Kết quả: results/dev_confirm.csv, results/dev_grid.csv, results/locked_params.json, results/per_image.csv, results/acc5.csv, results/delta_ci.csv
"""
import argparse
import itertools
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parents[3]
for path in ("src", "experiments/lane_curvature", "hao_lane_detection"):
    sys.path.insert(0, str(REPO / path))
from lane_curvature.data import TIERS, load_samples  # noqa: E402
from lane_curvature.features import ROWS, Observations, observe, ridge_response  # noqa: E402
from lane_curvature.metrics import lane_metrics  # noqa: E402
from lane_curvature.proposed import PConfig  # noqa: E402
from shared import compare  # noqa: E402  (file của Đức, chỉ import)
from hao_pipeline import HaoLaneDetectorV0, HaoLaneDetectorV01, LanePriors, curvature_difference_prior, tangent_extension  # noqa: E402

HERE = Path(__file__).resolve().parent
MANIFEST = REPO / "hao_lane_detection/data/culane/manifest.csv"
LOCKED_V0 = REPO / "hao_lane_detection/experiments/e2_pipeline_v0/results/locked_params.json"
E1_PER_IMAGE = REPO / "hao_lane_detection/experiments/e1_oracle_guide/results/per_image.csv"
GRID = {"k_curv": (0.0, 0.5, 1.0), "link_tol": (5.0, 8.0)}


def load_v0():
    """Tham số + kỳ vọng v0 đã khoá ở E2."""
    locked = json.loads(LOCKED_V0.read_text())
    priors = LanePriors(**{k: tuple(v) if isinstance(v, list) else v for k, v in locked["priors"].items()})
    return priors, locked["params"]


def methods_for(detector, image, ridge):
    """Chạy ②③ của detector (ridge tính sẵn) rồi ④: B0, P của Đức và P_tan = P + tiếp tuyến vùng sát nắp xe."""
    pair = detector.choose_pair(detector.build_strands(ridge))
    if pair is None:
        obs = observe(image)
    else:
        guides = np.array([np.polyval(s.line(), ROWS) for s in pair])
        obs = Observations(ridge, guides, tuple(s.to_lane_points() for s in pair))
    methods, _ = compare(obs, PConfig())
    return {"B0": methods["B0"], "P": methods["P"], "P_tan": tangent_extension(methods["P"])}


def cached_images(split, limit):
    """Đọc ảnh + ridge một lần cho cả lượt chạy."""
    out = []
    for s in load_samples(MANIFEST, split, limit=limit):
        image = s.read_image()
        out.append((s, image, ridge_response(image)))
    return out


def tune_on_dev(priors, params, curv_prior, limit):
    """Dò k_c × tol với (a)+(b)+(b2) bật; chọn theo P_tan Acc@5 trung bình 3 tầng trên DEV."""
    cache = cached_images("dev", limit)
    rows = []
    for k_curv, link_tol in itertools.product(*GRID.values()):
        detector = HaoLaneDetectorV01(priors, alpha=params["alpha"], max_gap=params["max_gap"], link_tol=link_tol,
                                      term_weights=(1.0, 1.0, 0.0), curve_link=True, k_curv=k_curv, curv_prior=curv_prior)
        accs = {t: [] for t in TIERS}
        for s, image, ridge in cache:
            accs[s.tier].append(lane_metrics(s.truth, methods_for(detector, image, ridge)["P_tan"])["acc5"])
        tiers = {t: 100 * np.mean(v) for t, v in accs.items()}
        rows.append(dict(k_curv=k_curv, link_tol=link_tol, **tiers, mean3=np.mean(list(tiers.values()))))
        print(rows[-1], flush=True)
    grid = pd.DataFrame(rows).sort_values("mean3", ascending=False)
    return grid, dict(k_curv=float(grid.iloc[0].k_curv), link_tol=float(grid.iloc[0].link_tol))


def variants(priors, params, chosen, curv_prior):
    """5 biến thể EVAL: mỗi cái đổi đúng một thứ so với v0, cộng bản đầy đủ."""
    v0_kwargs = dict(alpha=params["alpha"], max_gap=params["max_gap"], link_tol=params["link_tol"])
    return {
        "v0": HaoLaneDetectorV0(priors, **v0_kwargs),
        "+a_curve_link": HaoLaneDetectorV01(priors, **v0_kwargs, curve_link=True),
        "+b_pair_terms": HaoLaneDetectorV01(priors, **v0_kwargs, curve_link=False, term_weights=(1.0, 1.0, 0.0),
                                            k_curv=chosen["k_curv"], curv_prior=curv_prior),
        "v0.1": HaoLaneDetectorV01(priors, alpha=params["alpha"], max_gap=params["max_gap"], link_tol=chosen["link_tol"],
                                   curve_link=True, term_weights=(1.0, 1.0, 0.0), k_curv=chosen["k_curv"], curv_prior=curv_prior),
    }


def evaluate(detectors, limit):
    """Chấm EVAL: mỗi (ảnh, biến thể, phương pháp) một dòng Acc@5; tách thêm Acc@5 vùng y > 270."""
    rows = []
    below = ROWS > 270
    for i, (s, image, ridge) in enumerate(cached_images("eval", limit)):
        for name, detector in detectors.items():
            for method, curves in methods_for(detector, image, ridge).items():
                ok = np.isfinite(curves) & (np.abs(curves - s.truth) <= 5)
                rows.append(dict(source=s.source, clip=s.clip, tier=s.tier, variant=name, method=method,
                                 acc5=ok.mean(), acc5_below270=ok[:, below].mean()))
        print(f"\r{i + 1}", end="", flush=True)
    print()
    frame = pd.DataFrame(rows)
    e1 = pd.read_csv(E1_PER_IMAGE)
    e1 = e1[(e1.guide == "image") & (e1.method == "P") & e1.source.isin(frame.source)]
    duc = e1[["source", "clip", "tier", "acc5"]].assign(variant="duc", method="P")
    return pd.concat([frame, duc], ignore_index=True)


def bootstrap(frame, a, b, n_boot=2000, seed=0):
    """Chênh Acc@5 (a − b) theo tầng, a, b = (biến thể, phương pháp); KTC 95% bootstrap lấy lại theo clip."""
    rng = np.random.default_rng(seed)
    get = lambda key: frame[(frame.variant == key[0]) & (frame.method == key[1])].set_index("source")  # noqa: E731
    left, right = get(a), get(b)
    joined = left[["tier", "clip", "acc5"]].join(right[["acc5"]], rsuffix="_b")
    joined["d"] = joined.acc5 - joined.acc5_b
    rows = []
    for tier in TIERS:
        part = joined[joined.tier == tier].groupby("clip").d.agg(["sum", "count"])
        draws = rng.integers(0, len(part), size=(n_boot, len(part)))
        boot = part["sum"].to_numpy()[draws].sum(1) / part["count"].to_numpy()[draws].sum(1)
        rows.append(dict(a="|".join(a), b="|".join(b), tier=tier, delta=100 * part["sum"].sum() / part["count"].sum(),
                         ci_low=100 * np.percentile(boot, 2.5), ci_high=100 * np.percentile(boot, 97.5)))
    return rows


# tên -> (detector, phương pháp chấm); tên EVAL tương ứng trong per_image.csv
EVAL_NAME = {"v0": ("v0", "P"), "c": ("v0", "P_tan"), "b+c": ("+b_pair_terms", "P_tan"), "a+b+c": ("v0.1", "P_tan")}


def confirm_configs(priors, params):
    """Bốn cấu hình cần so trên DEV (tham số khoá từ E2, k_c = 0 như DEV v0.1 đã chọn)."""
    base = dict(alpha=params["alpha"], max_gap=params["max_gap"], link_tol=params["link_tol"])
    v0 = HaoLaneDetectorV0(priors, **base)
    return {
        "v0": (v0, "P"),
        "c": (v0, "P_tan"),
        "b+c": (HaoLaneDetectorV01(priors, **base, curve_link=False, term_weights=(1.0, 1.0, 0.0)), "P_tan"),
        "a+b+c": (HaoLaneDetectorV01(priors, **base, curve_link=True, term_weights=(1.0, 1.0, 0.0)), "P_tan"),
    }


def confirm_on_dev():
    """Xác nhận trên DEV (luật viết trước): chọn v0.2 theo Acc@5 TB 3 tầng; sau đó mới đọc EVAL của cấu hình được chọn."""
    priors, params = load_v0()
    scores = {name: {t: [] for t in TIERS} for name in EVAL_NAME}
    for s, image, ridge in cached_images("dev", None):
        cache = {}
        for name, (detector, method) in confirm_configs(priors, params).items():
            key = id(detector)
            if key not in cache:
                cache[key] = methods_for(detector, image, ridge)
            scores[name][s.tier].append(lane_metrics(s.truth, cache[key][method])["acc5"])
    dev = pd.DataFrame({name: {t: 100 * np.mean(v) for t, v in tiers.items()} for name, tiers in scores.items()}).T[list(TIERS)]
    dev["mean3"] = dev.mean(axis=1)
    chosen = dev.mean3.idxmax()
    print("DEV:\n", dev.round(2).to_string(), "\n-> chọn v0.2 =", chosen)
    dev.round(2).to_csv(HERE / "results/dev_confirm.csv")
    (HERE / "results/v0_2_choice.json").write_text(json.dumps({"split": "dev", "v0.2": chosen}, indent=2))

    frame = pd.read_csv(HERE / "results/per_image.csv")
    pick = EVAL_NAME[chosen]
    rows = bootstrap(frame, pick, ("duc", "P")) + bootstrap(frame, pick, ("v0", "P"))
    print("EVAL v0.2:\n", pd.DataFrame(rows).round(2).to_string(index=False))



def main():
    """DEV: kỳ vọng độ cong + dò -> khoá -> EVAL 5 biến thể -> bảng + KTC."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int)
    parser.add_argument("--confirm-only", action="store_true", help="chỉ chạy bước xác nhận trên DEV (cần per_image.csv)")
    args = parser.parse_args()
    out = HERE / "results"
    out.mkdir(exist_ok=True)
    if args.confirm_only:
        confirm_on_dev()
        return
    priors, params = load_v0()
    curv_prior = curvature_difference_prior(load_samples(MANIFEST, "dev"))
    grid, chosen = tune_on_dev(priors, params, curv_prior, args.limit)
    grid.round(2).to_csv(out / "dev_grid.csv", index=False)
    (out / "locked_params.json").write_text(json.dumps(dict(split="dev", v0=params, chosen=chosen, curv_prior=curv_prior), indent=2))
    print("locked", chosen, "curv_prior", curv_prior)

    frame = evaluate(variants(priors, params, chosen, curv_prior), args.limit)
    frame.to_csv(out / "per_image.csv", index=False)
    table = frame.pivot_table(index=["variant", "method"], columns="tier", values="acc5", aggfunc="mean")[list(TIERS)] * 100
    below = frame.pivot_table(index=["variant", "method"], columns="tier", values="acc5_below270", aggfunc="mean")[list(TIERS)] * 100
    table.round(2).to_csv(out / "acc5.csv")
    below.round(2).to_csv(out / "acc5_below270.csv")
    print(table.round(2).to_string())
    print("vùng y > 270:\n", below.round(2).to_string())
    comparisons = [(("+a_curve_link", "P"), ("v0", "P")), (("+b_pair_terms", "P"), ("v0", "P")),
                   (("v0", "P_tan"), ("v0", "P")), (("v0.1", "P_tan"), ("v0", "P")), (("v0.1", "P_tan"), ("duc", "P"))]
    delta = pd.DataFrame([row for a, b in comparisons for row in bootstrap(frame, a, b)]).round(2)
    delta.to_csv(out / "delta_ci.csv", index=False)
    print(delta.to_string(index=False))
    if args.limit is None:  # xác nhận DEV chỉ có nghĩa khi đã chấm đủ EVAL
        confirm_on_dev()


if __name__ == "__main__":
    main()
