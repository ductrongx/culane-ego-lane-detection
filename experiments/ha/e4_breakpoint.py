"""E4 (Hà) — điểm gãy theo độ cong: baseline Hough gãy ở đâu, P có ổn định hơn không.

(a) Ảnh thật: chia EVAL theo độ vồng nhãn (sagitta_px), báo Acc@5 từng khoảng kèm số ảnh / số clip.
(b) Đối chứng có kiểm soát: lấy ảnh EVAL gần thẳng (mỗi clip một ảnh), uốn cong NHÂN TẠO cả ảnh lẫn nhãn bằng
    dịch ngang từng hàng  Δ(y) = A·((320 − y) / 120)²  (0 ở hàng 320, A ở hàng 200), A ∈ {0, 5, …, 60} px.
    Cùng ảnh gốc ở mọi mức → chênh lệch chỉ do độ cong.
Định nghĩa điểm gãy (khoá trước khi chạy): mức A nhỏ nhất mà Acc@5 của phương pháp < 80% Acc@5 của CHÍNH nó
ở A = 0, và mức kế tiếp cũng vậy. Không gãy trong lưới → báo "> 60".

Dự đoán từ lý thuyết: dịch Δ(y) trên các hàng chấm điểm 215–320 là parabol theo t ∈ [−1, 1] với hệ số bậc hai
a ≈ 0.19·A; đường thẳng tốt nhất còn sai ≈ 0.635·a ≈ 0.12·A ở hai đầu → kể cả với điểm hoàn hảo, đường thẳng
vượt 5 px khi A ≈ 41 px. Hough khớp theo đoạn gần (nhiều điểm) và ngoại suy nên lệch đầu xa sớm hơn:
dự đoán Hough gãy ở A ≈ 15–25 px; P (có số hạng cong) gãy muộn hơn hoặc không gãy trong lưới.

Chạy:  python experiments/ha/e4_breakpoint.py
Ra:    experiments/outputs/ha/e4/ {real_summary.csv, controlled_summary.csv, controlled_per_image.csv,
                                   curvature_sweep.png, controlled_examples.png}
"""
import cv2

from shared import (COLORS, ROWS, arguments, draw_frame, draw_lanes, hough_baseline, hyperbola_ransac,
                    methods_for, np, partial, pd, plt, read_config, run, save_fig)

AMPLITUDES = [0, 5, 10, 15, 20, 25, 30, 40, 50, 60]
BINS = [0, 1.5, 3.5, 6, 10, np.inf]
MAX_BASE = 40
DROP = 0.8


def bend(y, amplitude):
    yy = np.clip(np.asarray(y, np.float64), 150, 320)
    return amplitude * ((320 - yy) / 120) ** 2


def warp(image, truth, amplitude):
    """Dịch hàng y sang phải Δ(y) cho cả ảnh và nhãn (remap tuyến tính, viền lặp)."""
    h, w = image.shape[:2]
    dx = bend(np.arange(h), amplitude).astype(np.float32)
    map_x = np.arange(w, dtype=np.float32)[None, :] - dx[:, None]
    map_y = np.repeat(np.arange(h, dtype=np.float32)[:, None], w, 1)
    out = cv2.remap(image, map_x, map_y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    return out, truth + bend(ROWS, amplitude)[None, :]


def breakpoint(curve: pd.Series):
    base = curve.loc[0]
    below = curve < DROP * base
    amps = list(curve.index)
    for a, b in zip(amps, amps[1:]):
        if a > 0 and below[a] and below[b]:
            return a
    return np.nan


def plot_robustness(cs, tier_acc, bp, path):
    """Đồ thị đường: (1) Acc@5 theo độ cong, (2) % giữ lại so với A = 0 (đường nào giảm ít hơn), (3) 3 tầng ảnh thật."""
    labels = {"B": "Baseline Hough (thẳng)", "P": "P hyperbol RANSAC"}
    fig, axes = plt.subplots(1, 3, figsize=(17, 4.4))
    a = cs.index.values
    for m in ("B", "P"):
        axes[0].plot(a, cs[m], "o-", color=COLORS[m], lw=2.2, label=labels[m])
        keep = 100 * cs[m] / cs[m].loc[0]
        axes[1].plot(a, keep, "o-", color=COLORS[m], lw=2.2, label=labels[m])
        if np.isfinite(bp[m]):
            for ax in axes[:2]:
                ax.axvline(bp[m], color=COLORS[m], ls="--", lw=1)
        axes[2].plot(range(len(tier_acc)), tier_acc[m], "o-", color=COLORS[m], lw=2.2, label=labels[m])
    axes[0].fill_between(a, cs["B"], cs["P"], where=cs["P"] >= cs["B"], color=COLORS["P"], alpha=.15)
    axes[1].axhline(100 * DROP, color="gray", ls=":", lw=1)
    axes[1].text(a[-1], 100 * DROP + 1, "ngưỡng gãy 80%", ha="right", fontsize=8, color="gray")
    axes[0].set(xlabel="Độ cong nhân tạo A (px)", ylabel="Acc@5 (%)", title="Độ chính xác khi đường cong dần")
    axes[1].set(xlabel="Độ cong nhân tạo A (px)", ylabel="% giữ lại so với đường thẳng (A = 0)",
                title="Mức giảm: đường cao hơn = bền hơn")
    axes[2].set_xticks(range(len(tier_acc)), list(tier_acc.index))
    axes[2].set(xlabel="Tầng độ cong (ảnh thật EVAL)", ylabel="Acc@5 (%)", title="Ảnh thật theo 3 tầng")
    for ax in axes:
        ax.grid(alpha=.3)
        ax.legend(fontsize=8)
    bp_txt = ", ".join(f"{m} gãy ở {'> 60' if np.isnan(v) else f'{v:g}'} px" for m, v in bp.items())
    fig.suptitle(f"Độ cong tăng → cả hai giảm; P giảm ít hơn ({bp_txt})")
    save_fig(fig, path)


def main():
    args, samples = arguments("e4", "eval")
    cfg = read_config(args.params)
    methods = methods_for(cfg)

    # (a) ảnh thật theo khoảng độ vồng
    real = run(samples, methods, args.workers)
    real["bin"] = pd.cut(real.sagitta_px, BINS, right=False)
    rs = real.groupby(["bin", "method"], observed=True).agg(images=("source", "size"), clips=("clip", "nunique"),
                                                          acc5=("acc5", "mean")).reset_index()
    rs["few_clips"] = rs.clips < 10
    rs.to_csv(args.output_dir / "real_summary.csv", index=False)

    # (b) đối chứng có kiểm soát
    base, clips = [], set()
    for s in samples:
        if s.tier == "near_straight" and s.clip not in clips:
            base.append(s)
            clips.add(s.clip)
        if len(base) == MAX_BASE:
            break
    frames = []
    for amp in AMPLITUDES:
        f = run(base, methods, args.workers, transform=partial(warp, amplitude=amp))
        f["amplitude"] = amp
        frames.append(f)
        print(f"  A = {amp:2d} px xong", flush=True)
    ctrl = pd.concat(frames, ignore_index=True)
    ctrl.to_csv(args.output_dir / "controlled_per_image.csv", index=False)
    cs = ctrl.pivot_table(index="amplitude", columns="method", values="acc5") * 100
    cs.round(2).to_csv(args.output_dir / "controlled_summary.csv")
    bp = {m: breakpoint(cs[m]) for m in cs.columns}

    pd.set_option("display.width", 200)
    print("\n(a) Ảnh thật theo độ vồng nhãn:\n",
          rs.pivot_table(index="bin", columns="method", values="acc5", observed=True).mul(100).round(2)
          .join(rs.groupby("bin", observed=True)[["images", "clips"]].first()).to_string())
    print(f"\n(b) Đối chứng có kiểm soát ({len(base)} ảnh gần thẳng, {len(clips)} clip) — Acc@5 (%):\n", cs.round(2).to_string())
    print("\nĐiểm gãy (A nhỏ nhất, 2 mức liên tiếp dưới 80% của chính nó ở A = 0):",
          {m: ("> 60" if np.isnan(v) else f"{v:g} px") for m, v in bp.items()})

    fig, axes = plt.subplots(1, 2, figsize=(14, 4.2))
    for m, label in (("B", "Baseline Hough"), ("P", "P hyperbol")):
        axes[0].plot(cs.index, cs[m], "o-", color=COLORS[m], label=label)
        axes[0].axhline(DROP * cs[m].loc[0], color=COLORS[m], ls=":", lw=1)
        if np.isfinite(bp[m]):
            axes[0].axvline(bp[m], color=COLORS[m], ls="--", lw=1)
    axes[0].set(xlabel="Độ cong nhân tạo A (px)", ylabel="Acc@5 (%)", title="Đối chứng có kiểm soát (chấm = 80% mức A=0)")
    axes[0].legend()
    axes[0].grid(alpha=.3)
    piv = rs.pivot_table(index="bin", columns="method", values="acc5", observed=True) * 100
    labels = [f"{b}\n(n={n})" for b, n in zip(piv.index.astype(str), rs.groupby("bin", observed=True).images.first())]
    for m in ("B", "P"):
        axes[1].plot(range(len(piv)), piv[m], "o-", color=COLORS[m], label=m)
    axes[1].set_xticks(range(len(piv)), labels, fontsize=8)
    axes[1].set(xlabel="Độ vồng nhãn (px)", title="Ảnh thật EVAL")
    axes[1].grid(alpha=.3)
    fig.suptitle("E4 — điểm gãy theo độ cong")
    save_fig(fig, args.output_dir / "curvature_sweep.png")

    tier_acc = (real.pivot_table(index="tier", columns="method", values="acc5") * 100).reindex(
        ["near_straight", "mild_curve", "clear_curve"]).rename(index={"near_straight": "Gần thẳng",
                                                                     "mild_curve": "Cong nhẹ", "clear_curve": "Cong rõ"})
    plot_robustness(cs, tier_acc, bp, args.output_dir / "robustness.png")

    # ảnh minh hoạ: ảnh gốc mà B và P cùng đúng nhiều nhất ở A = 0 → chỉ còn tác động của độ cong
    a0 = ctrl[ctrl.amplitude == 0].pivot_table(index="source", columns="method", values="acc5")
    best = a0.min(axis=1).idxmax()
    s = next(x for x in base if x.source == best)
    show = [0, 20, 30, 50]
    fig, axes = plt.subplots(2, 2, figsize=(13, 4.6))
    axes = axes.ravel()
    for ax, amp in zip(axes, show):
        img, truth = warp(s.read_image(), s.truth, amp)
        pb, pp = hough_baseline(img), hyperbola_ransac(img, cfg=cfg)
        from lane_curvature.metrics import lane_metrics
        draw_frame(ax, img, f"A = {amp} px · Hough {100 * lane_metrics(truth, pb)['acc5']:.0f}% · "
                            f"P {100 * lane_metrics(truth, pp)['acc5']:.0f}%")
        draw_lanes(ax, truth, COLORS["truth"], ls="--")
        draw_lanes(ax, pb, COLORS["B"])
        draw_lanes(ax, pp, COLORS["P"], lw=2)
    fig.suptitle("Cùng một ảnh uốn cong dần (xanh dương đứt = nhãn, cam = Hough, xanh lá = P)")
    save_fig(fig, args.output_dir / "controlled_examples.png")


if __name__ == "__main__":
    main()
