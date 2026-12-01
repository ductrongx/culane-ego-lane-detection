"""E2 (Hà) — khảo sát và khoá tham số của P trên DEV (600 ảnh), xuất ảnh trung gian từng bước.

Tham số khảo sát (mỗi tham số 3 giá trị, lưới đầy đủ 27 cấu hình):
  win_px   : nửa bề rộng cửa sổ trượt gom điểm vạch (px ảnh)
  win_rows : số hàng ảnh mỗi bước trượt
  ridge_k  : độ phạt độ vồng K (càng lớn càng ép về đường thẳng)
(Bản trước gom điểm bằng dải cố định, lưới band_near × band_far × ridge_k; xem docs/ha_lane_curvature.md.)
Bước 2: với cấu hình đã khoá, dò (hood_alpha, hood_beta) hiệu chỉnh ngoại suy vùng ca-pô (hàng > 270) trên DEV.
Luật chọn (khoá trước khi chạy): trong các cấu hình có Acc@5 gần thẳng ≥ B − 1 điểm, chọn Acc@5 trung bình
3 tầng cao nhất; hoà thì lấy tầng cong rõ cao hơn. Không cấu hình nào đạt → lấy gần thẳng cao nhất, ghi guard=false.

Chạy:  python experiments/ha/e2_parameters.py [--limit 30]
Ra:    experiments/outputs/ha/e2/ {per_image.csv, ranking.csv, selected_params.json, parameters.png, pipeline_stages.png}
"""
import itertools
import json
from multiprocessing import Pool

import cv2

from shared import (COLORS, TIER_VI, TIERS, HyperbolaConfig, arguments, config_dict, draw_frame, draw_lanes,
                    hyperbola_ransac, methods_for, np, pd, plt, replace, run, save_fig)
from ha.proposed import calibrate_hood

WIN_PX = [3, 4, 6]
WIN_ROWS = [6, 8, 10]
RIDGE_K = [0.05, 0.1, 0.2]
GUARD_PTS = 1.0
HOOD_ALPHA = [round(a, 2) for a in np.arange(0.5, 1.21, 0.05)]
HOOD_BETA = [float(b) for b in range(-6, 9)]


def _predict(task):
    sample, cfg = task
    return hyperbola_ransac(sample.read_image(), cfg=cfg)


def fit_hood(samples, cfg, workers):
    """Bước 2 của E2: với cấu hình đã khoá, dò (α, β) hiệu chỉnh vùng ca-pô trên DEV, chọn Acc@5 tổng cao nhất."""
    with Pool(workers, initializer=cv2.setNumThreads, initargs=(1,)) as pool:
        preds = np.array(pool.map(_predict, [(s, replace(cfg, hood_alpha=1.0, hood_beta=0.0)) for s in samples], chunksize=4))
    truth = np.array([s.truth for s in samples])
    table = []
    for a, b in itertools.product(HOOD_ALPHA, HOOD_BETA):
        out = np.array([calibrate_hood(p, a, b) for p in preds])
        err = np.abs(out - truth)
        table.append((a, b, 100 * float(np.where(np.isfinite(err), err <= 5, False).mean())))
    table = pd.DataFrame(table, columns=["hood_alpha", "hood_beta", "acc5"])
    best = table.loc[table.acc5.idxmax()]
    base = float(table[(table.hood_alpha == 1.0) & (table.hood_beta == 0.0)].acc5.iloc[0])
    return float(best.hood_alpha), float(best.hood_beta), base, float(best.acc5), table


def name_of(c: HyperbolaConfig) -> str:
    return f"wp{c.win_px:g}_wr{c.win_rows:g}_rk{c.ridge_k:g}"


def grid():
    base = HyperbolaConfig()
    return {name_of(c): c for c in (replace(base, win_px=wp, win_rows=wr, ridge_k=rk)
                                    for wp, wr, rk in itertools.product(WIN_PX, WIN_ROWS, RIDGE_K))}


def rank(frame: pd.DataFrame) -> pd.DataFrame:
    t = frame.pivot_table(index="method", columns="tier", values="acc5") * 100
    t["mean_tiers"] = t[list(TIERS)].mean(axis=1)
    floor = t.loc["B", "near_straight"] - GUARD_PTS
    t["guard"] = t["near_straight"] >= floor
    t = t.drop(index="B").sort_values(["guard", "mean_tiers", "clear_curve"], ascending=False)
    return t, floor


def plot_parameters(rank_table, b_row, path):
    """Mỗi tham số một ô: Acc@5 từng tầng theo giá trị tham số (trung bình trên các tham số còn lại)."""
    t = rank_table.copy()
    t[["wp", "wr", "rk"]] = t.index.str.extract(r"wp([\d.]+)_wr([\d.]+)_rk([\d.]+)").astype(float).values
    fig, axes = plt.subplots(1, 3, figsize=(15, 4), sharey=True)
    for ax, (col, label) in zip(axes, [("wp", "win_px (px)"), ("wr", "win_rows (hàng)"), ("rk", "ridge_k")]):
        g = t.groupby(col)[list(TIERS)].mean()
        for tier, color in zip(TIERS, ("#4c78a8", "#f58518", "#e45756")):
            ax.plot(g.index.astype(str), g[tier], "o-", color=color, label=f"P · {TIER_VI[tier]}")
            ax.axhline(b_row[tier], color=color, ls=":", lw=1)
        ax.set_xlabel(label)
        ax.grid(alpha=.3)
    axes[0].set_ylabel("Acc@5 (%) trên DEV")
    axes[0].legend(fontsize=8)
    fig.suptitle("E2 — ảnh hưởng của tham số P (đường chấm = baseline Hough cùng tầng)")
    save_fig(fig, path)


def plot_stages(samples, cfg, path):
    """Ảnh trung gian từ đầu vào đến kết quả, mỗi hàng một tầng."""
    cols = ["Ảnh vào + nhãn", "Top-hat (vạch sáng hẹp)", "Mặt nạ vạch (top-hat ∧ màu sơn ∧ ROI)",
            "Tâm vạch + đoạn Hough", "Baseline: 2 đường thẳng", "P: điểm cửa sổ trượt + inlier RANSAC", "P: hyperbol"]
    fig, axes = plt.subplots(len(samples), len(cols), figsize=(3.3 * len(cols), 1.25 * len(samples) + 0.6))
    for i, s in enumerate(samples):
        pred, st = hyperbola_ransac(s.read_image(), cfg=cfg, return_steps=True)
        img = st["image"]
        draw_frame(axes[i, 0], img, f"{TIER_VI[s.tier]} · độ vồng nhãn {s.sagitta:.1f} px")
        draw_lanes(axes[i, 0], s.truth, COLORS["truth"], ls="--")
        axes[i, 1].imshow(st["tophat"], cmap="magma", vmin=0, vmax=40)
        axes[i, 2].imshow(st["bars"], cmap="gray")
        draw_frame(axes[i, 3], img)
        cx, cy = st["centers"]
        axes[i, 3].scatter(cx, cy, s=1, c="yellow")
        for x1, y1, x2, y2 in st["segments"]:
            axes[i, 3].plot([x1, x2], [y1, y2], color="red", lw=1)
        draw_frame(axes[i, 4], img)
        draw_lanes(axes[i, 4], s.truth, COLORS["truth"], ls="--")
        draw_lanes(axes[i, 4], st["baseline"], COLORS["B"])
        draw_frame(axes[i, 5], img)
        x, y, side = st["points"]
        axes[i, 5].scatter(x, y, s=2, c=np.where(side == 0, "red", "magenta"))
        if st["inliers"] is not None:
            m = st["inliers"]
            axes[i, 5].scatter(x[m], y[m], s=3, c="lime")
        draw_frame(axes[i, 6], img, f"dùng: {st['used']}" + (f" · K = {st['params'][0]:.1f} px" if st["params"] is not None else ""))
        draw_lanes(axes[i, 6], s.truth, COLORS["truth"], ls="--")
        draw_lanes(axes[i, 6], pred, COLORS["P"])
        for j in (1, 2):
            axes[i, j].set(xlim=(0, 639), ylim=(335, 175))
            axes[i, j].axis("off")
        if i == 0:
            for j, c in enumerate(cols[1:], 1):
                axes[i, j].set_title(c, fontsize=9)
    fig.suptitle("Các bước của baseline và P (nét đứt xanh dương = nhãn, cam = Hough, xanh lá = P)", fontsize=11)
    save_fig(fig, path)


def main():
    args, samples = arguments("e2", "dev")
    configs = grid()
    methods = methods_for(HyperbolaConfig(), {n: (hyperbola_ransac, {"cfg": c}) for n, c in configs.items()})
    methods.pop("P")
    print(f"E2: {len(samples)} ảnh DEV × {len(configs)} cấu hình P + baseline", flush=True)
    frame = run(samples, methods, args.workers)
    frame.to_csv(args.output_dir / "per_image.csv", index=False)

    table, floor = rank(frame)
    b_row = (frame[frame.method == "B"].groupby("tier").acc5.mean() * 100)
    table.round(2).to_csv(args.output_dir / "ranking.csv")
    best = table.index[0]
    guard = bool(table.loc[best, "guard"])
    if not guard:   # không cấu hình nào đạt sàn gần thẳng
        best = table["near_straight"].idxmax()
    cfg = configs[best]
    alpha, beta, acc_before, acc_after, hood_table = fit_hood(samples, cfg, args.workers)
    hood_table.round(2).to_csv(args.output_dir / "hood_calibration.csv", index=False)
    cfg = replace(cfg, hood_alpha=alpha, hood_beta=beta)
    print(f"Hiệu chỉnh vùng ca-pô (DEV): α = {alpha:.2f}, β = {beta:g} · Acc@5 {acc_before:.2f} → {acc_after:.2f}")
    payload = {"split": "dev", "dev_images": len(samples), "selected": best, "guard_satisfied": guard,
               "near_straight_floor": round(floor, 2), "baseline_acc5": b_row.round(2).to_dict(),
               "selected_acc5": table.loc[best, list(TIERS)].round(2).to_dict(),
               "hood_calibration": {"alpha": alpha, "beta": beta, "dev_acc5_before": round(acc_before, 2),
                                    "dev_acc5_after": round(acc_after, 2)},
               "parameters": config_dict(cfg)}
    (args.output_dir / "selected_params.json").write_text(json.dumps(payload, indent=2, ensure_ascii=False),
                                                          encoding="utf-8")
    pd.set_option("display.width", 200)
    print(f"\nBaseline Hough (DEV): {b_row.round(2).to_dict()} · sàn gần thẳng {floor:.2f}")
    print(table.head(10).round(2).to_string())
    print(f"\nCấu hình khoá: {best} (guard={guard})")

    plot_parameters(table, b_row, args.output_dir / "parameters.png")
    picks = [next(s for s in samples if s.tier == t) for t in TIERS]
    plot_stages(picks, cfg, args.output_dir / "pipeline_stages.png")
    print(f"Đã ghi {args.output_dir}")


if __name__ == "__main__":
    main()
