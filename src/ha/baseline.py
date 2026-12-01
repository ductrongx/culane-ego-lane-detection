"""Baseline của Hà: điểm tâm vạch (common.bar_points) → Hough xác suất → mỗi bên một đường thẳng x = m·y + q.

Giả định ngầm (điểm gãy): biên làn là đường THẲNG trong ảnh. Trên đường cong, đường thẳng khớp theo
đoạn gần camera (nhiều cạnh nhất) sẽ lệch dần khỏi vạch ở đoạn xa → sai số tăng theo độ cong.
"""
from dataclasses import dataclass

import cv2
import numpy as np

from .common import H, ROI_BOTTOM, W, BarConfig, bar_points, eval_rows


@dataclass(frozen=True)
class HoughConfig:
    threshold: int = 15          # số phiếu tối thiểu trong không gian (ρ, θ)
    min_length: int = 12         # độ dài đoạn tối thiểu (px)
    max_gap: int = 20            # khe hở tối đa được nối (px) — vạch đứt
    min_dxdy: float = 0.3        # |dx/dy| hợp lệ của biên làn (loại đoạn gần dọc giữa / gần ngang)
    max_dxdy: float = 4.0
    cluster_px: float = 25.0     # các đoạn cách biên gần tâm nhất ≤ cluster_px (tại đáy ROI) được gộp
    select: str = "nearest"      # nearest = gần tâm nhất · support = vạch dài nhất · prior = dài × gần vị trí điển hình
    side_x_270: tuple = (239.0, 429.0)   # vị trí điển hình biên trái / phải tại hàng 270 (trung vị nhãn DEV)
    side_x_sd: float = 60.0
    detector: str = "hybrid"     # hybrid = Hough, thay bằng RANSAC khi cặp Hough vô lý · hough = cv2.HoughLinesP · ransac = RANSAC tuần tự trực tiếp trên điểm tâm vạch
    ransac_lines: int = 10       # số đường tối đa tìm tuần tự
    ransac_iters: int = 150
    ransac_tol: float = 2.5      # px
    ransac_min_inliers: int = 20
    ransac_min_span: float = 20.0    # điểm ủng hộ phải trải ít nhất ngần này hàng
    ransac_max_dxdy: float = 4.0
    width_ok: tuple = (146.0, 274.0)  # bề rộng làn hợp lý tại hàng 270 (phân vị 5–95% nhãn DEV) — dùng cho hybrid
    center_ok: tuple = (0.0, 640.0)   # tâm làn hợp lý tại hàng 270 cho hybrid; DEV 5–95% = (270, 388); mặc định = tắt
    ego_center_270: float = 333.0    # tâm làn điển hình tại hàng 270 (trung vị nhãn DEV) — chia trái/phải theo vị trí
    vertical: bool = False       # xử lý vạch gần thẳng đứng giữa ảnh (xe đè vạch / chuyển làn)
    vertical_dxdy: float = 0.3   # |dx/dy| dưới mức này = "gần thẳng đứng" (bị bộ lọc độ dốc loại)
    vertical_band: float = 100.0 # vạch đứng phải nằm trong tâm ảnh ± vertical_band tại hàng 270
    vertical_min_len: float = 60.0   # tổng độ dài đoạn tối thiểu của vạch đứng (px)
    pair: bool = False           # True = chọn CẶP biên theo tiền nghiệm làn (DEV); False = mỗi bên lấy vạch gần tâm nhất
    # Tiền nghiệm làn đang đi, đo trên nhãn DEV (600 ảnh): bề rộng và tâm làn tại hàng 270 / 215
    width_270: float = 187.0
    width_270_sd: float = 40.0
    width_215: float = 84.5
    width_215_sd: float = 20.0
    center_270: float = 333.0
    center_270_sd: float = 35.0
    virtual_support: float = 15.0   # "độ dài vạch" quy ước cho biên ảo suy từ bên kia + bề rộng làn


@dataclass(frozen=True)
class Line:
    m: float   # dx/dy
    q: float   # x tại y = 0

    def x(self, y):
        return self.m * np.asarray(y, dtype=np.float64) + self.q


def center_image(xs, ys) -> np.ndarray:
    """Ảnh nhị phân chỉ gồm các điểm tâm vạch — đầu vào của Hough."""
    img = np.zeros((H, W), np.uint8)
    img[ys.astype(int), np.clip(np.round(xs).astype(int), 0, W - 1)] = 255
    return img


def hough_segments(points_img: np.ndarray, cfg: HoughConfig) -> np.ndarray:
    seg = cv2.HoughLinesP(points_img, 1, np.pi / 180, cfg.threshold,
                          minLineLength=cfg.min_length, maxLineGap=cfg.max_gap)
    return np.zeros((0, 4)) if seg is None else np.asarray(seg, dtype=np.float64).reshape(-1, 4)


def fit_side(segs: np.ndarray, side: int, cfg: HoughConfig):
    """side 0 = trái (dx/dy < 0), 1 = phải (dx/dy > 0). Chọn cụm đoạn gần tâm ảnh nhất ở đáy ROI, khớp 1 đường."""
    x1, y1, x2, y2 = segs.T if len(segs) else (np.zeros(0),) * 4
    dy = y2 - y1
    ok = np.abs(dy) > 1e-6
    m = np.where(ok, (x2 - x1) / np.where(ok, dy, 1), np.nan)
    sign_ok = (m < 0) if side == 0 else (m > 0)
    valid = ok & sign_ok & (np.abs(m) >= cfg.min_dxdy) & (np.abs(m) <= cfg.max_dxdy)
    if not valid.any():
        return None
    x1, y1, x2, y2, m = x1[valid], y1[valid], x2[valid], y2[valid], m[valid]
    x_bottom = x1 + m * (ROI_BOTTOM - y1)
    center = W / 2
    on_side = (x_bottom < center + 40) if side == 0 else (x_bottom > center - 40)
    if not on_side.any():
        return None
    if cfg.select == "nearest":
        ref = x_bottom[on_side].max() if side == 0 else x_bottom[on_side].min()   # biên làn đang đi = gần tâm nhất
    else:
        # gom cụm theo x tại đáy ROI, chấm điểm mỗi cụm theo tổng độ dài (× tiền nghiệm vị trí nếu 'prior')
        xb, ln = x_bottom[on_side], np.hypot(x2 - x1, y2 - y1)[on_side]
        best, ref = -1.0, None
        for c in xb:
            near = np.abs(xb - c) <= cfg.cluster_px
            score = ln[near].sum()
            if cfg.select == "prior":
                x270 = (x1 + m * (270 - y1))[on_side][near].mean()
                score *= np.exp(-0.5 * ((x270 - cfg.side_x_270[side]) / cfg.side_x_sd) ** 2)
            if score > best:
                best, ref = score, c
    keep = on_side & (np.abs(x_bottom - ref) <= cfg.cluster_px)
    # khớp bình phương tối thiểu trên các điểm rải đều theo từng đoạn, trọng số = độ dài đoạn
    ys, xs = [], []
    for a, b, c, d in zip(x1[keep], y1[keep], x2[keep], y2[keep]):
        n = max(2, int(np.hypot(c - a, d - b) // 4))
        t = np.linspace(0, 1, n)
        xs.append(a + t * (c - a))
        ys.append(b + t * (d - b))
    xs, ys = np.concatenate(xs), np.concatenate(ys)
    m_fit, q_fit = np.polyfit(ys, xs, 1)
    return Line(float(m_fit), float(q_fit))


def _segment_lines(segs, cfg):
    """(m, x_bottom, độ dài) của các đoạn hợp lệ, kèm toạ độ."""
    x1, y1, x2, y2 = segs.T if len(segs) else (np.zeros(0),) * 4
    dy = y2 - y1
    ok = np.abs(dy) > 1e-6
    m = np.where(ok, (x2 - x1) / np.where(ok, dy, 1), np.nan)
    valid = ok & (np.abs(m) >= cfg.min_dxdy) & (np.abs(m) <= cfg.max_dxdy)
    return x1[valid], y1[valid], x2[valid], y2[valid], m[valid]


def _fit_segments(x1, y1, x2, y2):
    ys, xs = [], []
    for a, b, c, d in zip(x1, y1, x2, y2):
        n = max(2, int(np.hypot(c - a, d - b) // 4))
        t = np.linspace(0, 1, n)
        xs.append(a + t * (c - a))
        ys.append(b + t * (d - b))
    m_fit, q_fit = np.polyfit(np.concatenate(ys), np.concatenate(xs), 1)
    return Line(float(m_fit), float(q_fit))


def side_candidates(segs, side, cfg):
    """Mọi ứng viên biên của một bên: gom đoạn cùng dấu độ dốc theo x tại đáy ROI (khe > cluster_px thì tách cụm).
    Trả list (Line, tổng độ dài đoạn)."""
    x1, y1, x2, y2, m = _segment_lines(segs, cfg)
    keep = (m < 0) if side == 0 else (m > 0)
    x1, y1, x2, y2, m = x1[keep], y1[keep], x2[keep], y2[keep], m[keep]
    if not len(m):
        return []
    xb = x1 + m * (ROI_BOTTOM - y1)
    length = np.hypot(x2 - x1, y2 - y1)
    order = np.argsort(xb)
    groups, cur = [], [order[0]]
    for a, b in zip(order, order[1:]):
        if xb[b] - xb[a] > cfg.cluster_px:
            groups.append(cur)
            cur = []
        cur.append(b)
    groups.append(cur)
    return [(_fit_segments(x1[g], y1[g], x2[g], y2[g]), float(length[g].sum())) for g in groups]


def lane_width(y, cfg):
    """Bề rộng làn điển hình theo hàng (tuyến tính qua hai mốc DEV)."""
    slope = (cfg.width_270 - cfg.width_215) / 55.0
    return cfg.width_215 + slope * (np.asarray(y, np.float64) - 215)


def select_pair(segs, cfg):
    """Chọn cặp (trái, phải) cực đại: log(1+độ dài trái) + log(1+độ dài phải) − ½·Σ((giá trị − tiền nghiệm)/sd)²
    trên bề rộng làn ở hàng 270, 215 và tâm làn ở hàng 270. Mỗi bên có thêm ứng viên ẢO = bên kia ∓ bề rộng làn,
    để khi vạch thật mờ / đứt thì không phải lấy vạch của làn kế bên."""
    cands = [side_candidates(segs, s, cfg) for s in (0, 1)]
    slope = (cfg.width_270 - cfg.width_215) / 55.0
    offset = cfg.width_215 - slope * 215          # w(y) = slope·y + offset
    pool = [list(c) for c in cands]
    for line, _ in cands[1]:                      # trái ảo = phải − w(y)
        pool[0].append((Line(line.m - slope, line.q - offset), -1.0))
    for line, _ in cands[0]:                      # phải ảo = trái + w(y)
        pool[1].append((Line(line.m + slope, line.q + offset), -1.0))
    best, best_score = (None, None), -np.inf
    for L, sl in pool[0]:
        for R, sr in pool[1]:
            if sl < 0 and sr < 0:
                continue                          # cần ít nhất một biên thật
            w270, w215 = R.x(270) - L.x(270), R.x(215) - L.x(215)
            if w215 <= 10 or w270 <= 10:
                continue
            c270 = (R.x(270) + L.x(270)) / 2
            sup = np.log1p(sl if sl >= 0 else cfg.virtual_support) + np.log1p(sr if sr >= 0 else cfg.virtual_support)
            prior = (((w270 - cfg.width_270) / cfg.width_270_sd) ** 2 + ((w215 - cfg.width_215) / cfg.width_215_sd) ** 2
                     + ((c270 - cfg.center_270) / cfg.center_270_sd) ** 2)
            score = sup - 0.5 * prior
            if score > best_score:
                best, best_score = (L, R), score
    return best


def vertical_line(segs, cfg):
    """Vạch gần thẳng đứng mạnh nhất gần tâm ảnh: gom đoạn có |dx/dy| < vertical_dxdy theo x ở hàng 270."""
    x1, y1, x2, y2 = segs.T if len(segs) else (np.zeros(0),) * 4
    dy = y2 - y1
    ok = np.abs(dy) > 1e-6
    m = np.where(ok, (x2 - x1) / np.where(ok, dy, 1), np.nan)
    keep = ok & (np.abs(m) < cfg.vertical_dxdy)
    if not keep.any():
        return None
    x1, y1, x2, y2, m = x1[keep], y1[keep], x2[keep], y2[keep], m[keep]
    x270 = x1 + m * (270 - y1)
    near = np.abs(x270 - W / 2) <= cfg.vertical_band
    if not near.any():
        return None
    x1, y1, x2, y2, x270 = x1[near], y1[near], x2[near], y2[near], x270[near]
    length = np.hypot(x2 - x1, y2 - y1)
    best, best_len = None, 0.0
    for c in x270:
        g = np.abs(x270 - c) <= cfg.cluster_px
        if length[g].sum() > best_len:
            best, best_len = g, length[g].sum()
    if best_len < cfg.vertical_min_len:
        return None
    return _fit_segments(x1[best], y1[best], x2[best], y2[best])


def ransac_candidates(xs, ys, cfg, seed=0):
    """RANSAC tuần tự trên điểm tâm vạch: mỗi lượt tìm đường x = m·y + q có nhiều điểm ủng hộ nhất (không lọc dấu
    độ dốc → giữ được vạch gần thẳng đứng), bỏ các điểm đó rồi tìm tiếp. Trả list (Line, số điểm ủng hộ)."""
    rng = np.random.default_rng(seed)
    alive = np.ones(len(xs), bool)
    out = []
    for _ in range(cfg.ransac_lines):
        idx = np.flatnonzero(alive)
        if len(idx) < cfg.ransac_min_inliers:
            break
        best = None
        for _ in range(cfg.ransac_iters):
            i, j = rng.choice(idx, 2, replace=False)
            if abs(ys[j] - ys[i]) < 8:
                continue
            m = (xs[j] - xs[i]) / (ys[j] - ys[i])
            if abs(m) > cfg.ransac_max_dxdy:
                continue
            q = xs[i] - m * ys[i]
            inl = idx[np.abs(xs[idx] - (m * ys[idx] + q)) <= cfg.ransac_tol]
            if best is None or len(inl) > len(best):
                best = inl
        if best is None or len(best) < cfg.ransac_min_inliers:
            break
        for _ in range(2):   # khớp lại bình phương tối thiểu trên inlier
            m, q = np.polyfit(ys[best], xs[best], 1)
            best = idx[np.abs(xs[idx] - (m * ys[idx] + q)) <= cfg.ransac_tol]
        alive[best] = False
        if np.ptp(ys[best]) >= cfg.ransac_min_span and abs(m) <= cfg.ransac_max_dxdy:
            out.append((Line(float(m), float(q)), len(best)))
    return out


def ego_from_candidates(cands, cfg):
    """Biên trái = ứng viên gần nhất bên trái tâm làn điển hình (hàng 270), biên phải = gần nhất bên phải."""
    c = cfg.ego_center_270
    left = [l for l, _ in cands if l.x(270) < c]
    right = [r for r, _ in cands if r.x(270) >= c]
    L = max(left, key=lambda l: l.x(270)) if left else None
    R = min(right, key=lambda r: r.x(270)) if right else None
    return L, R


def ego_lines(segs, cfg):
    """Hai biên làn đang đi: chọn cặp theo tiền nghiệm, hoặc mỗi bên vạch gần tâm nhất (mặc định).
    vertical=True: nếu có vạch gần thẳng đứng giữa ảnh (bị lọc độ dốc loại), thử ghép nó làm biên trái hoặc phải
    với vạch gần nhất phía bên kia; chọn cách ghép có bề rộng làn ở hàng 270 gần mức điển hình (DEV) hơn,
    và chỉ thay kết quả cũ nếu bề rộng của nó hợp lý hơn."""
    if cfg.pair:
        return select_pair(segs, cfg)
    lines = (fit_side(segs, 0, cfg), fit_side(segs, 1, cfg))
    if not cfg.vertical:
        return lines
    v = vertical_line(segs, cfg)
    if v is None:
        return lines
    vx = v.x(270)
    left = [(l, l.x(270)) for l, _ in side_candidates(segs, 0, cfg) if l.x(270) < vx - 60]
    right = [(r, r.x(270)) for r, _ in side_candidates(segs, 1, cfg) if r.x(270) > vx + 60]
    options = []
    if right:
        r, rx = min(right, key=lambda t: t[1])
        options.append(((v, r), rx - vx))
    if left:
        l, lx = max(left, key=lambda t: t[1])
        options.append(((l, v), vx - lx))
    if not options:
        return lines
    cand, width = min(options, key=lambda o: abs(o[1] - cfg.width_270))
    if lines[0] is not None and lines[1] is not None:
        old = lines[1].x(270) - lines[0].x(270)
        if abs(old - cfg.width_270) <= abs(width - cfg.width_270):
            return lines
    return cand


def vanishing_row(lines) -> float:
    """Hàng của điểm tụ (giao hai đường thẳng) — dùng làm ước lượng chân trời h cho P."""
    left, right = lines
    if left is None or right is None or abs(left.m - right.m) < 1e-6:
        return np.nan
    return (right.q - left.q) / (left.m - right.m)


def _plausible(lines, cfg):
    L, R = lines
    if L is None or R is None:
        return False
    w = R.x(270) - L.x(270)
    c = (R.x(270) + L.x(270)) / 2
    return cfg.width_ok[0] <= w <= cfg.width_ok[1] and cfg.center_ok[0] <= c <= cfg.center_ok[1]


def detect(xs, ys, cfg):
    """Hai biên làn đang đi từ điểm tâm vạch: Hough (mặc định), RANSAC tuần tự trực tiếp, hoặc hybrid
    (Hough; chỉ khi cặp Hough thiếu biên / bề rộng làn vô lý mới thay bằng cặp RANSAC có bề rộng hợp lý)."""
    if cfg.detector == "hybrid":
        segs = hough_segments(center_image(xs, ys), cfg)
        lines = ego_lines(segs, cfg)
        if not _plausible(lines, cfg):
            alt = ego_from_candidates(ransac_candidates(xs, ys, cfg), cfg)
            if _plausible(alt, cfg):
                return alt, segs
        return lines, segs
    if cfg.detector == "ransac":
        cands = ransac_candidates(xs, ys, cfg)
        segs = np.array([[l.x(ROI_BOTTOM), ROI_BOTTOM, l.x(200), 200] for l, _ in cands]).reshape(-1, 4)
        return ego_from_candidates(cands, cfg), segs
    segs = hough_segments(center_image(xs, ys), cfg)
    return ego_lines(segs, cfg), segs


def hough_baseline(image, bar_cfg: BarConfig = BarConfig(), cfg: HoughConfig = HoughConfig(), return_steps=False):
    """Trả (2, 22) vị trí x của biên trái/phải tại ROWS (NaN nếu không tìm được)."""
    xs, ys, steps = bar_points(image, bar_cfg)
    lines, segs = detect(xs, ys, cfg)
    rows = eval_rows()
    pred = np.full((2, len(rows)), np.nan)
    for side, line in enumerate(lines):
        if line is not None:
            pred[side] = line.x(rows)
    if return_steps:
        steps.update(centers=(xs, ys), segments=segs, lines=lines, vanishing_row=vanishing_row(lines))
        return pred, steps
    return pred
