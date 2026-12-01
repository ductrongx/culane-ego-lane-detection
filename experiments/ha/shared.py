"""Phần dùng chung cho E1–E4 của Hà (Hough vs hyperbol RANSAC trên CULane data_2).

Dữ liệu, cách đọc nhãn và thước đo (Acc@5, MAE@50) dùng chung với bản của Đức (`lane_curvature.data`,
`lane_curvature.metrics`) để các phiên bản trong nhóm so được với nhau.
"""
import argparse
import json
import sys
from dataclasses import asdict, replace
from functools import partial
from multiprocessing import Pool
from pathlib import Path

import cv2
import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
from matplotlib import pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from ha.baseline import hough_baseline  # noqa: E402
from ha.proposed import HyperbolaConfig, hyperbola_ransac  # noqa: E402
from lane_curvature.data import SCREENED, TIERS, load_samples  # noqa: E402
from lane_curvature.features import ROWS, SIZE  # noqa: E402
from lane_curvature.metrics import lane_metrics  # noqa: E402

OUT_ROOT = ROOT / "experiments" / "outputs" / "ha"
PARAMS_FILE = OUT_ROOT / "e2" / "selected_params.json"
COLORS = {"B": "#ff9f40", "P": "#3ddc6a", "truth": "#3ee5ff"}
TIER_VI = {"near_straight": "Gần thẳng", "mild_curve": "Cong nhẹ", "clear_curve": "Cong rõ"}


def arguments(experiment, split):
    parser = argparse.ArgumentParser(description=f"Hà — thí nghiệm {experiment.upper()} (Hough vs hyperbol RANSAC)")
    parser.add_argument("--manifest", type=Path, default=ROOT / "data_2" / "manifest.csv")
    parser.add_argument("--output-dir", type=Path, default=OUT_ROOT / experiment)
    parser.add_argument("--limit", type=int, help="chạy thử trên tối đa ngần này ảnh (chia đều 3 tầng)")
    parser.add_argument("--workers", type=int, default=6)
    if experiment != "e2":
        parser.add_argument("--params", type=Path, default=PARAMS_FILE, help="tham số P đã khoá ở E2 (DEV)")
    args = parser.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    args.output_dir.mkdir(parents=True, exist_ok=True)
    samples = load_samples(args.manifest, split, limit=args.limit)
    return args, samples


def read_config(path) -> HyperbolaConfig:
    """Tham số P khoá từ E2 trên DEV; chưa chạy E2 thì dùng mặc định và báo."""
    if path is None or not Path(path).is_file():
        print(f"[!] Chưa có {path} — dùng HyperbolaConfig mặc định. Hãy chạy E2 trước.")
        return HyperbolaConfig()
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    if payload["split"] != "dev":
        raise ValueError("Tham số của P phải được khoá trên DEV")
    fields = payload["parameters"]
    if "h_offsets" in fields:
        fields["h_offsets"] = tuple(fields["h_offsets"])
    return replace(HyperbolaConfig(), **fields)


def config_dict(cfg: HyperbolaConfig) -> dict:
    d = asdict(cfg)
    d["h_offsets"] = list(d["h_offsets"])
    return d


def methods_for(cfg: HyperbolaConfig, extra: dict | None = None) -> dict:
    """{tên: (hàm, kwargs)} — chỉ dùng hàm cấp module để chạy song song được."""
    methods = {"B": (hough_baseline, {}), "P": (hyperbola_ransac, {"cfg": cfg})}
    methods.update(extra or {})
    return methods


def _run_one(task):
    sample, methods, transform = task
    image = sample.read_image()
    truth = sample.truth
    if transform is not None:
        image, truth = transform(image, truth)
    rows = []
    for name, (fn, kwargs) in methods.items():
        pred = fn(image, **kwargs)
        rows.append(dict(source=sample.source, clip=sample.clip, split=sample.split, tier=sample.tier,
                         sagitta_px=sample.sagitta, visibility=sample.visibility, method=name,
                         **lane_metrics(truth, pred)))
    return rows


def run(samples, methods, workers=6, transform=None) -> pd.DataFrame:
    """Chạy mọi phương pháp trên mọi ảnh, trả 1 dòng / (ảnh, phương pháp)."""
    tasks = [(s, methods, transform) for s in samples]
    if workers <= 1:
        out = [r for t in tasks for r in _run_one(t)]
    else:
        with Pool(workers, initializer=cv2.setNumThreads, initargs=(1,)) as pool:
            out = [r for rows in pool.imap(_run_one, tasks, chunksize=4) for r in rows]
    return pd.DataFrame(out)


def summarize(frame: pd.DataFrame, groups=("tier", "method")) -> pd.DataFrame:
    g = frame.groupby(list(groups), sort=False, observed=True)
    return g.agg(images=("source", "size"), clips=("clip", "nunique"), acc5=("acc5", "mean"),
                 left_acc5=("left_acc5", "mean"), right_acc5=("right_acc5", "mean"),
                 mae_cap50=("mae_cap50", "mean"), missing=("missing", "mean")).reset_index()


def tier_table(frame: pd.DataFrame, value="acc5") -> pd.DataFrame:
    """Bảng tầng × phương pháp (%), thêm dòng 'Tất cả'."""
    t = frame.pivot_table(index="tier", columns="method", values=value, sort=False).reindex(list(TIERS))
    t.loc["all"] = frame.groupby("method")[value].mean()
    return 100 * t if value != "mae_cap50" else t


def save_summary(frame, out_dir):
    frame.to_csv(out_dir / "per_image.csv", index=False)
    summary = pd.concat([summarize(frame).assign(scope="all"),
                         summarize(frame[frame.visibility == SCREENED]).assign(scope="screened")], ignore_index=True)
    summary.to_csv(out_dir / "summary.csv", index=False)
    return summary


def draw_frame(ax, image, title=""):
    ax.imshow(cv2.cvtColor(image, cv2.COLOR_BGR2RGB))
    ax.set(xlim=(0, SIZE[0] - 1), ylim=(335, 175))
    ax.set_title(title, fontsize=9)
    ax.axis("off")


def draw_lanes(ax, curves, color, ls="-", lw=1.6, label=None):
    for i, lane in enumerate(curves):
        ax.plot(lane, ROWS, color=color, ls=ls, lw=lw, label=label if i == 0 else None)


def save_fig(fig, path):
    """Lưu hình; nếu file đang mở trong trình xem ảnh (Windows khoá file) thì lưu sang tên *_new.png và cảnh báo."""
    path = Path(path)
    try:
        fig.savefig(path, dpi=120, bbox_inches="tight")
    except OSError:
        alt = path.with_name(path.stem + "_new" + path.suffix)
        fig.savefig(alt, dpi=120, bbox_inches="tight")
        print(f"[!] {path.name} đang bị khoá (đang mở?) — đã lưu vào {alt.name}")
    plt.close(fig)


__all__ = ["COLORS", "OUT_ROOT", "PARAMS_FILE", "ROWS", "SCREENED", "TIERS", "TIER_VI", "HyperbolaConfig",
           "arguments", "config_dict", "draw_frame", "draw_lanes", "hough_baseline", "hyperbola_ransac",
           "methods_for", "np", "partial", "pd", "plt", "read_config", "replace", "run", "save_fig",
           "save_summary", "summarize", "tier_table"]
