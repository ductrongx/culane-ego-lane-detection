"""Đo điểm gãy hình học của các pipeline trong bài báo trên nhãn CULane (không chạy phương pháp, chỉ dùng nhãn),
và vẽ ảnh minh hoạ chỗ gãy bằng chính bước `observe` của Đức.

Ba cơ chế gãy được đo (mỗi cơ chế = 1 giả định của pipeline):
  W  – cửa sổ quanh đường thẳng: điểm nhãn lệch khỏi đường thẳng khớp trên nhãn quá nửa bề rộng cửa sổ
       (±13 px như Đức; ±20 px ~ ROI 40 px của Ozgunalp 2019).
  G  – cửa sổ trượt qua khoảng trống vạch đứt: trong một đoạn 25 px chiều dọc (5 hàng nhãn) không có điểm,
       tâm cửa sổ không cập nhật -> lệch ngang |Δx| tích luỹ; gãy khi > biên cửa sổ (Zhang 2023).
  L  – thay mô hình cong bằng đường thẳng (Aly 2008 kiểm hình học, B0 của Đức): sai số đường thẳng tốt nhất > 5 px.

Chạy: .venv/bin/python -I hao_lane_detection/scripts/hao_paper_breakpoints.py
Kết quả: to_human/breakpoints/*.png + breakpoint_stats.csv
"""
import sys
from pathlib import Path

import cv2
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "src"))
from lane_curvature.data import TIERS, load_samples  # noqa: E402
from lane_curvature.features import ROWS, SEARCH_ROWS, observe  # noqa: E402

OUT = REPO / "hao_lane_detection/to_human/breakpoints"
MANIFEST = REPO / "hao_lane_detection/data/culane/manifest.csv"
TIER_VI = {"near_straight": "gần thẳng", "mild_curve": "cong nhẹ", "clear_curve": "cong rõ"}


def line_residual(rows, xs):
    """Phần dư khi khớp đường thẳng x = m·y + c (bình phương tối thiểu): r = x − (m·y + c)."""
    slope, intercept = np.polyfit(rows, xs, 1)
    return xs - (slope * rows + intercept)


def window_miss_fraction(side_x, half_width):
    """Cơ chế W: tỉ lệ điểm nhãn (y ≤ 270) có |r| > half_width, r = phần dư so với đường thẳng khớp trên đúng các điểm đó."""
    rows = ROWS[SEARCH_ROWS]
    return float(np.mean(np.abs(line_residual(rows, side_x[SEARCH_ROWS])) > half_width))


def gap_drift(side_x, gap_rows=5):
    """Cơ chế G: lệch ngang lớn nhất qua một khoảng trống dài gap_rows hàng nhãn: max_k |x(k+gap) − x(k)|."""
    return float(np.max(np.abs(side_x[gap_rows:] - side_x[:-gap_rows])))


def gap_drift_slope_aware(side_x, gap_rows=5):
    """Cơ chế G (có theo độ dốc): lệch qua khoảng trống sau khi bỏ phần thẳng: max_k |r(k+gap) − r(k)|, r = phần dư đường thẳng."""
    residual = line_residual(ROWS, side_x)
    return float(np.max(np.abs(residual[gap_rows:] - residual[:-gap_rows])))


def line_max_error(side_x):
    """Cơ chế L: sai số lớn nhất của đường thẳng tốt nhất trên cả 22 hàng: max |r|."""
    return float(np.max(np.abs(line_residual(ROWS, side_x))))


def guide_errors(sample):
    """Cơ chế D (đo thật bằng observe của Đức): |x_đường_dẫn − x_nhãn| tại hàng y = 270 cho mỗi biên."""
    guides = observe(sample.read_image()).guides
    row = int(np.flatnonzero(ROWS == 270)[0])
    return np.abs(guides[:, row] - sample.truth[:, row])


def measure(samples):
    """Đo các cơ chế cho từng biên của từng ảnh; trả DataFrame một dòng / biên."""
    rows = []
    for s in samples:
        guide_err = guide_errors(s)
        for side, xs, g_err in zip(("trái", "phải"), s.truth, guide_err):
            rows.append(dict(source=s.source, split=s.split, tier=s.tier, sagitta=s.sagitta, side=side, guide_err=g_err,
                             miss13=window_miss_fraction(xs, 13), miss20=window_miss_fraction(xs, 20),
                             drift25=gap_drift(xs), drift25_slope=gap_drift_slope_aware(xs), line_err=line_max_error(xs)))
    return pd.DataFrame(rows)


def summarize(table):
    """Tóm tắt theo tầng: % điểm ngoài ±13/±20, % biên có lệch qua khoảng trống > 13 px, % biên đường thẳng sai > 5 px."""
    grouped = table.groupby("tier")
    summary = pd.DataFrame({
        "biên": grouped.size(),
        "W13_%điểm_ngoài": grouped.miss13.mean() * 100,
        "W20_%điểm_ngoài": grouped.miss20.mean() * 100,
        "G_ảnh_gốc_%biên_lệch>13px": grouped.drift25.apply(lambda d: (d > 13).mean() * 100),
        "G_theo_dốc_%biên_lệch>5px": grouped.drift25_slope.apply(lambda d: (d > 5).mean() * 100),
        "G_theo_dốc_lệch_max_px": grouped.drift25_slope.max(),
        "L_%biên_thẳng_sai>5px": grouped.line_err.apply(lambda e: (e > 5).mean() * 100),
        "L_sai_trung_vị_px": grouped.line_err.median(),
        "D_%đường_dẫn_lệch>13px": grouped.guide_err.apply(lambda e: (e > 13).mean() * 100),
    }).reindex(list(TIERS))
    return summary.round(1)


def plot_curves(table):
    """Đồ thị: mỗi cơ chế theo sagitta (trung bình trượt), đánh dấu ngưỡng tầng 1,5 / 3,5."""
    table = table.sort_values("sagitta")
    fig, ax = plt.subplots(figsize=(9, 3.8))
    window = 120
    x = table.sagitta.rolling(window, center=True).median()
    ax.plot(x, table.miss13.rolling(window, center=True).mean() * 100, label="W: % điểm ngoài ±13 px (Đức)")
    ax.plot(x, table.miss20.rolling(window, center=True).mean() * 100, label="W: % điểm ngoài ±20 px (Ozgunalp)")
    ax.plot(x, (table.drift25 > 13).rolling(window, center=True).mean() * 100, label="G: cửa sổ trượt không theo dốc, % biên lệch > 13 px")
    ax.plot(x, (table.drift25_slope > 5).rolling(window, center=True).mean() * 100, label="G: cửa sổ trượt theo dốc, % biên lệch > 5 px")
    ax.plot(x, (table.line_err > 5).rolling(window, center=True).mean() * 100, label="L: % biên đường thẳng sai > 5 px")
    for t in (1.5, 3.5):
        ax.axvline(t, color="gray", ls="--")
    ax.set_xscale("log")
    ax.set_xlabel("sagitta (px) — vạch đứt = ngưỡng tầng của Đức")
    ax.set_ylabel("%")
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(OUT / "mechanisms_vs_sagitta.png", dpi=110)
    plt.close(fig)


def draw_case(sample, title, path):
    """Vẽ một ảnh: nhãn (xanh lá), đường dẫn thẳng của observe (vàng) với dải ±13 px, điểm ứng viên (xanh dương),
    điểm nhãn rơi ra ngoài dải (đỏ)."""
    image = sample.read_image()
    obs = observe(image)
    canvas = image.copy()
    band = canvas.copy()
    for guide in obs.guides:
        pts_l = np.stack([guide - 13, ROWS], 1).astype(np.int32)
        pts_r = np.stack([guide + 13, ROWS], 1).astype(np.int32)[::-1]
        cv2.fillPoly(band, [np.vstack([pts_l, pts_r])], (0, 220, 255))
        cv2.polylines(canvas, [np.stack([guide, ROWS], 1).astype(np.int32)], False, (0, 220, 255), 2)
    canvas = cv2.addWeighted(band, 0.25, canvas, 0.75, 0)
    for xs in sample.truth:
        cv2.polylines(canvas, [np.stack([xs, ROWS], 1).astype(np.int32)], False, (0, 255, 0), 2)
    for guide, xs in zip(obs.guides, sample.truth):
        for x, g, y in zip(xs, guide, ROWS):
            if abs(x - g) > 13:
                cv2.circle(canvas, (int(x), int(y)), 4, (0, 0, 255), -1)
    for lane in obs.points:
        for r, x in zip(lane.rows, lane.x):
            cv2.circle(canvas, (int(x), int(ROWS[r])), 3, (255, 120, 0), -1)
    cv2.line(canvas, (0, 270), (639, 270), (255, 255, 255), 1)
    cv2.putText(canvas, title, (8, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
    cv2.imwrite(str(path), canvas)


def draw_line_vs_curve(sample, path):
    """Cơ chế L và G trên một nhãn cong: nhãn (xanh lá), đường thẳng tốt nhất (đỏ, kiểu Aly/B0),
    và cửa sổ trượt theo dốc giữ nguyên tâm qua khoảng trống 25 px (ô vàng) -> độ lệch tích luỹ."""
    canvas = sample.read_image()
    for xs in sample.truth:
        cv2.polylines(canvas, [np.stack([xs, ROWS], 1).astype(np.int32)], False, (0, 255, 0), 2)
        line = xs - line_residual(ROWS, xs)
        cv2.polylines(canvas, [np.stack([line, ROWS], 1).astype(np.int32)], False, (0, 0, 255), 2)
        k = int(np.argmax(np.abs(np.diff(line_residual(ROWS, xs)[::5]))))  # khoảng trống lệch nhiều nhất
        top, bottom = 5 * k, min(5 * k + 5, len(ROWS) - 1)
        predicted = xs[bottom] + (line[top] - line[bottom])  # giữ phần dư của hàng dưới, chỉ theo dốc
        cv2.rectangle(canvas, (int(predicted - 13), int(ROWS[top]) - 4), (int(predicted + 13), int(ROWS[top]) + 4), (0, 220, 255), 2)
        cv2.circle(canvas, (int(xs[top]), int(ROWS[top])), 4, (0, 255, 0), -1)
    cv2.putText(canvas, "xanh la = nhan, do = duong thang tot nhat, vang = cua so sau khoang trong", (8, 22),
                cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 2)
    cv2.imwrite(str(path), canvas)


def pick_cases(samples, table):
    """Chọn ảnh minh hoạ: cong rõ có nhiều điểm ngoài ±13 px; gần thẳng nhưng có lệch qua khoảng trống lớn; một ca bình thường."""
    per_image = table.groupby("source").agg(miss13=("miss13", "max"), drift=("drift25", "max"), tier=("tier", "first"))
    by_source = {s.source: s for s in samples}
    clear = per_image[per_image.tier == "clear_curve"].sort_values("miss13", ascending=False)
    straight = per_image[per_image.tier == "near_straight"].sort_values("miss13")
    return [
        ("W_clear_curve", by_source[clear.index[0]], "cong ro: diem nhan ra ngoai cua so 13px"),
        ("W_clear_curve_2", by_source[clear.index[len(clear) // 4]], "cong ro (muc 75%)"),
        ("ok_near_straight", by_source[straight.index[len(straight) // 2]], "gan thang: cua so du"),
    ]


def main():
    """Đo trên toàn bộ 1000 ảnh CULane, ghi CSV + đồ thị + ảnh minh hoạ."""
    OUT.mkdir(parents=True, exist_ok=True)
    samples = load_samples(MANIFEST, "dev") + load_samples(MANIFEST, "eval")
    table = measure(samples)
    summary = summarize(table)
    summary.to_csv(OUT / "breakpoint_stats.csv")
    print(summary.to_string())
    plot_curves(table)
    for name, sample, title in pick_cases(samples, table):
        draw_case(sample, title, OUT / f"{name}.jpg")
        print(name, sample.source, f"sagitta={sample.sagitta:.2f}")
        if name == "W_clear_curve":
            draw_line_vs_curve(sample, OUT / "L_G_clear_curve.jpg")


if __name__ == "__main__":
    main()
