"""Pipeline hai biên làn của Hạo (v0 -> v0.1 -> v0.2), dùng lại bước ① ridge và ④ khớp P của Đức.

v0  : ① ridge_response (Đức) -> ② đỉnh mỗi hàng, nối từ dưới lên thành sợi -> ③ chọn cặp sợi theo hình học làn
v0.1: (a) nối sợi bằng parabol, (b) bỏ phạt điểm tụ, (b2) phạt "hai vạch cong cùng kiểu", (c) tiếp tuyến vùng sát nắp xe
v0.2 (chốt): HaoLaneDetectorV01(curve_link=False, term_weights=(1, 1, 0)) + P của Đức + tangent_extension
v0.3 (video): + accumulate_ridge;  v0.4: + HaoLaneTrackerV04 (kỳ vọng từ khung trước)
v0.5 (video): lưới hàng theo camera (video_rows, ridge_on_rows) + fit_boundary (thẳng / parabol theo kiểm chứng chéo)
"""
from dataclasses import dataclass, field

import cv2
import numpy as np
from scipy.ndimage import gaussian_filter1d, maximum_filter1d

from lane_curvature.baselines import robust_fit
from lane_curvature.features import ROWS, SEARCH_ROWS, LanePoints, Observations, observe, ridge_response

PEAK_MIN = 6.0  # cùng ngưỡng đỉnh của Đức
BOTTOM_Y = 270  # hàng thấp nhất còn tín hiệu (SEARCH_ROWS)


def weight_of(ridge_value):
    """Trọng số điểm như Đức: w = clip(ridge / 14, 0.4, 2)."""
    return float(np.clip(ridge_value / 14, .4, 2))


def robust_center_scale(values):
    """Kỳ vọng từ dữ liệu: (trung vị, IQR / 1.35) — IQR/1.35 ≈ độ lệch chuẩn nếu phân bố chuẩn."""
    q25, q50, q75 = np.percentile(values, [25, 50, 75])
    return float(q50), float(max((q75 - q25) / 1.35, 1e-6))


def line_fit(ys, xs):
    """Đường thẳng x = m·y + c khớp bình phương tối thiểu; trả (m, c)."""
    m, c = np.polyfit(ys, xs, 1)
    return float(m), float(c)


def vanishing_row(m_left, c_left, m_right, c_right):
    """Hàng hai đường gặp nhau: m_L·y + c_L = m_R·y + c_R  ->  y = (c_R − c_L) / (m_L − m_R)."""
    return (c_right - c_left) / (m_left - m_right)


def row_peaks(ridge_row):
    """Đỉnh cục bộ của một hàng: ridge[x] ≥ 6 và là max trong cửa sổ ±4 px."""
    local_max = maximum_filter1d(ridge_row, 9)
    return np.flatnonzero((ridge_row >= PEAK_MIN) & (ridge_row == local_max))


@dataclass
class LanePriors:
    """Kỳ vọng hình học làn (trung vị, độ rộng) lấy từ nhãn DEV: bề rộng & tâm làn ở y = 270, hàng điểm tụ."""
    width: tuple
    middle: tuple
    vanish_y: tuple
    vanish_x: float

    @classmethod
    def from_samples(cls, samples):
        """Tính kỳ vọng từ nhãn (chỉ gọi với DEV)."""
        ys = ROWS[SEARCH_ROWS]
        widths, middles, vanish_ys, vanish_xs = [], [], [], []
        for s in samples:
            (ml, cl), (mr, cr) = [line_fit(ys, side[SEARCH_ROWS]) for side in s.truth]
            xl, xr = ml * BOTTOM_Y + cl, mr * BOTTOM_Y + cr
            yv = vanishing_row(ml, cl, mr, cr)
            widths.append(xr - xl)
            middles.append((xl + xr) / 2)
            vanish_ys.append(yv)
            vanish_xs.append(ml * yv + cl)
        return cls(robust_center_scale(widths), robust_center_scale(middles),
                   robust_center_scale(vanish_ys), float(np.median(vanish_xs)))


@dataclass
class Strand:
    """Một sợi = chuỗi điểm vạch nối qua các hàng (chỉ số hàng trong row_y, x, trọng số).
    row_y = toạ độ y của lưới hàng; mặc định lưới của Đức (ROWS), chế độ video truyền lưới theo camera."""
    rows: list = field(default_factory=list)
    xs: list = field(default_factory=list)
    weights: list = field(default_factory=list)
    row_y: np.ndarray = field(default_factory=lambda: ROWS, repr=False)

    def add(self, row, x, weight):
        """Thêm một điểm vào đầu trên của sợi."""
        self.rows.append(row)
        self.xs.append(float(x))
        self.weights.append(weight)

    def predict_x(self, row, vanish_x, vanish_y):
        """Vị trí dự đoán ở hàng `row`.
        ≥ 2 điểm: ngoại suy thẳng theo 2 điểm cuối; 1 điểm: hướng về điểm tụ, x = x0 + (x0 − x_v)·(y − y0)/(y0 − y_v)."""
        y = self.row_y[row]
        if len(self.rows) >= 2:
            (y1, x1), (y0, x0) = (self.row_y[self.rows[-2]], self.xs[-2]), (self.row_y[self.rows[-1]], self.xs[-1])
            return x0 + (x0 - x1) * (y - y0) / (y0 - y1)
        y0, x0 = self.row_y[self.rows[-1]], self.xs[-1]
        return x0 + (x0 - vanish_x) * (y - y0) / (y0 - vanish_y)

    @property
    def strength(self):
        """Độ mạnh của sợi: S = Σ trọng số điểm."""
        return float(np.sum(self.weights))

    def line(self):
        """Đường thẳng (m, c) khớp các điểm của sợi; nhớ lại sau lần đầu (chỉ gọi khi sợi đã xây xong)."""
        if getattr(self, "_line", None) is None:
            self._line = line_fit(self.row_y[self.rows], np.array(self.xs))
        return self._line

    def to_lane_points(self):
        """Đổi sang LanePoints của Đức (hàng tăng dần)."""
        order = np.argsort(self.rows)
        return LanePoints(np.array(self.rows)[order], np.array(self.xs)[order], np.array(self.weights)[order])


@dataclass
class HaoLaneDetectorV0:
    """Bộ tìm hai biên làn v0: nối sợi + chọn cặp. Trả Observations để chạy B0 / B1 / P của Đức."""
    priors: LanePriors
    alpha: float = 1.0
    link_tol: float = 8.0
    max_gap: int = 6
    min_points: int = 3
    term_weights: tuple = (1.0, 1.0, 1.0)  # hệ số cho (z_w², z_m², z_v²); (0, 0, 0) = không phạt hình học (ablation)
    row_y: np.ndarray = field(default_factory=lambda: ROWS, repr=False)              # lưới hàng (mặc định của Đức)
    search_rows: np.ndarray = field(default_factory=lambda: SEARCH_ROWS, repr=False)  # hàng được tìm vạch

    def make_strand(self):
        """Tạo sợi rỗng; lớp con (v0.1) đổi sang kiểu sợi khác."""
        return Strand(row_y=self.row_y)

    def build_strands(self, ridge):
        """Bước ②: đi từ hàng 270 lên 215; mỗi đỉnh nối vào sợi có vị trí dự đoán gần nhất (≤ link_tol, khoảng trống ≤ max_gap hàng),
        ghép tham lam theo khoảng cách nhỏ nhất; đỉnh không nối được mở sợi mới."""
        vx, vy = self.priors.vanish_x, self.priors.vanish_y[0]
        strands = []
        for row in np.flatnonzero(self.search_rows)[::-1]:
            peaks = row_peaks(ridge[row])
            alive = [s for s in strands if s.rows[-1] - row <= self.max_gap]
            pairs = sorted((abs(s.predict_x(row, vx, vy) - x), i, j)
                           for i, s in enumerate(alive) for j, x in enumerate(peaks))
            used_strand, used_peak = set(), set()
            for distance, i, j in pairs:
                if distance > self.link_tol or i in used_strand or j in used_peak:
                    continue
                alive[i].add(row, peaks[j], weight_of(ridge[row, peaks[j]]))
                used_strand.add(i)
                used_peak.add(j)
            for j, x in enumerate(peaks):
                if j not in used_peak:
                    strand = self.make_strand()
                    strand.add(row, x, weight_of(ridge[row, x]))
                    strands.append(strand)
        return [s for s in strands if len(s.rows) >= self.min_points]

    def pair_score(self, left, right):
        """Bước ③: score = S_L + S_R − α·(k_w·z_w² + k_m·z_m² + k_v·z_v²); −inf nếu sai dấu độ dốc hoặc trái không nằm bên trái."""
        (ml, cl), (mr, cr) = left.line(), right.line()
        if not (ml < 0 < mr):  # trái nghiêng "/", phải nghiêng "\" (trục y hướng xuống)
            return -np.inf
        xl, xr = ml * BOTTOM_Y + cl, mr * BOTTOM_Y + cr
        if xr - xl < 20:
            return -np.inf
        z = [(value - center) / scale for value, (center, scale) in (
            (xr - xl, self.priors.width), ((xl + xr) / 2, self.priors.middle),
            (vanishing_row(ml, cl, mr, cr), self.priors.vanish_y))]
        return left.strength + right.strength - self.alpha * float(np.dot(self.term_weights, np.square(z)))

    def choose_pair(self, strands):
        """Thử mọi cặp (trái, phải), trả cặp điểm cao nhất hoặc None.
        Lọc dấu độ dốc trước (trái m < 0, phải m > 0) -> bỏ sẵn các cặp mà pair_score chắc chắn trả −inf;
        giữ thứ tự duyệt nên kết quả y hệt bản thử n·(n−1) cặp."""
        lefts = [s for s in strands if s.line()[0] < 0]
        rights = [s for s in strands if s.line()[0] > 0]
        best, best_score = None, -np.inf
        for left in lefts:
            for right in rights:
                score = self.pair_score(left, right)
                if score > best_score:
                    best, best_score = (left, right), score
        return best

    def observe(self, image):
        """Chạy ①②③; không có cặp hợp lệ thì dùng lại observe của Đức (ghi nhận qua thuộc tính fallback)."""
        ridge = ridge_response(image)
        pair = self.choose_pair(self.build_strands(ridge))
        if pair is None:
            self.fallback = True
            return observe(image)
        self.fallback = False
        guides = np.array([np.polyval(s.line(), ROWS) for s in pair])
        return Observations(ridge, guides, tuple(s.to_lane_points() for s in pair))


# ---------------- v0.1: thành phần xử lý độ cong ----------------
SIGNAL_CENTER, SIGNAL_HALF = 242.5, 27.5  # vùng có tín hiệu y 215..270 -> t ∈ [−1, 1]
ROW_270 = int(np.flatnonzero(ROWS == BOTTOM_Y)[0])


def to_t(y):
    """Chuẩn hoá hàng về t ∈ [−1, 1] trên vùng có tín hiệu: t = (y − 242.5) / 27.5."""
    return (np.asarray(y, float) - SIGNAL_CENTER) / SIGNAL_HALF


def quadratic_coefficient(ys, xs):
    """Hệ số bậc 2 a của x(t) = a·t² + b·t + c (bình phương tối thiểu) – đo độ cong trong vùng có tín hiệu."""
    return float(np.polyfit(to_t(ys), xs, 2)[0])


def curvature_difference_prior(samples):
    """Kỳ vọng của a_L − a_R từ nhãn DEV: (trung vị, IQR/1.35)."""
    ys = ROWS[SEARCH_ROWS]
    diffs = [quadratic_coefficient(ys, s.truth[0][SEARCH_ROWS]) - quadratic_coefficient(ys, s.truth[1][SEARCH_ROWS])
             for s in samples]
    return robust_center_scale(diffs)


def tangent_extension(curves):
    """Bước ④ (c): giữ đường ở y ≤ 270, thay phần y > 270 bằng tiếp tuyến tại y = 270:
    x(y) = x(270) + s·(y − 270), s = (x(270) − x(265)) / 5 (sai phân lùi trên chính đường đã khớp)."""
    out = np.array(curves, float, copy=True)
    slope = (out[:, ROW_270] - out[:, ROW_270 - 1]) / (ROWS[ROW_270] - ROWS[ROW_270 - 1])
    below = ROWS > BOTTOM_Y
    out[:, below] = out[:, [ROW_270]] + slope[:, None] * (ROWS[below] - BOTTOM_Y)
    return out


# ---------------- v0.3: video ----------------
def accumulate_ridge(previous, ridge, decay=0.9):
    """Cộng dồn ridge qua các khung video: R̃_t = max(R_t, λ·R̃_{t−1}).
    Vạch giữ vị trí ngang qua các khung còn đoạn đứt trôi dọc -> lấy max có suy giảm nối các đoạn lại.
    previous = None (khung đầu) hoặc decay = 0 -> trả nguyên ridge (= v0.2)."""
    if previous is None or decay == 0:
        return ridge
    return np.maximum(ridge, decay * previous)


class CurvedStrand(Strand):
    """Sợi dự đoán hàng trên bằng parabol khi đủ điểm (a)."""

    def predict_x(self, row, vanish_x, vanish_y):
        """≥ 3 điểm: parabol x = p(y) qua ≤ 6 điểm cuối, trả p(y_hàng); ít hơn: như v0."""
        if len(self.rows) >= 3:
            ys, xs = self.row_y[self.rows[-6:]], np.array(self.xs[-6:])
            return float(np.polyval(np.polyfit(ys, xs, 2), self.row_y[row]))
        return super().predict_x(row, vanish_x, vanish_y)

    def curvature(self):
        """Hệ số bậc 2 của sợi (nhớ sau lần đầu); None nếu < 3 điểm."""
        if getattr(self, "_curv", "unset") == "unset":
            self._curv = quadratic_coefficient(self.row_y[self.rows], np.array(self.xs)) if len(self.rows) >= 3 else None
        return self._curv


@dataclass
class HaoLaneDetectorV01(HaoLaneDetectorV0):
    """v0 + (a) nối parabol + (b) tắt/giữ phạt điểm tụ + (b2) phạt cùng độ cong. (c) làm ở bước ④ bằng tangent_extension."""
    curve_link: bool = True
    k_curv: float = 0.0
    curv_prior: tuple = (0.0, 1.0)

    def make_strand(self):
        """Sợi parabol nếu bật (a), ngược lại sợi thẳng như v0."""
        return CurvedStrand(row_y=self.row_y) if self.curve_link else Strand(row_y=self.row_y)

    def pair_score(self, left, right):
        """Điểm v0 (với term_weights) − α·k_c·z_c², z_c = (a_L − a_R − trung vị)/độ rộng; bỏ z_c nếu sợi không có độ cong."""
        base = super().pair_score(left, right)
        if not np.isfinite(base) or self.k_curv == 0:
            return base
        curvatures = [s.curvature() if isinstance(s, CurvedStrand) else None for s in (left, right)]
        if None in curvatures:
            return base
        center, scale = self.curv_prior
        z_c = (curvatures[0] - curvatures[1] - center) / scale
        return base - self.alpha * self.k_curv * z_c ** 2


@dataclass
class HaoLaneTrackerV04(HaoLaneDetectorV01):
    """v0.3 + kỳ vọng theo thời gian ở bước ③: phạt lệch khỏi cặp khung trước, loại cặp ngoài cổng ±gate_px.
    previous = (x_L, x_R) ở y = 270 của khung trước; None -> chọn tự do như v0.3."""
    k_time: float = 1.0
    sigma_time: float = 10.0
    gate_px: float = 30.0
    previous: tuple = None

    def pair_score(self, left, right):
        """score_v0.3 − α·k_t·Σ ((x_s − x_s_trước)/σ_t)²; −inf nếu một bên lệch quá cổng."""
        base = super().pair_score(left, right)
        if self.previous is None or not np.isfinite(base):
            return base
        dx = np.array([np.polyval(s.line(), BOTTOM_Y) for s in (left, right)]) - np.asarray(self.previous)
        if np.any(np.abs(dx) > self.gate_px):
            return -np.inf
        return base - self.alpha * self.k_time * float(np.sum(np.square(dx / self.sigma_time)))




# ---------------- v0.5: chế độ video – lưới hàng theo camera ----------------
VIDEO_TOP_Y = 215  # hàng trên cùng giữ như lưới của Đức


def video_rows(bottom_y, top_y=VIDEO_TOP_Y, step=5):
    """Lưới hàng video: y = top_y, top_y + 5, …, bottom_y (bottom_y = hàng cuối ngay trên nắp xe của camera)."""
    return np.arange(top_y, bottom_y + 1, step)


def ridge_on_rows(image, row_y):
    """① của Đức (ridge_response) trên lưới hàng tuỳ ý, KHÔNG chặn vùng y > 270:
    R(x) = max_d [I(x) − max(I(x − d), I(x + d))], d ∈ {2, 4, 7, 10}; nhân mặt nạ trắng ∪ vàng (HSV); làm mượt ngang σ = 1."""
    gray = cv2.GaussianBlur(cv2.cvtColor(image, cv2.COLOR_BGR2GRAY).astype(np.float32), (3, 3), .65)[row_y]
    hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)[row_y]
    yellow = cv2.inRange(hsv, (12, 60, 80), (45, 255, 255)) > 0
    white = cv2.inRange(hsv, (0, 0, 75), (180, 85, 255)) > 0
    response = np.zeros_like(gray)
    for d in (2, 4, 7, 10):
        padded = np.pad(gray, ((0, 0), (d, d)), mode="edge")
        np.maximum(response, gray - np.maximum(padded[:, :-2 * d], padded[:, 2 * d:]), out=response)
    return gaussian_filter1d(response * (white | yellow), 1.0, axis=1)


def tangent_fill(x, row_y, y_low, y_high):
    """Ngoài khoảng [y_low, y_high] mà sợi phủ: thay bằng tiếp tuyến tại đầu mút, x(y) = x(y_e) + s·(y − y_e),
    s = sai phân của chính đường đã khớp ở hai hàng sát đầu mút (giống tangent_extension, nhưng cho cả hai đầu)."""
    out = np.array(x, float, copy=True)
    inside = np.flatnonzero((row_y >= y_low) & (row_y <= y_high))
    if inside.size < 2:
        return out
    lo, hi = inside[0], inside[-1]
    slope_lo = (out[lo + 1] - out[lo]) / (row_y[lo + 1] - row_y[lo])
    slope_hi = (out[hi] - out[hi - 1]) / (row_y[hi] - row_y[hi - 1])
    out[:lo] = out[lo] + slope_lo * (row_y[:lo] - row_y[lo])
    out[hi + 1:] = out[hi] + slope_hi * (row_y[hi + 1:] - row_y[hi])
    return out


def fit_boundary(ys, xs, weights, row_y, n_bands=4, min_gain_px=0.5, huber_px=3.0):
    """④ chế độ video cho một biên: khớp IRLS Huber (robust_fit của Đức) trên t = (y − giữa) / nửa khoảng lưới,
    x = c + b·t (thẳng) hoặc x = c + b·t + a·t² (parabol).
    Chọn parabol nếu sai số kiểm chứng chéo (bỏ lần lượt từng dải hàng, đo |x̂ − x| TB ở dải bị bỏ) nhỏ hơn thẳng ≥ min_gain_px.
    Ngoài khoảng sợi phủ -> tiếp tuyến. Trả (x trên row_y, có chọn parabol không)."""
    ys, xs, weights = (np.asarray(v, float) for v in (ys, xs, weights))
    middle, half = (row_y[0] + row_y[-1]) / 2, (row_y[-1] - row_y[0]) / 2
    t, t_grid = (ys - middle) / half, (row_y - middle) / half
    bands = np.minimum(((ys - row_y[0]) / (row_y[-1] - row_y[0] + 1e-9) * n_bands).astype(int), n_bands - 1)
    basis = np.polynomial.polynomial.polyvander

    def fit(degree, keep):
        """Hệ số IRLS Huber của đa thức bậc `degree` trên các điểm `keep`."""
        return robust_fit(basis(t[keep], degree), xs[keep], weights[keep], huber_px)

    def held_out_error(degree):
        """Sai số TB trên dải bị bỏ, trung bình qua các dải; inf nếu phần còn lại không đủ điểm."""
        errors = []
        for band in np.unique(bands):
            train = bands != band
            if np.unique(ys[train]).size < degree + 2:
                return np.inf
            errors.append(np.mean(np.abs(basis(t[~train], degree) @ fit(degree, train) - xs[~train])))
        return float(np.mean(errors))

    curved = np.unique(bands).size >= 3 and held_out_error(1) - held_out_error(2) >= min_gain_px
    degree = 2 if curved else 1
    x = basis(t_grid, degree) @ fit(degree, np.ones(ys.size, bool))
    return tangent_fill(x, row_y, ys.min(), ys.max()), bool(curved)


if __name__ == "__main__":  # tự kiểm: tiếp tuyến giữ nguyên đường thẳng, và cắt đúng độ cong của parabol
    line = np.array([2.0 * ROWS + 1, -1.5 * ROWS + 900])
    assert np.allclose(tangent_extension(line), line)
    parabola = np.array([0.01 * (ROWS - 215) ** 2 + 100] * 2)
    ext = tangent_extension(parabola)
    assert np.allclose(ext[:, ROWS <= BOTTOM_Y], parabola[:, ROWS <= BOTTOM_Y])
    assert np.all(ext[:, ROWS > BOTTOM_Y] < parabola[:, ROWS > BOTTOM_Y])
    assert vanishing_row(-1, 0, 1, 0) == 0
    r0, r1 = np.array([[10.0, 0.0]]), np.array([[0.0, 4.0]])
    assert np.array_equal(accumulate_ridge(None, r1), r1)                 # khung đầu: giữ nguyên
    assert np.allclose(accumulate_ridge(r0, r1, 0.9), [[9.0, 4.0]])       # đỉnh cũ suy giảm 0,9, đỉnh mới giữ
    assert np.array_equal(accumulate_ridge(r0, r1, 0), r1)                # λ = 0 -> v0.2
    priors = LanePriors(width=(187, 29), middle=(333, 28), vanish_y=(169, 5), vanish_x=318)
    left, right = Strand(), Strand()
    for row in range(7, 12):  # y 250..270; trái x = −2y + 780, phải x = 2y − 110 -> ở y=270: 240 và 430
        left.add(row, -2 * ROWS[row] + 780, 1.0)
        right.add(row, 2 * ROWS[row] - 110, 1.0)
    tracker = HaoLaneTrackerV04(priors)
    free = tracker.pair_score(left, right)                          # chưa có khung trước = v0.3
    tracker.previous = (245.0, 430.0)                               # lệch 5 px -> phạt (5/10)² = 0.25
    assert np.isclose(tracker.pair_score(left, right), free - 0.25)
    tracker.previous = (200.0, 430.0)                               # lệch 40 px > cổng 30 -> loại
    assert tracker.pair_score(left, right) == -np.inf
    rng = np.random.default_rng(0)
    image = rng.integers(0, 255, (360, 640, 3), dtype=np.uint8)
    assert np.allclose(ridge_on_rows(image, ROWS)[SEARCH_ROWS], ridge_response(image)[SEARCH_ROWS])  # đúng công thức Đức
    rows_v = video_rows(325)
    assert rows_v[0] == 215 and rows_v[-1] == 325
    line_x = tangent_fill(3.0 * rows_v, rows_v, 250, 300)
    assert np.allclose(line_x, 3.0 * rows_v)                                   # tiếp tuyến của đường thẳng = chính nó
    ys = rows_v.astype(float)
    bend = 300 + 0.02 * (ys - 215) ** 2                                         # vồng ~ 60 px trên 110 px
    x_fit, curved = fit_boundary(ys, bend, np.ones_like(ys), rows_v)
    assert curved and np.allclose(x_fit, bend, atol=0.5)                        # parabol rõ -> chọn parabol, khớp đúng
    x_fit, curved = fit_boundary(ys, 2 * ys + rng.normal(0, 1, ys.size), np.ones_like(ys), rows_v)
    assert not curved                                                           # thẳng + nhiễu 1 px -> chọn thẳng
    print("v0_1 + v0_3 + v0_4 + v0_5 self-check ok")
