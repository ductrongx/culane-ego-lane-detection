"""Thử các thuật toán tiền xử lý ảnh trước bước tìm vạch, chấm B0 / B1 / P trên DEV CULane.

Tiền xử lý chỉ thay ảnh đầu vào của observe(); đường dẫn, điểm ứng viên, bộ khớp và P
(λ, min_gain mặc định = cấu hình đã khoá ở E2) giữ nguyên, nên chênh lệch chỉ do tiền xử lý.

Chạy:
    python experiments/lane_curvature/preprocessing.py [--limit 30]
Đầu ra: experiments/outputs/lane_curvature/preprocessing/
    per_image.csv, summary.csv, delta_vs_none.csv, preprocessing_acc5.png, preprocessing_stages.png
"""

import sys
import time

import cv2
import numpy as np
import pandas as pd

from shared import (COLORS, ROOT, TIERS, arguments, compare, draw_comparison, plt, read_config,
                    save_plot, score, summarize)

sys.path.insert(0, str(ROOT / "src"))
from lane_curvature.features import ROWS, SEARCH_ROWS, observe  # noqa: E402

ROI_ROWS = slice(int(ROWS[0]), int(ROWS[SEARCH_ROWS][-1]) + 1)   # vùng thu tín hiệu: hàng 215–270


def none(image):
    return image


def clahe(image, clip=2.0, tile=8):
    """Cân bằng histogram thích nghi có giới hạn (CLAHE) trên kênh L của Lab: tăng tương phản cục bộ, giữ màu."""
    lab = cv2.cvtColor(image, cv2.COLOR_BGR2LAB)
    lab[..., 0] = cv2.createCLAHE(clipLimit=clip, tileGridSize=(tile, tile)).apply(lab[..., 0])
    return cv2.cvtColor(lab, cv2.COLOR_LAB2BGR)


def gamma_auto(image, target=0.5):
    """Gamma thích nghi: chọn γ để độ sáng trung bình của ROI mặt đường về `target` (ảnh tối được kéo sáng)."""
    v = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)[ROI_ROWS, :, 2].astype(np.float32) / 255
    mean = float(np.clip(v.mean(), 0.02, 0.98))
    gamma = np.log(target) / np.log(mean)
    lut = np.clip(255 * (np.arange(256) / 255) ** gamma, 0, 255).astype(np.uint8)
    return cv2.LUT(image, lut)


def gray_world(image):
    """Cân bằng trắng gray-world: chia mỗi kênh cho trung bình của nó → bỏ ám màu (đèn vàng, trời chiều)."""
    f = image.astype(np.float32)
    means = f.reshape(-1, 3).mean(axis=0)
    return np.clip(f * (means.mean() / np.maximum(means, 1)), 0, 255).astype(np.uint8)


def bilateral(image):
    """Lọc song phương: làm mượt mặt nhựa (nhiễu hạt) nhưng giữ cạnh sắc của vạch sơn."""
    return cv2.bilateralFilter(image, d=7, sigmaColor=40, sigmaSpace=5)


def retinex(image, sigma=40.0):
    """Single-scale Retinex trên kênh V: ln V − ln(G_σ * V), đưa về 0..255 → khử chiếu sáng không đều (bóng cây, cầu)."""
    hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
    v = hsv[..., 2].astype(np.float32) + 1
    r = np.log(v) - np.log(cv2.GaussianBlur(v, (0, 0), sigma))
    lo, hi = np.percentile(r[ROI_ROWS], (1, 99.5))
    hsv[..., 2] = np.clip((r - lo) / max(hi - lo, 1e-6) * 255, 0, 255).astype(np.uint8)
    return cv2.cvtColor(hsv, cv2.COLOR_HSV2BGR)


def clahe_bilateral(image):
    return clahe(bilateral(image))


PREPROCESSORS = {
    "none": none,
    "clahe": clahe,
    "gamma_auto": gamma_auto,
    "gray_world": gray_world,
    "bilateral": bilateral,
    "retinex": retinex,
    "clahe+bilateral": clahe_bilateral,
}


def stages_figure(samples, config, filename):
    """Mỗi cột một tiền xử lý; hàng lẻ = ảnh sau tiền xử lý + kết quả P, hàng chẵn = đáp ứng dải sáng."""
    names = list(PREPROCESSORS)
    figure, axes = plt.subplots(2 * len(samples), len(names), figsize=(3.1 * len(names), 2.3 * len(samples)))
    for i, sample in enumerate(samples):
        image = sample.read_image()
        for j, name in enumerate(names):
            processed = PREPROCESSORS[name](image)
            obs = observe(processed)
            preds, _ = compare(obs, config)
            acc = score(sample, "P", preds["P"])["acc5"]
            title = f"{name} · P Acc@5 {100 * acc:.0f}%" if i == 0 else f"P Acc@5 {100 * acc:.0f}%"
            draw_comparison(axes[2 * i, j], processed, sample.truth, preds["P"], "P", title)
            ax = axes[2 * i + 1, j]
            ax.imshow(obs.ridge, aspect="auto", cmap="magma", vmin=0, vmax=25,
                      extent=(0, obs.ridge.shape[1], ROWS[-1], ROWS[0]))
            ax.set_title(f"đáp ứng dải sáng · {sample.tier}", fontsize=7)
            ax.axis("off")
    figure.suptitle("Tiền xử lý → đáp ứng dải sáng → P (xanh lá) so với nhãn (xanh dương, nét đứt)", fontsize=11)
    save_plot(figure, filename)


def acc_figure(summary, filename):
    frame = summary[summary.scope == "all"]
    figure, axes = plt.subplots(1, 3, figsize=(17, 4.2), sharey=True)
    names = list(PREPROCESSORS)
    width = 0.27
    for ax, tier in zip(axes, TIERS):
        sub = frame[frame.tier == tier].set_index(["preprocess", "method"])["acc5"]
        for k, method in enumerate(("B0", "B1", "P")):
            values = [100 * sub.get((name, method), np.nan) for name in names]
            ax.bar(np.arange(len(names)) + (k - 1) * width, values, width, label=method, color=COLORS[method])
        base = 100 * sub.get(("none", "P"), np.nan)
        ax.axhline(base, color="gray", ls=":", lw=1)
        ax.set_xticks(range(len(names)), names, rotation=30, ha="right")
        ax.set_title(tier)
        ax.grid(axis="y", alpha=.3)
    axes[0].set_ylabel("Acc@5 (%) trên DEV")
    axes[0].legend()
    figure.suptitle("Ảnh hưởng của tiền xử lý tới Acc@5 (đường chấm = P không tiền xử lý)")
    save_plot(figure, filename)


def main():
    args, samples = arguments("preprocessing", "dev")
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    config = read_config(args.params)
    print(f"{len(samples)} ảnh DEV × {len(PREPROCESSORS)} tiền xử lý · P: λ={config.coupling}, min_gain={config.min_gain}",
          flush=True)
    rows = []
    for name, fn in PREPROCESSORS.items():
        start = time.perf_counter()
        for sample in samples:
            t0 = time.perf_counter()
            processed = fn(sample.read_image())
            ms_pre = 1000 * (time.perf_counter() - t0)
            predictions, chosen = compare(observe(processed), config)
            for method, prediction in predictions.items():
                rows.append(score(sample, method, prediction, preprocess=name, ms_pre=ms_pre,
                                  p_model=chosen.model if method == "P" else ""))
        print(f"  {name:16s} xong ({time.perf_counter() - start:.0f} s)", flush=True)

    frame = pd.DataFrame(rows)
    frame.to_csv(args.output_dir / "per_image.csv", index=False)
    summary = pd.concat([
        summarize(frame, ["preprocess", "method", "tier"]).assign(scope="all"),
        summarize(frame.assign(tier="all"), ["preprocess", "method", "tier"]).assign(scope="all"),
    ], ignore_index=True)
    ms = frame.groupby("preprocess").ms_pre.mean()
    summary["ms_pre"] = summary.preprocess.map(ms)
    summary.to_csv(args.output_dir / "summary.csv", index=False)

    pivot = summary.pivot_table(index=["preprocess", "method"], columns="tier", values="acc5")[["all", *TIERS]]
    delta = 100 * (pivot - pivot.xs("none", level="preprocess").reindex(pivot.index, level="method"))
    delta.round(2).to_csv(args.output_dir / "delta_vs_none.csv")
    pd.set_option("display.width", 200)
    print("\nAcc@5 (%) trên DEV:")
    print((100 * pivot).round(2).to_string())
    print("\nChênh lệch so với không tiền xử lý (điểm %):")
    print(delta.round(2).to_string())
    print("\nThời gian tiền xử lý (ms/ảnh):")
    print(ms.round(2).to_string())

    acc_figure(summary, args.output_dir / "preprocessing_acc5.png")
    picks = [next(s for s in samples if s.tier == tier) for tier in TIERS]
    stages_figure(picks, config, args.output_dir / "preprocessing_stages.png")
    print(f"\nĐã ghi kết quả vào {args.output_dir}")


if __name__ == "__main__":
    main()
