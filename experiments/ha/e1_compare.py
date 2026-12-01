"""E1 (Hà) — so sánh baseline Hough và P (hyperbol RANSAC) theo 3 tầng độ cong trên EVAL (400 ảnh).

Ngoài kết quả từ ảnh, khớp thêm hai mô hình TRỰC TIẾP lên điểm nhãn (oracle) để tách lỗi hình học khỏi lỗi
tìm vạch: oracle_line = đường thẳng tốt nhất có thể, oracle_hyperbola = hyperbol tốt nhất có thể (cùng h).
Nếu oracle_line tụt theo tầng mà oracle_hyperbola thì không → giả định "biên làn thẳng" là nguyên nhân gãy.

Chạy:  python experiments/ha/e1_compare.py
Ra:    experiments/outputs/ha/e1/ {per_image.csv, summary.csv, tiers.png, failure_cases.png}
"""
from shared import (COLORS, ROWS, TIER_VI, TIERS, arguments, draw_frame, draw_lanes, hough_baseline,
                    hyperbola_ransac, methods_for, np, pd, plt, read_config, run, save_fig, save_summary,
                    tier_table)
from lane_curvature.metrics import lane_metrics
from ha.proposed import hough_with_hood

H_ORACLE = 175.0


def oracle(truth, curved: bool):
    """Khớp bình phương tối thiểu lên 22 điểm nhãn mỗi biên: thẳng x = b·y + c, hoặc hyperbol k/(y−h) + b·y + c."""
    y = ROWS.astype(float)
    cols = [y, np.ones_like(y)] + ([1 / (y - H_ORACLE)] if curved else [])
    A = np.stack(cols, 1)
    return np.array([A @ np.linalg.lstsq(A, side, rcond=None)[0] for side in truth])


def failure_cases(samples, frame, cfg, path, n=3):
    """Ảnh cong rõ có độ vồng nhãn lớn nhất (chọn theo độ cong, không theo kết quả), mỗi ảnh một clip."""
    b = frame[(frame.method == "B") & (frame.tier == "clear_curve")].sort_values("sagitta_px", ascending=False)
    picks, clips = [], set()
    for _, r in b.iterrows():
        if r["clip"] not in clips:
            picks.append(r["source"])
            clips.add(r["clip"])
        if len(picks) == n:
            break
    by_source = {s.source: s for s in samples}
    fig, axes = plt.subplots(1, n, figsize=(6 * n, 3.6))
    rows = []
    for ax, src in zip(np.atleast_1d(axes), picks):
        s = by_source[src]
        img = s.read_image()
        pb, pp = hough_baseline(img), hyperbola_ransac(img, cfg=cfg)
        mb, mp = lane_metrics(s.truth, pb), lane_metrics(s.truth, pp)
        ol = lane_metrics(s.truth, oracle(s.truth, False))
        rows.append(dict(source=src, clip=s.clip, sagitta_px=s.sagitta, B_acc5=mb["acc5"], P_acc5=mp["acc5"],
                         B_endpoint=mb["endpoint_cap50"], P_endpoint=mp["endpoint_cap50"],
                         oracle_line_endpoint=ol["endpoint_cap50"]))
        draw_frame(ax, img, f"độ vồng {s.sagitta:.1f} px · Hough {100 * mb['acc5']:.0f}% → P {100 * mp['acc5']:.0f}%")
        draw_lanes(ax, s.truth, COLORS["truth"], ls="--", label="nhãn")
        draw_lanes(ax, pb, COLORS["B"], label="Hough (thẳng)")
        draw_lanes(ax, pp, COLORS["P"], lw=2, label="P (hyperbol)")
    np.atleast_1d(axes)[0].legend(loc="lower left", fontsize=8)
    fig.suptitle("Ba ảnh EVAL cong nhất (mỗi ảnh một clip): đường thẳng lệch ở đầu xa")
    save_fig(fig, path)
    return pd.DataFrame(rows)


def main():
    args, samples = arguments("e1", "eval")
    cfg = read_config(args.params)
    frame = run(samples, methods_for(cfg, {"B_hood": (hough_with_hood, {"cfg": cfg})}), args.workers)
    extra = []
    for s in samples:
        for name, curved in (("oracle_line", False), ("oracle_hyperbola", True)):
            extra.append(dict(source=s.source, clip=s.clip, split=s.split, tier=s.tier, sagitta_px=s.sagitta,
                              visibility=s.visibility, method=name, **lane_metrics(s.truth, oracle(s.truth, curved))))
    frame = pd.concat([frame, pd.DataFrame(extra)], ignore_index=True)
    save_summary(frame, args.output_dir)

    acc = tier_table(frame)[["B", "B_hood", "P", "oracle_line", "oracle_hyperbola"]]
    mae = tier_table(frame, "mae_cap50")[["B", "B_hood", "P"]]
    screened = tier_table(frame[frame.visibility == "auto_pass_needs_review"])[["B", "P"]]
    pd.set_option("display.width", 200)
    print("Acc@5 (%) — EVAL đầy đủ:\n", acc.round(2).to_string())
    print("\nMAE@50 (px):\n", mae.round(2).to_string())
    print("\nAcc@5 (%) — nhóm qua sàng lọc tự động:\n", screened.round(2).to_string())

    fig, ax = plt.subplots(figsize=(8, 4))
    x = np.arange(len(TIERS))
    for k, (m, c) in enumerate((("B", COLORS["B"]), ("P", COLORS["P"]))):
        ax.bar(x + (k - .5) * .38, acc.loc[list(TIERS), m], .38, color=c, label={"B": "Baseline Hough", "P": "P hyperbol"}[m])
    ax.plot(x, acc.loc[list(TIERS), "oracle_line"], "k--o", label="đường thẳng khớp trên nhãn")
    ax.set_xticks(x, [TIER_VI[t] for t in TIERS])
    ax.set_ylabel("Acc@5 (%)")
    ax.legend(fontsize=8)
    ax.grid(axis="y", alpha=.3)
    ax.set_title("E1 — EVAL 400 ảnh theo tầng độ cong")
    save_fig(fig, args.output_dir / "tiers.png")
    cases = failure_cases(samples, frame, cfg, args.output_dir / "failure_cases.png")
    cases.to_csv(args.output_dir / "failure_cases.csv", index=False)
    print("\nCa lỗi:\n", cases.round(3).to_string(index=False))


if __name__ == "__main__":
    main()
