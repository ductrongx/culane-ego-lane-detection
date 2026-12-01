"""P của Hà: mô hình làn hyperbol (Kluge 1994) khớp bằng RANSAC, hai biên chung độ cong, neo theo Hough.

Cơ sở hình học: camera lỗ kim cao H_c trên mặt đường phẳng, chân trời ở hàng h. Điểm mặt đường cách
camera Z hiện ở hàng y với y − h = f·H_c / Z. Biên làn là cung tròn bán kính R lệch ngang d so với xe:
    X(Z) ≈ d + Z² / (2R)                                  (xấp xỉ parabol của cung tròn)
Chiếu lên ảnh x − x_0 = f·X / Z = f·d / Z + f·Z / (2R), thay Z = f·H_c / (y − h):
    x = k / (y − h) + b·(y − h) + c,   k = f²·H_c / (2R),  b = d / H_c,  c = x_0
→ k chỉ phụ thuộc bán kính cong R (CHUNG cho hai biên của cùng một làn), b phụ thuộc độ lệch ngang
(RIÊNG mỗi biên). k = 0 (R = ∞) cho lại đường thẳng: baseline là trường hợp riêng của P.

Hai sửa đổi để mô hình đúng lý thuyết này chạy được trên ảnh thật:
1. Tham số hoá lại độ cong. Trong ROI hẹp (hàng 200–272) ba hàm 1/(y−h), (y−h), 1 gần phụ thuộc tuyến tính nên
   k khớp tự do ra ±10⁴. Viết 1/(y−h) = α + β·(y−h) + s·g(y) với g ⟂ {1, y−h} trên ROI, max|g| = 1, thì
   phần cong là K·g(y) với K = k·s = ĐỘ VỒNG (px) của biên so với dây cung trong ROI → chặn |K| ≤ k_max, phạt λ·K².
2. Neo theo đường thẳng Hough L_s(y) của baseline:
       x = L_s(y) + K·g(y) + δb_s·(y−h) + δc_s
   với phạt mạnh lên δb_s. Điểm vạch thường chỉ có ở đoạn xa (đoạn gần bị nắp ca-pô che), RANSAC tự do trên
   đoạn ngắn đó cho độ dốc sai và ngoại suy lệch xuống hàng 320. Hough lấy độ dốc từ các đoạn dài nên tin cậy
   hơn; P giữ độ dốc đó và chỉ thêm độ vồng K mà điểm vạch ủng hộ.
3. Gom điểm bằng cửa sổ trượt trên mặt đường (window_points) thay cho dải cố định quanh đường Hough: biên cong hoặc
   chỉ thấy một đoạn ngắn lệch ra khỏi dải thẳng, còn cửa sổ đi theo vạch. Nhờ điểm bám đúng vạch hơn, neo độ dốc
   được nới (ridge_slope 200 → 20) để P sửa độ dốc khi đường Hough sai (DEV: +1.2 / +0.9 điểm, cong rõ +2.3 / +1.3).
"""
from dataclasses import dataclass

import numpy as np

from .baseline import HoughConfig, detect, hough_baseline, vanishing_row
from .common import ROI_BOTTOM, ROI_TOP, W, BarConfig, bar_points, eval_rows


@dataclass(frozen=True)
class HyperbolaConfig:
    iterations: int = 200
    inlier_px: float = 3.0        # điểm cách mô hình ≤ inlier_px là inlier
    band_near: float = 8.0        # collect="band": nửa bề rộng dải quanh đường Hough tại đáy ROI (px)
    band_far: float = 20.0        # ... tại đỉnh ROI: nới rộng về phía xa vì đường cong lệch nhiều nhất ở đó
    h_default: float = 175.0      # chân trời khi không có điểm tụ hợp lệ
    h_offsets: tuple = (-20.0, 0.0, 20.0)   # thử h quanh điểm tụ, giữ h cho nhiều inlier nhất
    k_max: float = 25.0           # độ vồng tối đa chấp nhận (px trong ROI)
    ridge_k: float = 0.1          # λ phạt K² (nhân số điểm)
    ridge_slope: float = 20.0     # λ phạt δb² — giữ độ dốc của Hough (nhân số điểm); 0 = không neo
    min_points: int = 12          # mỗi biên cần ít nhất ngần này inlier, nếu không → kết quả baseline
    shared_k: bool = True         # False = mỗi biên một K riêng (ablation)
    hood_alpha: float = 1.0       # hiệu chỉnh ngoại suy vùng ca-pô (hàng > 270), khoá ở E2 trên DEV; 1 / 0 = tắt
    hood_beta: float = 0.0
    collect: str = "window"       # gom điểm mỗi biên: "window" = cửa sổ trượt bám vạch; "band" = dải cố định quanh Hough
    win_px: float = 4.0           # nửa bề rộng cửa sổ (px ảnh) — "window"
    win_rows: int = 10            # số hàng ảnh mỗi bước trượt
    win_min: int = 2              # cửa sổ cần ≥ ngần này điểm mới cập nhật tâm
    win_miss: int = 3             # dừng sau ngần này bước liên tiếp không có điểm
    seed: int = 0


def bend_basis(h: float):
    """Trả hàm g(y): phần của 1/(y−h) trực giao với {1, y−h} trên các hàng ROI, chuẩn hoá max|g| = 1."""
    yr = np.arange(ROI_TOP, ROI_BOTTOM + 1, dtype=np.float64)
    u, v = 1 / (yr - h), yr - h
    A = np.stack([np.ones_like(v), v], 1)
    coef = np.linalg.lstsq(A, u, rcond=None)[0]
    scale = np.abs(u - A @ coef).max()

    def g(y):
        y = np.asarray(y, np.float64)
        return (1 / (y - h) - coef[0] - coef[1] * (y - h)) / scale
    return g


class Model:
    """x = L_s(y) + K·g(y) + δb_s·(y−h) + δc_s; tham số [K (hoặc K_L, K_R), δb_L, δc_L, δb_R, δc_R]."""

    def __init__(self, h, lines, cfg: HyperbolaConfig):
        self.h, self.lines, self.cfg = h, lines, cfg
        self.g = bend_basis(h)
        self.n_k = 1 if cfg.shared_k else 2
        # phạt: K nhẹ; δb mạnh nếu biên đó có đường Hough làm neo; δc không phạt
        pen = [cfg.ridge_k] * self.n_k
        for line in lines:
            pen += [cfg.ridge_slope if line is not None else 0.0, 0.0]
        self.penalty = np.array(pen)

    def prior(self, y, side):
        out = np.zeros_like(y)
        for s, line in enumerate(self.lines):
            if line is not None:
                out[side == s] = line.x(y[side == s])
        return out

    def design(self, y, side):
        gy, v, one = self.g(y), y - self.h, np.ones_like(y)
        left, right = (side == 0).astype(float), (side == 1).astype(float)
        cols = [gy] if self.cfg.shared_k else [gy * left, gy * right]
        cols += [v * left, one * left, v * right, one * right]
        return np.stack(cols, 1)

    def solve(self, A, r):
        """LS có phạt ridge theo cột; r = x − L(y)."""
        lam = np.sqrt(self.penalty * len(r))
        rows = np.flatnonzero(lam > 0)
        P = np.zeros((len(rows), A.shape[1]))
        P[np.arange(len(rows)), rows] = lam[rows]
        return np.linalg.lstsq(np.vstack([A, P]), np.r_[r, np.zeros(len(rows))], rcond=None)[0]

    def predict(self, params, y):
        out = []
        for s in (0, 1):
            side = np.full(len(y), s)
            out.append(self.prior(y, side) + self.design(y, side) @ params)
        return np.array(out)


def side_points(xs, ys, line, side, cfg):
    """Điểm tâm vạch thuộc một biên: trong dải quanh đường Hough, dải nới rộng về phía xa."""
    if line is None:
        half = (xs < W / 2) if side == 0 else (xs >= W / 2)
        return xs[half], ys[half]
    frac = np.clip((ROI_BOTTOM - ys) / (ROI_BOTTOM - ROI_TOP), 0, 1)
    band = cfg.band_near + (cfg.band_far - cfg.band_near) * frac
    keep = np.abs(xs - line.x(ys)) <= band
    return xs[keep], ys[keep]


def window_points(xs, ys, line, side, h, cfg):
    """Cửa sổ trượt trên mặt đường (IPM giải tích, mặt đường phẳng, chân trời h):
        d = (x − L(y)) / (y − h)   độ lệch ngang so với đường Hough (đơn vị mặt đường),  z = 1 / (y − h)   độ sâu.
    Đường thẳng qua điểm tụ → d hằng; biên cong → d đổi dần theo z (≈ k·z²). Bắt đầu ở dải hàng có nhiều điểm
    sát đường Hough nhất, trượt lên và xuống; mỗi bước dự đoán tâm từ xu hướng của các tâm trước (đi theo vạch
    cong ra khỏi đường Hough), cửa sổ ±win_px px ảnh. Trả các điểm đã nhận."""
    if line is None:
        return side_points(xs, ys, line, side, cfg)
    v = ys - h
    d, z = (xs - line.x(ys)) / v, 1.0 / v
    edges = np.arange(ROI_BOTTOM + 1, ROI_TOP - 1, -cfg.win_rows)          # dải từ dưới lên
    bands = [(ys < hi) & (ys >= max(hi - cfg.win_rows, ROI_TOP)) for hi in edges]
    zc = np.array([1.0 / (max(hi - cfg.win_rows / 2, ROI_TOP) - h) for hi in edges])
    tol = cfg.win_px * zc                                                      # win_px ở hàng giữa dải, đổi sang d
    near = [np.count_nonzero(b & (np.abs(d) <= t)) for b, t in zip(bands, tol)]
    start = int(np.argmax(near))
    if near[start] < cfg.win_min:
        return side_points(xs, ys, line, side, cfg)
    keep = np.zeros(len(xs), bool)

    def track(order):
        centers = []                                                           # (z, d) các tâm đã nhận
        miss = 0
        for i in order:
            if not centers:
                pred = 0.0
            elif len(centers) == 1:
                pred = centers[-1][1]
            else:
                zz, dd = np.array(centers[-3:]).T
                slope = np.polyfit(zz, dd, 1)[0] if np.ptp(zz) > 0 else 0.0
                pred = dd[-1] + slope * (zc[i] - zz[-1])
            sel = bands[i] & (np.abs(d - pred) <= tol[i])
            if np.count_nonzero(sel) >= cfg.win_min:
                keep[sel] = True
                centers.append((zc[i], float(np.median(d[sel]))))
                miss = 0
            else:
                if centers:
                    centers.append((zc[i], pred))
                miss += 1
                if miss >= cfg.win_miss:
                    break
    track(range(start, len(edges)))          # lên phía xa
    track(range(start, -1, -1))              # xuống phía gần
    return xs[keep], ys[keep]


def ransac_fit(x, y, side, model: Model, rng):
    """RANSAC: mỗi lượt lấy 3 điểm mỗi biên, giải LS có phạt, đếm inlier (lấy min hai biên); khớp lại trên inlier."""
    cfg = model.cfg
    idx = [np.flatnonzero(side == s) for s in (0, 1)]
    if min(len(i) for i in idx) < 3:
        return None, 0, None
    A_all = model.design(y, side)
    r_all = x - model.prior(y, side)
    best_count, best_mask = -1, None
    for _ in range(cfg.iterations):
        pick = np.concatenate([rng.choice(i, 3, replace=False) for i in idx])
        params = model.solve(A_all[pick], r_all[pick])
        if np.any(np.abs(params[:model.n_k]) > cfg.k_max):
            continue
        mask = np.abs(A_all @ params - r_all) <= cfg.inlier_px
        count = min(int(mask[side == 0].sum()), int(mask[side == 1].sum()))
        if count > best_count:
            best_count, best_mask = count, mask
    if best_mask is None or best_count < 3:
        return None, 0, None
    for _ in range(2):
        params = model.solve(A_all[best_mask], r_all[best_mask])
        params[:model.n_k] = np.clip(params[:model.n_k], -cfg.k_max, cfg.k_max)
        best_mask = np.abs(A_all @ params - r_all) <= cfg.inlier_px
    count = min(int(best_mask[side == 0].sum()), int(best_mask[side == 1].sum()))
    return params, count, best_mask


HOOD_ANCHOR = 270.0   # hàng cuối còn thấy vạch; dưới đó là nắp ca-pô, nhãn CULane là nét vẽ nối dài


def calibrate_hood(pred: np.ndarray, alpha: float, beta: float) -> np.ndarray:
    """Hiệu chỉnh phần ngoại suy dưới nắp ca-pô (hàng > 270), không đụng vùng nhìn thấy.
        x'(y) = x(270) + α·(x(y) − x(270)) ∓ β·(y − 270)/50      (− cho biên trái, + cho biên phải)
    α < 1: kéo dài ít hơn đường thẳng; β: nới (β > 0 ra ngoài) / thu (β < 0) hai biên theo khoảng cách.
    Lý do (đo trên DEV): trong vùng thấy vạch nhãn gần như thẳng (lệch 1 px) nhưng xuống hàng 320 lệch ~10 px khỏi
    đường thẳng kéo dài, và phần lệch này không suy ra được từ hình học nhìn thấy (R² ≈ 0.05) → chỉ hiệu chỉnh
    được ở mức trung bình, học từ DEV."""
    rows = eval_rows()
    hood = rows > HOOD_ANCHOR
    if (alpha == 1.0 and beta == 0.0) or not hood.any():
        return pred
    anchor = np.array([np.interp(HOOD_ANCHOR, rows, side) for side in pred])[:, None]
    out = pred.copy()
    out[:, hood] = anchor + alpha * (pred[:, hood] - anchor)
    step = beta * (rows[hood] - HOOD_ANCHOR) / 50.0
    out[0, hood] -= step
    out[1, hood] += step
    return out


def hyperbola_ransac(image, bar_cfg: BarConfig = BarConfig(), hough_cfg: HoughConfig = HoughConfig(),
                     cfg: HyperbolaConfig = HyperbolaConfig(), return_steps=False):
    """Trả (2, 22) vị trí x của biên trái/phải tại ROWS. Không đủ bằng chứng → kết quả baseline Hough."""
    xs, ys, steps = bar_points(image, bar_cfg)
    lines, segs = detect(xs, ys, hough_cfg)
    rows = eval_rows()
    baseline = np.full((2, len(rows)), np.nan)
    for s, line in enumerate(lines):
        if line is not None:
            baseline[s] = line.x(rows)

    vp = vanishing_row(lines)
    h0 = vp if np.isfinite(vp) and 100 <= vp <= ROI_TOP - 15 else cfg.h_default
    if cfg.collect == "window":
        parts = [window_points(xs, ys, lines[s], s, h0, cfg) for s in (0, 1)]
    else:
        parts = [side_points(xs, ys, lines[s], s, cfg) for s in (0, 1)]
    x = np.concatenate([p[0] for p in parts])
    y = np.concatenate([p[1] for p in parts])
    side = np.concatenate([np.full(len(p[0]), s) for s, p in enumerate(parts)])
    rng = np.random.default_rng(cfg.seed)
    best = (None, -1, None, None)
    for dh in cfg.h_offsets:
        model = Model(min(h0 + dh, ROI_TOP - 15), lines, cfg)   # giữ y − h > 0 trên mọi hàng
        params, count, mask = ransac_fit(x, y, side, model, rng)
        if params is not None and count > best[1]:
            best = (params, count, mask, model)
    params, count, mask, model = best

    used = "hyperbola"
    if params is None or count < cfg.min_points:
        pred, used = baseline, "fallback_hough"
    else:
        pred = model.predict(params, rows)
        if not (np.isfinite(pred).all() and np.all(pred[1] - pred[0] >= 20)):
            pred, used = baseline, "fallback_hough"
    pred = calibrate_hood(pred, cfg.hood_alpha, cfg.hood_beta)
    if return_steps:
        steps.update(centers=(xs, ys), segments=segs, lines=lines, points=(x, y, side), inliers=mask,
                     h=model.h if model else np.nan, params=params, used=used, baseline=baseline)
        return pred, steps
    return pred


def hough_with_hood(image, cfg: HyperbolaConfig = HyperbolaConfig()):
    """Đối chứng công bằng: baseline Hough + CÙNG hiệu chỉnh vùng ca-pô của P (không có hyperbol / RANSAC)."""
    return calibrate_hood(hough_baseline(image), cfg.hood_alpha, cfg.hood_beta)
