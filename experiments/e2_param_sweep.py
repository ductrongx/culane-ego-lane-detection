"""
Thí nghiệm E2 — Khảo sát tham số phương pháp P (P_row) trên tập DEV.

Protocol + dự đoán khoá trước khi chạy: docs/E2_EXPERIMENT.md.

Tham số khảo sát (mỗi tham số >= 3 giá trị):
  - median_k : kích thước bộ lọc chiếu sáng (median giữ viền, P dùng illum="median")
  - win      : cửa sổ kết cấu σ_W
  - rel_thr  : ngưỡng tương đối σ_W / m(y)        } lưới đầy đủ 4×4 vì hai vế AND tương tác
  - fixed_thr: ngưỡng tuyệt đối σ_W               }

Dữ liệu (chỉ DEV):
  A: 393 ảnh có ổ gà + 200 ảnh không ổ gà, không bóng (cùng tập B2-T / A-1) → chọn tham số.
  B: 99 ảnh có ổ gà × {không bóng, soft k=0.4, sharp k=0.4} (cùng bóng/seed S-1) → ràng buộc bóng.

Đầu ra (experiments/outputs/e2/):
  per_image_A.csv, per_image_B.csv, summary.csv, tables.md, chosen_config.yaml,
  fig_sweep.png, fig_thr_grid.png, fig_steps_<tham số>_<ảnh>.png, fig_pipeline_chosen.png

Cách chạy:
    python experiments/e2_param_sweep.py [--quick] [--workers 6] [--write-config]
"""
import argparse
import sys
from itertools import product
from multiprocessing import Pool
from pathlib import Path

import cv2
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / "src", ROOT / "experiments" / "synthetic_shadow" / "code"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from pothole_shadow import RoadDataset  # noqa: E402
from pothole_shadow.evaluation.metrics import confusion, damage_error, scores_from_counts  # noqa: E402
from pothole_shadow.proposed import local_std, row_relative, texture_segment  # noqa: E402
from run_synthetic import make_shadow, shade_sample  # noqa: E402  (cùng bóng + seed với S-1, A-1)

# Điểm xuất phát = P_row trong docs/proposed_method_theory.md
BASE = dict(illum="median", median_k=15, win=31, rel_thr=2.0, fixed_thr=0.05)
GRID = {
    "median_k": [7, 15, 31, 61],
    "win": [15, 21, 31, 45, 61],
    "rel_thr": [1.5, 2.0, 2.5, 3.0],
    "fixed_thr": [0.03, 0.04, 0.05, 0.07],
}
PARAMS = list(GRID)
PARAM_LABELS = {
    "median_k": "median_k (bộ lọc chiếu sáng, px)",
    "win": "win (cửa sổ σ_W, px)",
    "rel_thr": "rel_thr (σ_W / m(y))",
    "fixed_thr": "fixed_thr (σ_W tuyệt đối)",
}
N_NO_POTHOLE = 200
SHADOW_K = 0.4
CONDITIONS = ["none", "soft", "sharp"]

# Luật chốt (docs/E2_EXPERIMENT.md §5)
KEEP_TOL_SHARP = 0.05   # độ giữ F1 bóng sharp không được thấp hơn điểm xuất phát quá mức này
CLEAN_TOL_PTS = 2.0     # % ảnh sạch không được thấp hơn điểm xuất phát quá mức này
MIN_GAIN = 0.005        # hơn điểm xuất phát < MIN_GAIN F1 thì giữ điểm xuất phát


# ----------------------------------------------------------------------------
# Cấu hình
# ----------------------------------------------------------------------------
def cfg_name(c: dict) -> str:
    return f"k{c['median_k']}_w{c['win']}_r{c['rel_thr']:g}_a{c['fixed_thr']:g}"


def build_configs() -> dict:
    """OFAT cho median_k, win quanh BASE + lưới 4×4 cho (rel_thr, fixed_thr). Trả {tên: tham số}."""
    cfgs = [{**BASE, "median_k": k} for k in GRID["median_k"]]
    cfgs += [{**BASE, "win": w} for w in GRID["win"]]
    cfgs += [{**BASE, "rel_thr": r, "fixed_thr": a} for r, a in product(GRID["rel_thr"], GRID["fixed_thr"])]
    return {cfg_name(c): c for c in cfgs}


# ----------------------------------------------------------------------------
# Dữ liệu (nạp lười trong từng tiến trình con)
# ----------------------------------------------------------------------------
_CACHE = {}


def dev_all():
    if "dev" not in _CACHE:
        _CACHE["dev"] = RoadDataset(split="dev")
    return _CACHE["dev"]


def dev_pot():
    if "pot" not in _CACHE:
        _CACHE["pot"] = RoadDataset(split="dev", only_potholes=True)
    return _CACHE["pot"]


def set_a_indices(quick: bool):
    """Mọi ảnh DEV có ổ gà + N_NO_POTHOLE ảnh DEV không ổ gà (seed 0) — giống load_dev_samples của B2-T."""
    df = dev_all().df
    has = df["has_pothole"] == True  # noqa: E712
    pot = df.index[has].tolist()
    clean = df.index[~has].to_series().sample(N_NO_POTHOLE, random_state=0).tolist()
    if quick:
        pot, clean = pot[::20], clean[::20]
    return pot + clean


def set_b_indices(quick: bool):
    """(chỉ số trong dev_pot, thứ tự i dùng làm seed bóng) cho 99 ảnh: mỗi ảnh thứ 4, như S-1."""
    idx = list(range(0, len(dev_pot()), 4))
    pairs = list(enumerate(idx))
    return pairs[::10] if quick else pairs


def get_b_sample(ds_idx: int, i: int, cond: str):
    s = dev_pot()[ds_idx]
    return s if cond == "none" else shade_sample(s, *make_shadow(s, i, cond), SHADOW_K)


# ----------------------------------------------------------------------------
# Đánh giá
# ----------------------------------------------------------------------------
def score(pred: np.ndarray, s) -> dict:
    road = s.lane_mask > 0
    gt = s.pothole_mask > 0
    cm = confusion(pred, s.pothole_mask, s.lane_mask)
    road_px = max(int(road.sum()), 1)
    sh = (s.shadow_mask > 0) if s.shadow_mask is not None else np.zeros_like(road)
    return {
        "has_pothole": bool((gt & road).any()),
        "tp": cm["tp"], "fp": cm["fp"], "fn": cm["fn"], "road_px": road_px,
        "fp_in_shadow": int(np.count_nonzero(pred & ~gt & road & sh)),
        "damage_err": damage_error(pred, s.pothole_mask, s.lane_mask),
        "pred_empty": not bool((pred & road).any()),
        "fp_road_pct": 100.0 * cm["fp"] / road_px,
    }


def run_configs(s, configs: dict) -> list:
    rgb = cv2.cvtColor(s.image_bgr, cv2.COLOR_BGR2RGB)
    rows = [{"config": "empty", **{p: np.nan for p in PARAMS}, **score(np.zeros(s.lane_mask.shape, bool), s)}]
    for name, c in configs.items():
        pred = texture_segment(rgb, s.lane_mask, **c)
        rows.append({"config": name, **{p: c[p] for p in PARAMS}, **score(pred, s)})
    return rows


def task_a(args):
    ds_idx, configs = args
    s = dev_all()[ds_idx]
    return [{"sample_id": s.sample_id, **r} for r in run_configs(s, configs)]


def task_b(args):
    ds_idx, i, cond, configs = args
    s = get_b_sample(ds_idx, i, cond)
    return [{"sample_id": s.sample_id, "condition": cond, **r} for r in run_configs(s, configs)]


def run_pool(fn, tasks, workers):
    if workers <= 1:
        return pd.DataFrame([r for t in tasks for r in fn(t)])
    with Pool(workers) as pool:
        return pd.DataFrame([r for rows in pool.imap_unordered(fn, tasks, chunksize=2) for r in rows])


def evaluate_all(configs: dict, quick: bool, workers: int, with_b: bool = True):
    tasks_a = [(i, configs) for i in set_a_indices(quick)]
    per_a = run_pool(task_a, tasks_a, workers)
    per_b = pd.DataFrame()
    if with_b:
        tasks_b = [(d, i, c, configs) for (i, d) in set_b_indices(quick) for c in CONDITIONS]
        per_b = run_pool(task_b, tasks_b, workers)
    return per_a, per_b


def summarize(per_a: pd.DataFrame, per_b: pd.DataFrame) -> pd.DataFrame:
    """1 dòng / cấu hình: chỉ số trên A (chọn) + chỉ số dưới bóng nhân tạo trên B (ràng buộc)."""
    rows = []
    for name, g in per_a.groupby("config", sort=False):
        pot, clean = g[g.has_pothole], g[~g.has_pothole]
        sc = scores_from_counts(pot.tp.sum(), pot.fp.sum(), pot.fn.sum())
        row = {"config": name, **{p: g[p].iloc[0] for p in PARAMS},
               "precision": sc["precision"], "recall": sc["recall"], "f1": sc["f1"], "iou": sc["iou"],
               "damage_err": pot.damage_err.mean(),
               "clean_pct": 100.0 * clean.pred_empty.mean() if len(clean) else np.nan,
               "fp_road_pct_clean": clean.fp_road_pct.mean() if len(clean) else np.nan}
        if not per_b.empty:
            gb = per_b[per_b.config == name]
            for cond in CONDITIONS:
                gc = gb[gb.condition == cond]
                row[f"f1_{cond}"] = scores_from_counts(gc.tp.sum(), gc.fp.sum(), gc.fn.sum())["f1"]
                row[f"shfp_{cond}"] = 100.0 * gc.fp_in_shadow.sum() / gc.road_px.sum()
            for cond in ("soft", "sharp"):
                row[f"keep_{cond}"] = row[f"f1_{cond}"] / row["f1_none"] if row["f1_none"] > 0 else np.nan
        rows.append(row)
    return pd.DataFrame(rows)


# ----------------------------------------------------------------------------
# Luật chốt
# ----------------------------------------------------------------------------
def admissible(summ: pd.DataFrame, base_row: pd.Series) -> pd.Series:
    ok = summ["clean_pct"] >= base_row["clean_pct"] - CLEAN_TOL_PTS
    if "keep_sharp" in summ:
        ok &= summ["keep_sharp"] >= base_row["keep_sharp"] - KEEP_TOL_SHARP
    return ok


def pick(summ: pd.DataFrame, cand_names, base_name) -> str:
    """Trong các cấu hình ứng viên: lấy F1 cao nhất thoả ràng buộc; hơn BASE < MIN_GAIN thì giữ BASE."""
    s = summ.set_index("config")
    base_row = s.loc[base_name]
    cand = s.loc[list(cand_names)]
    cand = cand[admissible(cand, base_row)]
    if cand.empty:
        return base_name
    best = cand["f1"].idxmax()
    return best if cand.loc[best, "f1"] - base_row["f1"] >= MIN_GAIN else base_name


def choose(summ: pd.DataFrame) -> dict:
    """Trả {"per_param": {tham số: giá trị}, "combined": cấu hình ghép}; lý do ghi trong log."""
    base = cfg_name(BASE)
    s = summ.set_index("config")
    chosen = dict(BASE)
    ofat = {
        "median_k": [cfg_name({**BASE, "median_k": k}) for k in GRID["median_k"]],
        "win": [cfg_name({**BASE, "win": w}) for w in GRID["win"]],
    }
    for p, names in ofat.items():
        chosen[p] = s.loc[pick(summ, names, base), p]
    thr_names = [cfg_name({**BASE, "rel_thr": r, "fixed_thr": a}) for r, a in product(GRID["rel_thr"], GRID["fixed_thr"])]
    best_thr = pick(summ, thr_names, base)
    chosen["rel_thr"], chosen["fixed_thr"] = s.loc[best_thr, "rel_thr"], s.loc[best_thr, "fixed_thr"]
    chosen["median_k"], chosen["win"] = int(chosen["median_k"]), int(chosen["win"])
    chosen["rel_thr"], chosen["fixed_thr"] = float(chosen["rel_thr"]), float(chosen["fixed_thr"])
    return chosen


# ----------------------------------------------------------------------------
# Bảng
# ----------------------------------------------------------------------------
TABLE_COLS = ["precision", "recall", "f1", "damage_err", "clean_pct", "fp_road_pct_clean",
              "f1_none", "f1_soft", "f1_sharp", "keep_soft", "keep_sharp", "shfp_soft", "shfp_sharp"]
TABLE_HEAD = ["P", "R", "F1", "Sai số %hh", "% ảnh sạch", "% tô nhầm (sạch)",
              "F1 B-none", "F1 soft", "F1 sharp", "Giữ soft", "Giữ sharp", "Tô nhầm bóng soft", "Tô nhầm bóng sharp"]


def md_table(df: pd.DataFrame, key_cols, key_head) -> str:
    cols = [c for c in TABLE_COLS if c in df]
    head = key_head + [TABLE_HEAD[TABLE_COLS.index(c)] for c in cols]
    lines = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    for _, r in df.iterrows():
        keys = ["empty" if pd.isna(r[k]) else f"{r[k]:g}" for k in key_cols]
        vals = [f"{r[c]:.3f}" if c not in ("clean_pct", "damage_err", "fp_road_pct_clean", "shfp_soft", "shfp_sharp")
                else f"{r[c]:.2f}" for c in cols]
        lines.append("| " + " | ".join(keys + vals) + " |")
    return "\n".join(lines)


def param_slice(summ: pd.DataFrame, p: str) -> pd.DataFrame:
    """Các dòng OFAT của tham số p (các tham số khác = BASE), sắp theo giá trị."""
    m = np.ones(len(summ), bool)
    for q in PARAMS:
        if q != p:
            m &= np.isclose(summ[q].astype(float), float(BASE[q]))
    return summ[m].sort_values(p)


def write_tables(summ: pd.DataFrame, chosen: dict, out: Path):
    parts = [f"# E2 — bảng chỉ số (tự sinh)\n\nĐiểm xuất phát: `{cfg_name(BASE)}`. Cấu hình chốt: `{cfg_name(chosen)}`.\n"]
    for p in PARAMS:
        parts.append(f"\n## {PARAM_LABELS[p]} (các tham số khác = điểm xuất phát)\n")
        parts.append(md_table(param_slice(summ, p), [p], [p]))
    grid = summ.dropna(subset=["rel_thr"]).copy()
    grid = grid[np.isclose(grid.median_k, BASE["median_k"]) & np.isclose(grid.win, BASE["win"])]
    parts.append("\n\n## Lưới ngưỡng rel_thr × fixed_thr\n")
    parts.append(md_table(grid.sort_values(["rel_thr", "fixed_thr"]), ["rel_thr", "fixed_thr"], ["rel_thr", "fixed_thr"]))
    parts.append("\n\n## Mốc\n")
    parts.append(md_table(summ[summ.config.isin(["empty", cfg_name(chosen)])], ["median_k", "win", "rel_thr", "fixed_thr"],
                          ["median_k", "win", "rel_thr", "fixed_thr"]))
    (out / "tables.md").write_text("\n".join(parts) + "\n", encoding="utf-8")


def write_config_yaml(chosen: dict, summ: pd.DataFrame, path: Path):
    r = summ.set_index("config").loc[cfg_name(chosen)]
    text = f"""# Cấu hình đã chốt sau E2 (docs/E2_EXPERIMENT.md) — dùng cho E3 và E4.
# Chỉ số trên DEV (393 ảnh có ổ gà + 200 ảnh không ổ gà, không bóng):
#   P = {r.precision:.3f}, R = {r.recall:.3f}, F1 = {r.f1:.3f}, % ảnh sạch = {r.clean_pct:.1f}
proposed:
  method: texture_segment          # src/pothole_shadow/proposed/texture_seg.py
  illum: {chosen['illum']}
  median_k: {chosen['median_k']}
  win: {chosen['win']}
  rel_thr: {chosen['rel_thr']:g}
  fixed_thr: {chosen['fixed_thr']:g}
  blur_ksize: 3                    # mặc định của texture_segment, không khảo sát ở E2
  open_ksize: 7                    # hậu xử lý chung với baseline
  close_ksize: 7
  min_area: 300
"""
    path.write_text(text, encoding="utf-8")


# ----------------------------------------------------------------------------
# Hình
# ----------------------------------------------------------------------------
def plot_sweep(summ: pd.DataFrame, chosen: dict, out_path: Path):
    has_b = "f1_sharp" in summ
    fig, axes = plt.subplots(2, 4, figsize=(18, 7.5))
    for j, p in enumerate(PARAMS):
        d = param_slice(summ, p)
        x = d[p].astype(float)
        ax = axes[0, j]
        ax.plot(x, d.precision, "o-", label="Precision (A)", color="#1f77b4")
        ax.plot(x, d.recall, "s-", label="Recall (A)", color="#2ca02c")
        ax.plot(x, d.f1, "D-", label="F1 (A)", color="black", lw=2.2)
        if has_b:
            ax.plot(x, d.f1_sharp, "v--", label="F1 bóng sharp k=0.4 (B)", color="#d62728")
            ax.plot(x, d.f1_soft, "^--", label="F1 bóng soft k=0.4 (B)", color="#ff7f0e")
        ax.axvline(float(chosen[p]), color="gray", ls=":", lw=1.5)
        ax.set_title(PARAM_LABELS[p], fontsize=10)
        ax.set_ylim(0, max(0.6, float(d[["precision", "recall"]].max().max()) + 0.05))
        ax.grid(alpha=0.3)
        ax2 = axes[1, j]
        ax2.plot(x, d.clean_pct, "o-", color="#9467bd", label="% ảnh không ổ gà để trống (A)")
        if has_b:
            ax2.plot(x, d.shfp_sharp * 10, "v--", color="#d62728", label="% tô nhầm trong bóng sharp ×10 (B)")
        ax2.plot(x, d.damage_err * 10, "s:", color="#8c564b", label="Sai số % hư hỏng ×10 (A)")
        ax2.axvline(float(chosen[p]), color="gray", ls=":", lw=1.5)
        ax2.set_xlabel(p)
        ax2.grid(alpha=0.3)
    axes[0, 0].legend(fontsize=8, loc="upper left")
    axes[1, 0].legend(fontsize=8, loc="upper left")
    fig.suptitle("E2 — khảo sát một tham số một lần quanh điểm xuất phát (đường chấm xám = giá trị chốt)", fontsize=12)
    fig.tight_layout()
    fig.savefig(out_path, dpi=120)
    plt.close(fig)


def plot_thr_grid(summ: pd.DataFrame, out_path: Path):
    g = summ.dropna(subset=["rel_thr"])
    g = g[np.isclose(g.median_k, BASE["median_k"]) & np.isclose(g.win, BASE["win"])]
    metrics = [("f1", "F1 (A)"), ("clean_pct", "% ảnh sạch (A)")]
    if "f1_sharp" in g:
        metrics.append(("f1_sharp", "F1 bóng sharp (B)"))
    fig, axes = plt.subplots(1, len(metrics), figsize=(5.2 * len(metrics), 4.3))
    for ax, (m, title) in zip(np.atleast_1d(axes), metrics):
        piv = g.pivot_table(index="rel_thr", columns="fixed_thr", values=m)
        im = ax.imshow(piv.values, cmap="viridis", aspect="auto", origin="lower")
        ax.set_xticks(range(piv.shape[1]), [f"{v:g}" for v in piv.columns])
        ax.set_yticks(range(piv.shape[0]), [f"{v:g}" for v in piv.index])
        ax.set_xlabel("fixed_thr")
        ax.set_ylabel("rel_thr")
        ax.set_title(title)
        fmt = "{:.1f}" if m == "clean_pct" else "{:.3f}"
        vmax = np.nanmax(piv.values)
        for (yi, xi), v in np.ndenumerate(piv.values):
            ax.text(xi, yi, fmt.format(v), ha="center", va="center", fontsize=8,
                    color="black" if v > 0.6 * vmax else "white")
        fig.colorbar(im, ax=ax, fraction=0.046)
    fig.suptitle(f"Lưới ngưỡng (median_k={BASE['median_k']}, win={BASE['win']})")
    fig.tight_layout()
    fig.savefig(out_path, dpi=120)
    plt.close(fig)


def overlay(rgb, pred, s):
    """Xanh lá = tô đúng, đỏ = tô nhầm, vàng = bỏ sót, viền xanh dương = mép bóng, ngoài mặt đường làm tối."""
    road = s.lane_mask > 0
    gt = (s.pothole_mask > 0) & road
    out = rgb.astype(np.float32).copy()
    out[~road] *= 0.35
    for m, col in ((pred & gt, (0, 255, 0)), (pred & ~gt & road, (255, 0, 0)), (~pred & gt, (255, 255, 0))):
        out[m] = 0.45 * out[m] + 0.55 * np.array(col, np.float32)
    out = out.clip(0, 255).astype(np.uint8)
    if s.shadow_mask is not None:
        cnts, _ = cv2.findContours((s.shadow_mask > 0).astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
        cv2.drawContours(out, cnts, -1, (0, 120, 255), 2)
    return out


def show_float(ax, x, road, title, vmin=None, vmax=None, cmap="gray"):
    v = x[road]
    lo = np.percentile(v, 1) if vmin is None else vmin
    hi = np.percentile(v, 99) if vmax is None else vmax
    img = np.where(road, x, lo)
    ax.imshow(img, cmap=cmap, vmin=lo, vmax=hi)
    ax.set_title(title, fontsize=8)
    ax.axis("off")


def steps_of(s, cfg):
    """Chạy texture_segment(return_steps=True) và bổ sung bản đồ tỉ số σ_W/m(y) (tính lại đúng như bên trong P)."""
    rgb = cv2.cvtColor(s.image_bgr, cv2.COLOR_BGR2RGB)
    res = texture_segment(rgb, s.lane_mask, **cfg, return_steps=True)
    road = s.lane_mask > 0
    sw = local_std(res.steps["illum_out"], road, cfg["win"])
    res.steps["sw_raw"] = sw
    res.steps["ratio"] = row_relative(sw, road)
    return rgb, road, res


def image_f1(pred, s):
    cm = confusion(pred, s.pothole_mask, s.lane_mask)
    return scores_from_counts(cm["tp"], cm["fp"], cm["fn"])["f1"]


def plot_steps_param(s, tag, p, out_path: Path):
    """Hàng = giá trị của p (tham số khác = BASE); cột = các bước trung gian của P."""
    vals = GRID[p]
    cols = ["g = ln I − median_k(ln I)", "σ_W", "σ_W / m(y)", "mặt nạ thô (2 vế AND)", "sau hậu xử lý"]
    fig, axes = plt.subplots(len(vals), len(cols), figsize=(3.4 * len(cols), 2.3 * len(vals)))
    for i, v in enumerate(vals):
        cfg = {**BASE, p: v}
        rgb, road, res = steps_of(s, cfg)
        st = res.steps
        show_float(axes[i, 0], st["illum_out"], road, f"{p}={v:g} · {cols[0]}")
        show_float(axes[i, 1], st["sw_raw"], road, f"{cols[1]} (0..0.15)", 0.0, 0.15, "magma")
        show_float(axes[i, 2], st["ratio"], road, f"{cols[2]} (0..4)", 0.0, 4.0, "magma")
        axes[i, 3].imshow(st["raw_mask"], cmap="gray")
        axes[i, 3].set_title(f"{cols[3]} · {100 * res.info['raw_fraction']:.1f}% mặt đường", fontsize=8)
        axes[i, 3].axis("off")
        axes[i, 4].imshow(overlay(rgb, res.mask, s))
        axes[i, 4].set_title(f"{cols[4]} · F1 ảnh = {image_f1(res.mask, s):.2f}", fontsize=8)
        axes[i, 4].axis("off")
    fig.suptitle(f"E2 — ảnh trung gian theo {PARAM_LABELS[p]} · ảnh {tag}: {s.sample_id}\n"
                 "Xanh lá = tô đúng · Đỏ = tô nhầm · Vàng = bỏ sót · Viền xanh dương = mép bóng", fontsize=10)
    fig.tight_layout()
    fig.savefig(out_path, dpi=100)
    plt.close(fig)


def plot_pipeline(samples, cfg, out_path: Path):
    """Mỗi hàng = một ảnh đại diện; cột = toàn bộ bước của P với cấu hình chốt."""
    cols = ["Ảnh vào + nhãn", "① xám (I)", "② g (khử chiếu sáng)", "③ σ_W", "③ σ_W / m(y)",
            "③ mặt nạ thô", "④ mở", "④ đóng", "④ kết quả"]
    fig, axes = plt.subplots(len(samples), len(cols), figsize=(2.9 * len(cols), 2.2 * len(samples)))
    axes = np.atleast_2d(axes)
    for i, (tag, s) in enumerate(samples):
        rgb, road, res = steps_of(s, cfg)
        st = res.steps
        gt_img = rgb.copy()
        cnts, _ = cv2.findContours((s.pothole_mask > 0).astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
        cv2.drawContours(gt_img, cnts, -1, (0, 255, 0), 2)
        axes[i, 0].imshow(gt_img)
        axes[i, 0].set_title(f"{tag}", fontsize=8)
        axes[i, 1].imshow(st["gray"], cmap="gray")
        show_float(axes[i, 2], st["illum_out"], road, cols[2])
        show_float(axes[i, 3], st["sw_raw"], road, cols[3], 0.0, 0.15, "magma")
        show_float(axes[i, 4], st["ratio"], road, cols[4], 0.0, 4.0, "magma")
        for j, key in ((5, "raw_mask"), (6, "post_open"), (7, "post_close")):
            axes[i, j].imshow(st[key], cmap="gray")
        axes[i, 8].imshow(overlay(rgb, res.mask, s))
        axes[i, 8].set_title(f"F1 ảnh = {image_f1(res.mask, s):.2f}", fontsize=8)
        for j in range(len(cols)):
            axes[i, j].axis("off")
            if i == 0 and j not in (0, 8):
                axes[i, j].set_title(cols[j], fontsize=8)
            elif i == 0 and j == 8:
                axes[i, j].set_title(f"{cols[8]} · F1 ảnh = {image_f1(res.mask, s):.2f}", fontsize=8)
    fig.suptitle(f"P với cấu hình chốt {cfg_name(cfg)} — các bước trung gian", fontsize=11)
    fig.tight_layout()
    fig.savefig(out_path, dpi=100)
    plt.close(fig)


def representative_samples(quick: bool):
    """Chọn theo luật, không theo kết quả: ổ gà cỡ trung vị và cỡ phân vị 90 (diện tích GT) trong tập B,
    và chính ảnh trung vị đó phủ bóng sharp k=0.4."""
    pairs = set_b_indices(quick)
    areas = []
    for i, d in pairs:
        s = dev_pot()[d]
        areas.append(int(np.count_nonzero((s.pothole_mask > 0) & (s.lane_mask > 0))))
    order = np.argsort(areas)
    i_med = pairs[order[len(order) // 2]]
    i_big = pairs[order[int(0.9 * (len(order) - 1))]]
    return [
        ("median", get_b_sample(i_med[1], i_med[0], "none")),
        ("large", get_b_sample(i_big[1], i_big[0], "none")),
        ("sharp_shadow", get_b_sample(i_med[1], i_med[0], "sharp")),
    ]


# ----------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    ap.add_argument("--output-dir", default=str(ROOT / "experiments" / "outputs" / "e2"))
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--quick", action="store_true", help="chạy thử trên ~1/20 tập A và ~1/10 tập B")
    ap.add_argument("--no-synthetic", action="store_true", help="bỏ tập B (bóng nhân tạo)")
    ap.add_argument("--write-config", action="store_true", help="ghi cấu hình chốt vào configs/default.yaml")
    args = ap.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")   # console Windows mặc định cp1252, không in được tiếng Việt
    out = Path(args.output_dir)
    out.mkdir(parents=True, exist_ok=True)
    pd.set_option("display.width", 250)

    configs = build_configs()
    print(f"[E2] {len(configs)} cấu hình × tập A ({len(set_a_indices(args.quick))} ảnh)"
          + ("" if args.no_synthetic else f" + tập B ({len(set_b_indices(args.quick))} ảnh × {len(CONDITIONS)} điều kiện)"))
    per_a, per_b = evaluate_all(configs, args.quick, args.workers, with_b=not args.no_synthetic)
    summ = summarize(per_a, per_b)

    chosen = dict(BASE)
    for _ in range(2):   # ghép giá trị đã chọn; nếu cấu hình ghép chưa chạy thì chạy rồi so lại (luật 4)
        chosen = choose(summ)
        name = cfg_name(chosen)
        if name in set(summ.config):
            break
        print(f"[E2] chạy thêm cấu hình ghép {name}")
        a2, b2 = evaluate_all({name: chosen}, args.quick, args.workers, with_b=not args.no_synthetic)
        a2, b2 = a2[a2.config != "empty"], (b2[b2.config != "empty"] if not b2.empty else b2)
        per_a, per_b = pd.concat([per_a, a2], ignore_index=True), pd.concat([per_b, b2], ignore_index=True)
        summ = summarize(per_a, per_b)
        s = summ.set_index("config")
        single = [n for n in configs if sum(not np.isclose(float(configs[n][p]), float(BASE[p])) for p in PARAMS) > 0]
        best_single = pick(summ, single, cfg_name(BASE))
        if s.loc[name, "f1"] < s.loc[best_single, "f1"] or not admissible(s.loc[[name]], s.loc[cfg_name(BASE)]).iloc[0]:
            print(f"[E2] cấu hình ghép kém hơn thay đổi đơn lẻ tốt nhất {best_single} → lấy thay đổi đơn lẻ")
            chosen = configs[best_single] if best_single in configs else dict(BASE)
        break

    per_a.to_csv(out / "per_image_A.csv", index=False)
    if not per_b.empty:
        per_b.to_csv(out / "per_image_B.csv", index=False)
    summ.sort_values("f1", ascending=False).to_csv(out / "summary.csv", index=False)
    write_tables(summ, chosen, out)
    write_config_yaml(chosen, summ, out / "chosen_config.yaml")
    if args.write_config:
        write_config_yaml(chosen, summ, ROOT / "configs" / "default.yaml")

    cols = ["config"] + [c for c in TABLE_COLS if c in summ]
    print(summ.sort_values("f1", ascending=False)[cols].round(3).to_string(index=False))
    print(f"\n[E2] Điểm xuất phát: {cfg_name(BASE)} · Cấu hình chốt: {cfg_name(chosen)}")

    print("[E2] vẽ hình ...")
    plot_sweep(summ, chosen, out / "fig_sweep.png")
    plot_thr_grid(summ, out / "fig_thr_grid.png")
    reps = representative_samples(args.quick)
    for p in PARAMS:
        for tag, s in reps:
            if tag == "large" and p in ("rel_thr", "fixed_thr"):
                continue
            plot_steps_param(s, tag, p, out / f"fig_steps_{p}_{tag}.png")
    plot_pipeline(reps, chosen, out / "fig_pipeline_chosen.png")
    print(f"[E2] xong → {out}")


if __name__ == "__main__":
    main()
