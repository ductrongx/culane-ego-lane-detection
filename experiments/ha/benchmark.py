"""Benchmark các phương pháp tìm hai biên làn trong nhóm, cùng dữ liệu, cùng thước đo, cùng máy.

Phương pháp:
  Ha_B  — Hough (đường thẳng) trên điểm tâm vạch                   [src/ha/baseline.py]
  Ha_P  — hyperbol Kluge + RANSAC, neo Hough                        [src/ha/proposed.py]
  Duc_B0 / Duc_B1 / Duc_P — bản của Đức (thẳng / parabol / parabol ghép + cổng) [src/lane_curvature/]
Tham số: Ha_P dùng selected_params.json khoá trên DEV của CÙNG bộ dữ liệu; Duc_P dùng PConfig mặc định
(λ = 2, min_gain = 0.018 — cấu hình Đức khoá trên DEV của data_2, không chỉnh lại cho data_ha).

Chạy:  python experiments/ha/benchmark.py
Ra:    experiments/outputs/ha/benchmark/ {per_image.csv, benchmark.csv, benchmark.md, benchmark.png, benchmark_lines.png}
"""
import time

import cv2

from shared import (OUT_ROOT, ROOT, TIER_VI, TIERS, hough_baseline, hyperbola_ransac, np, pd, plt, read_config,
                    save_fig)
from ha.proposed import calibrate_hood
from lane_curvature import PConfig, b0, b1, observe, proposed
from lane_curvature.data import load_samples
from lane_curvature.features import ROWS
from lane_curvature.metrics import lane_metrics

VISIBLE = ROWS <= 270   # 12 hàng có thể thấy vạch; 275–320 nằm dưới nắp ca-pô (nhãn là nét vẽ nối dài)

DATASETS = {
    "data_2 (vạch ≥ 22%)": (ROOT / "data_2" / "manifest.csv", OUT_ROOT / "e2" / "selected_params.json"),
    "data_ha (vạch rõ ≥ 50%)": (ROOT / "data_ha" / "manifest.csv",
                                ROOT / "experiments" / "outputs" / "ha_clear" / "e2" / "selected_params.json"),
}
ORDER = ["Ha_B", "Ha_B+hood", "Ha_P", "Duc_B0", "Duc_B1", "Duc_P"]
COLORS = {"Ha_B": "#ff9f40", "Ha_B+hood": "#ffd280", "Ha_P": "#3ddc6a", "Duc_B0": "#9aa5b1", "Duc_B1": "#c39bd3",
          "Duc_P": "#4c78a8"}
BINS = [0, 1.5, 3.5, 6, 10, np.inf]           # độ vồng nhãn (px), giống E4


def plot_lines(frame, path):
    """Biểu đồ đường: Acc@5 theo độ vồng nhãn, mỗi phương pháp một đường, mỗi bộ dữ liệu một ô.
    Đọc: đường đi xuống khi đường cong tăng; đường càng phẳng (giảm ít) thì phương pháp càng bền với độ cong."""
    labels = [f"{a:g}–{b:g}" if np.isfinite(b) else f"≥ {a:g}" for a, b in zip(BINS[:-1], BINS[1:])]
    datasets = list(dict.fromkeys(frame.dataset))
    fig, axes = plt.subplots(1, len(datasets), figsize=(7.5 * len(datasets), 4.6), sharey=True)
    for ax, ds in zip(np.atleast_1d(axes), datasets):
        f = frame[frame.dataset == ds].copy()
        f["bin"] = pd.cut(f.sagitta_px, BINS, right=False, labels=labels)
        acc = f.pivot_table(index="bin", columns="method", values="acc5", observed=False) * 100
        n = f[f.method == ORDER[0]].groupby("bin", observed=False).size()
        x = np.arange(len(labels))
        for m in ORDER:
            main = m in ("Ha_B", "Ha_P")
            ax.plot(x, acc[m].reindex(labels), "o-", color=COLORS[m], lw=2.6 if main else 1.3,
                    ms=6 if main else 4, alpha=1 if main else .8, label=m, zorder=3 if main else 2)
        ax.set_xticks(x, [f"{l}\n({n.get(l, 0)} ảnh)" for l in labels])
        ax.set_xlabel("Độ vồng nhãn (px) — đường càng cong →")
        ax.set_title(ds)
        ax.grid(alpha=.3)
    np.atleast_1d(axes)[0].set_ylabel("Acc@5 (%) trên EVAL")
    np.atleast_1d(axes)[0].legend(fontsize=8, loc="lower left")
    fig.suptitle("Benchmark EVAL — độ chính xác khi đường cong tăng (đường đậm: baseline Hough và P của Hà)")
    save_fig(fig, path)


def run_dataset(samples, ha_cfg):
    rows = []
    for s in samples:
        image = s.read_image()
        preds, ms = {}, {}
        t = time.perf_counter()
        preds["Ha_B"] = hough_baseline(image)
        ms["Ha_B"] = time.perf_counter() - t
        preds["Ha_B+hood"] = calibrate_hood(preds["Ha_B"], ha_cfg.hood_alpha, ha_cfg.hood_beta)
        ms["Ha_B+hood"] = ms["Ha_B"]
        t = time.perf_counter()
        preds["Ha_P"] = hyperbola_ransac(image, cfg=ha_cfg)
        ms["Ha_P"] = time.perf_counter() - t
        t = time.perf_counter()
        obs = observe(image)                       # bước chung của 3 phương pháp Đức, tính một lần
        t_obs = time.perf_counter() - t
        for name, fn in (("Duc_B0", b0), ("Duc_B1", b1), ("Duc_P", lambda o: proposed(o, PConfig()).x)):
            t = time.perf_counter()
            preds[name] = fn(obs)
            ms[name] = t_obs + time.perf_counter() - t
        for name in ORDER:
            err = np.abs(preds[name] - s.truth)
            ok = np.where(np.isfinite(err), err <= 5, False)
            rows.append(dict(source=s.source, clip=s.clip, tier=s.tier, sagitta_px=s.sagitta, method=name,
                             ms=1000 * ms[name],
                             acc5_visible=float(ok[:, VISIBLE].mean()), **lane_metrics(s.truth, preds[name])))
    return pd.DataFrame(rows)


def main():
    import sys
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    cv2.setNumThreads(1)
    out = OUT_ROOT / "benchmark"
    out.mkdir(parents=True, exist_ok=True)
    frames, tables = [], []
    for ds_name, (manifest, params) in DATASETS.items():
        if not manifest.is_file():
            print(f"[!] Bỏ qua {ds_name}: không có {manifest}")
            continue
        samples = load_samples(manifest, "eval")
        print(f"{ds_name}: {len(samples)} ảnh EVAL", flush=True)
        f = run_dataset(samples, read_config(params)).assign(dataset=ds_name)
        frames.append(f)
        acc = f.pivot_table(index="method", columns="tier", values="acc5")[list(TIERS)] * 100
        acc["Tất cả"] = f.groupby("method").acc5.mean() * 100
        acc["Hàng nhìn thấy"] = f.groupby("method").acc5_visible.mean() * 100
        acc["MAE@50 (px)"] = f.groupby("method").mae_cap50.mean()
        acc["ms/ảnh"] = f.groupby("method").ms.mean()
        acc = acc.reindex(ORDER).rename(columns=TIER_VI)
        acc.insert(0, "Bộ dữ liệu", f"{ds_name} · {len(samples)} ảnh")
        tables.append(acc)
    frame = pd.concat(frames, ignore_index=True)
    frame.to_csv(out / "per_image.csv", index=False)
    table = pd.concat(tables)
    table.round(2).to_csv(out / "benchmark.csv")

    lines = ["| Bộ dữ liệu | Phương pháp | Gần thẳng | Cong nhẹ | Cong rõ | Tất cả | Hàng nhìn thấy 215–270 | MAE@50 (px) | ms/ảnh |",
             "|---|---|---|---|---|---|---|---|---|"]
    for method, r in table.iterrows():
        lines.append(f"| {r['Bộ dữ liệu']} | {method} | {r['Gần thẳng']:.2f} | {r['Cong nhẹ']:.2f} | {r['Cong rõ']:.2f} "
                     f"| {r['Tất cả']:.2f} | {r['Hàng nhìn thấy']:.2f} | {r['MAE@50 (px)']:.2f} | {r['ms/ảnh']:.1f} |")
    (out / "benchmark.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))

    fig, axes = plt.subplots(1, len(tables), figsize=(7 * len(tables), 4), sharey=True)
    colors = COLORS
    for ax, t in zip(np.atleast_1d(axes), tables):
        x = np.arange(3)
        for k, m in enumerate(ORDER):
            ax.bar(x + (k - 2.5) * .14, t.loc[m, [TIER_VI[v] for v in TIERS]], .14, color=colors[m], label=m)
        ax.set_xticks(x, [TIER_VI[v] for v in TIERS])
        ax.set_title(t["Bộ dữ liệu"].iloc[0])
        ax.grid(axis="y", alpha=.3)
    np.atleast_1d(axes)[0].set_ylabel("Acc@5 (%)")
    np.atleast_1d(axes)[0].legend(fontsize=8)
    fig.suptitle("Benchmark EVAL — cùng thước đo Acc@5")
    save_fig(fig, out / "benchmark.png")
    plot_lines(frame, out / "benchmark_lines.png")


if __name__ == "__main__":
    main()
