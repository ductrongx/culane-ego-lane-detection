"""P-N — so sánh B2 với P (ngưỡng tương đối theo hàng hoặc theo ô vuông) trên DEV; ghi bảng tổng và hình so sánh."""
import sys
from multiprocessing import Pool
from pathlib import Path

import cv2
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from pothole_shadow.baselines.baselines import _default_post, _finish, adaptive_local, preprocess_gray
from pothole_shadow.evaluation.metrics import confusion, damage_error, scores_from_counts
from pothole_shadow.proposed import local_std, remove_illumination, row_relative, texture_segment

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "b2_tuning" / "code"))
from run_grid import load_dev_samples  # noqa: E402  (cùng 393 + 200 ảnh DEV như B2-T)

SQUARE_SIZES = [75, 151, 301]
REL_THR, FIXED_THR = 2.0, 0.05
SW_SCALE = 255.0 / 0.25            # σ_W → uint8 để dùng medianBlur cỡ lớn (độ phân giải ≈ 0.001)
OUT_DIR = Path(__file__).resolve().parents[1] / "results"
METHODS = ["empty", "B2", "P_row", "P_col", "P_cross", "P_and", "P_or"] + [f"P_sq{b}" for b in SQUARE_SIZES]


def roughness_map(rgb, lane_mask):
    """Bước ②–③ của P_toiuu: σ_W(w=31) trên ln I − median_15(ln I); trả (σ_W, mặt nạ mặt đường)."""
    _, blurred, road = preprocess_gray(rgb, lane_mask, 3)
    return local_std(remove_illumination(blurred, "median", median_k=15), road, 31), road


def square_relative(sw, road, b):
    """
    Độ nhám tương đối theo ô vuông:  r(x) = σ_W(x) / median{ σ_W(y) : y ∈ ô b×b quanh x, y ∈ mặt đường }.
    shortcut: pixel ngoài mặt đường được điền xen kẽ 0 / 255 (bàn cờ) để không kéo lệch trung vị,
    gần đúng khi ô vắt qua mép làn; muốn chính xác thì dùng trung vị có mặt nạ thật.
    """
    sw_u8 = np.clip(sw * SW_SCALE, 0, 255).astype(np.uint8)
    checker = ((np.indices(sw.shape).sum(axis=0) % 2) * 255).astype(np.uint8)
    filled = np.where(road, sw_u8, checker)
    med = cv2.medianBlur(filled, b).astype(np.float32) / SW_SCALE
    return sw / np.maximum(med, 1e-3)


def cross_relative(sw, road, chunk=50_000):
    """
    Độ nhám tương đối theo chữ thập:  r(x, y) = σ_W(x, y) / median{ σ_W trên mặt đường của hàng y ∪ cột x }.
    Dùng histogram tích luỹ của từng hàng và từng cột (σ_W lượng tử về uint8): trung vị của hợp = bin đầu tiên
    có  C_hàng[y, bin] + C_cột[x, bin] ≥ (n_hàng + n_cột) / 2.
    """
    q = np.clip(sw * SW_SCALE, 0, 255).astype(np.uint8)
    rows = np.stack([np.bincount(q[y][road[y]], minlength=256) for y in range(q.shape[0])]).cumsum(1).astype(np.int32)
    cols = np.stack([np.bincount(q[:, x][road[:, x]], minlength=256) for x in range(q.shape[1])]).cumsum(1).astype(np.int32)
    med = np.full(sw.shape, np.inf, np.float32)
    ys, xs = np.nonzero(road)
    for i in range(0, len(ys), chunk):
        y, x = ys[i:i + chunk], xs[i:i + chunk]
        cum = rows[y] + cols[x]
        med[y, x] = np.argmax(cum >= cum[:, -1:] / 2.0, axis=1) / SW_SCALE
    return sw / np.maximum(med, 1e-3)


def predict_all(rgb, lane_mask):
    """Trả dict tên phương pháp → mặt nạ dự đoán (bool) cho một ảnh."""
    sw, road = roughness_map(rgb, lane_mask)
    post = _default_post(7, 7, 300)
    absolute = sw > FIXED_THR
    preds = {"empty": np.zeros_like(road), "B2": adaptive_local(rgb, lane_mask, block_size=75, offset=5)}
    by_row = row_relative(sw, road) > REL_THR
    by_col = row_relative(sw.T, road.T).T > REL_THR      # cột = hàng của ảnh chuyển vị (cùng làm trơn σ = 10)
    preds["P_row"] = _finish(road & absolute & by_row, road, post, False, {}, {})
    preds["P_col"] = _finish(road & absolute & by_col, road, post, False, {}, {})
    preds["P_cross"] = _finish(road & absolute & (cross_relative(sw, road) > REL_THR), road, post, False, {}, {})
    preds["P_and"] = _finish(road & absolute & by_row & by_col, road, post, False, {}, {})
    preds["P_or"] = _finish(road & absolute & (by_row | by_col), road, post, False, {}, {})
    for b in SQUARE_SIZES:
        preds[f"P_sq{b}"] = _finish(road & absolute & (square_relative(sw, road, b) > REL_THR), road, post, False, {}, {})
    return preds


def evaluate_one_image(idx):
    """Chạy mọi phương pháp trên một ảnh; trả list dict đếm TP/FP/FN, sai số % hư hỏng, có tô gì không."""
    s = DATASET[idx]
    rgb = cv2.cvtColor(s.image_bgr, cv2.COLOR_BGR2RGB)
    has_pothole = bool(s.pothole_mask.any())
    road_px = max(int((s.lane_mask > 0).sum()), 1)
    top = np.zeros(s.lane_mask.shape, bool)
    top[: top.shape[0] // 2] = True                     # nửa trên ảnh = xa camera
    rows = []
    for name, pred in predict_all(rgb, s.lane_mask).items():
        cm = confusion(pred, s.pothole_mask, s.lane_mask)
        f1 = scores_from_counts(cm["tp"], cm["fp"], cm["fn"])["f1"]
        halves = {}
        for half, region in [("top", top), ("bottom", ~top)]:
            ch = confusion(pred, s.pothole_mask, (s.lane_mask > 0) & region)
            halves.update({f"{k}_{half}": ch[k] for k in ("tp", "fp", "fn")})
        rows.append({
            **halves,
            "idx": idx, "sample_id": s.sample_id, "method": name, "has_pothole": has_pothole,
            "tp": cm["tp"], "fp": cm["fp"], "fn": cm["fn"], "f1": f1,
            "pothole_px": int((s.pothole_mask > 0).sum()),
            "damage_err": damage_error(pred, s.pothole_mask, s.lane_mask),
            "pred_empty": not bool((pred & (s.lane_mask > 0)).any()),
            "fp_road_pct": 100.0 * cm["fp"] / road_px,
        })
    return rows


def summarize(per_image: pd.DataFrame) -> pd.DataFrame:
    """Gộp theo phương pháp: micro P/R/F1/IoU, sai số hư hỏng (ảnh có ổ gà); % ảnh sạch, % FP (ảnh không ổ gà)."""
    out = []
    for name in METHODS:
        g = per_image[per_image.method == name]
        pot, clean = g[g.has_pothole], g[~g.has_pothole]
        sc = scores_from_counts(pot.tp.sum(), pot.fp.sum(), pot.fn.sum())
        halves = {}
        for half in ("top", "bottom"):
            sh = scores_from_counts(pot[f"tp_{half}"].sum(), pot[f"fp_{half}"].sum(), pot[f"fn_{half}"].sum())
            halves.update({f"precision_{half}": sh["precision"], f"recall_{half}": sh["recall"]})
        out.append({"method": name, "precision": sc["precision"], "recall": sc["recall"], "f1": sc["f1"],
                    "iou": sc["iou"], "damage_err": pot.damage_err.mean(),
                    "clean_pct": 100.0 * clean.pred_empty.mean(), "fp_road_pct_clean": clean.fp_road_pct.mean(),
                    **halves})
    return pd.DataFrame(out)


def recall_by_pothole_size(per_image: pd.DataFrame) -> pd.DataFrame:
    """Micro-recall theo 3 nhóm kích thước ổ gà (tổng pixel ổ gà mỗi ảnh, chia tam phân vị) — kiểm dự đoán 1."""
    pot = per_image[per_image.has_pothole].copy()
    pot["size_group"] = pd.qcut(pot.pothole_px, 3, labels=["nhỏ", "vừa", "lớn"])
    g = pot.groupby(["size_group", "method"], observed=True)[["tp", "fn"]].sum()
    return (g.tp / (g.tp + g.fn)).unstack("method")[METHODS[1:]]


def overlay(rgb, pred, gt, lane):
    """Tô màu: xanh lá = TP (tô đúng), đỏ = FP (tô nhầm), vàng = FN (bỏ sót); viền trắng = mặt đường."""
    out = (rgb * 0.55).astype(np.uint8)
    gt, lane = gt > 0, lane > 0
    out[pred & gt] = (0, 220, 0)
    out[pred & ~gt & lane] = (230, 0, 0)
    out[~pred & gt] = (255, 210, 0)
    contours, _ = cv2.findContours(lane.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    cv2.drawContours(out, contours, -1, (255, 255, 255), 2)
    return out


def plot_gallery(per_image: pd.DataFrame, out_path: Path) -> None:
    """Vẽ lưới ảnh: mỗi hàng một ảnh (ổ gà nhỏ / vừa / lớn, ảnh P_row tốt và tệ, ảnh không ổ gà), mỗi cột một phương pháp."""
    pot = per_image[per_image.has_pothole & (per_image.method == "P_row")].sort_values("pothole_px")
    clean = per_image[~per_image.has_pothole & (per_image.method == "P_row")]
    picks = [pot.iloc[len(pot) // 6].idx, pot.iloc[len(pot) // 2].idx, pot.iloc[5 * len(pot) // 6].idx,
             pot.sort_values("f1").iloc[-1].idx, pot.sort_values("f1").iloc[len(pot) // 4].idx,
             clean.sort_values("fp_road_pct").iloc[-1].idx]
    labels = ["ổ gà nhỏ", "ổ gà vừa", "ổ gà lớn", "P_row tốt nhất", "P_row tệ (phân vị 25%)", "không ổ gà, P_row tô nhầm nhiều nhất"]
    cols = METHODS[1:]
    fig, axes = plt.subplots(len(picks), len(cols) + 1, figsize=(3.2 * (len(cols) + 1), 2.2 * len(picks)))
    for r, (idx, label) in enumerate(zip(picks, labels)):
        s = DATASET[idx]
        rgb = cv2.cvtColor(s.image_bgr, cv2.COLOR_BGR2RGB)
        preds = predict_all(rgb, s.lane_mask)
        axes[r, 0].imshow(rgb)
        axes[r, 0].set_title(label, fontsize=8)
        for c, name in enumerate(cols, start=1):
            f1 = per_image[(per_image.idx == idx) & (per_image.method == name)].f1.iloc[0]
            axes[r, c].imshow(overlay(rgb, preds[name], s.pothole_mask, s.lane_mask))
            axes[r, c].set_title(f"{name}  F1={f1:.2f}" if s.pothole_mask.any() else
                                 f"{name}  FP={per_image[(per_image.idx == idx) & (per_image.method == name)].fp_road_pct.iloc[0]:.1f}%",
                                 fontsize=8)
    for ax in axes.ravel():
        ax.axis("off")
    fig.suptitle("Xanh lá = tô đúng (TP) · Đỏ = tô nhầm (FP) · Vàng = bỏ sót (FN) · Viền trắng = mặt đường", fontsize=10)
    fig.tight_layout()
    fig.savefig(out_path, dpi=110)


DATASET, INDICES = load_dev_samples()

if __name__ == "__main__":
    # tự kiểm: P_row phải trùng texture_segment của P_toiuu
    s0 = DATASET[INDICES[0]]
    rgb0 = cv2.cvtColor(s0.image_bgr, cv2.COLOR_BGR2RGB)
    ref = texture_segment(rgb0, s0.lane_mask, illum="median", median_k=15, win=31, rel_thr=REL_THR, fixed_thr=FIXED_THR)
    assert np.array_equal(predict_all(rgb0, s0.lane_mask)["P_row"], ref), "P_row lệch với P_toiuu"
    # tự kiểm: trung vị chữ thập bằng trung vị tính trực tiếp (sai ≤ 1 bin lượng tử)
    rng = np.random.default_rng(0)
    sw_t, road_t = rng.uniform(0, 0.2, (40, 60)).astype(np.float32), rng.random((40, 60)) > 0.3
    r_t = cross_relative(sw_t, road_t)
    for y, x in zip(*np.nonzero(road_t)):
        vals = np.r_[sw_t[y][road_t[y]], sw_t[:, x][road_t[:, x]]]
        q_vals = np.clip(vals * SW_SCALE, 0, 255).astype(np.uint8)
        assert abs(sw_t[y, x] / r_t[y, x] - np.sort(q_vals)[(len(q_vals) - 1) // 2] / SW_SCALE) <= 1.01 / SW_SCALE

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    with Pool(6) as pool:
        per_image = pd.DataFrame([r for rows in pool.imap_unordered(evaluate_one_image, INDICES, chunksize=4) for r in rows])
    per_image.to_csv(OUT_DIR / "per_image.csv", index=False)
    summary = summarize(per_image)
    summary.to_csv(OUT_DIR / "summary.csv", index=False)
    by_size = recall_by_pothole_size(per_image)
    by_size.to_csv(OUT_DIR / "recall_by_size.csv")
    print(summary.round(3).to_string(index=False))
    print("\nRecall theo kích thước ổ gà:\n", by_size.round(3).to_string())
    plot_gallery(per_image, OUT_DIR / "fig_gallery.png")
