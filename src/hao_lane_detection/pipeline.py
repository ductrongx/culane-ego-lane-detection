"""Pipeline hai biên làn của Hạo (v0 -> v0.1 -> v0.2), dùng lại bước ① ridge và ④ khớp P của Đức.

v0  : ① ridge_response (Đức) -> ② đỉnh mỗi hàng, nối từ dưới lên thành sợi -> ③ chọn cặp sợi theo hình học làn
v0.1: (a) nối sợi bằng parabol, (b) bỏ phạt điểm tụ, (b2) phạt "hai vạch cong cùng kiểu", (c) tiếp tuyến vùng sát nắp xe
v0.2 (chốt): HaoLaneDetectorV01(curve_link=False, term_weights=(1, 1, 0)) + P của Đức + tangent_extension
"""
from dataclasses import dataclass, field

import numpy as np
from scipy.ndimage import maximum_filter1d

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
    """Một sợi = chuỗi điểm vạch nối qua các hàng (chỉ số hàng trong ROWS, x, trọng số)."""
    rows: list = field(default_factory=list)
    xs: list = field(default_factory=list)
    weights: list = field(default_factory=list)

    def add(self, row, x, weight):
        """Thêm một điểm vào đầu trên của sợi."""
        self.rows.append(row)
        self.xs.append(float(x))
        self.weights.append(weight)

    def predict_x(self, row, vanish_x, vanish_y):
        """Vị trí dự đoán ở hàng `row`.
        ≥ 2 điểm: ngoại suy thẳng theo 2 điểm cuối; 1 điểm: hướng về điểm tụ, x = x0 + (x0 − x_v)·(y − y0)/(y0 − y_v)."""
        y = ROWS[row]
        if len(self.rows) >= 2:
            (y1, x1), (y0, x0) = (ROWS[self.rows[-2]], self.xs[-2]), (ROWS[self.rows[-1]], self.xs[-1])
            return x0 + (x0 - x1) * (y - y0) / (y0 - y1)
        y0, x0 = ROWS[self.rows[-1]], self.xs[-1]
        return x0 + (x0 - vanish_x) * (y - y0) / (y0 - vanish_y)

    @property
    def strength(self):
        """Độ mạnh của sợi: S = Σ trọng số điểm."""
        return float(np.sum(self.weights))

    def line(self):
        """Đường thẳng (m, c) khớp các điểm của sợi; nhớ lại sau lần đầu (chỉ gọi khi sợi đã xây xong)."""
        if getattr(self, "_line", None) is None:
            self._line = line_fit(ROWS[self.rows], np.array(self.xs))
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

    def make_strand(self):
        """Tạo sợi rỗng; lớp con (v0.1) đổi sang kiểu sợi khác."""
        return Strand()

    def build_strands(self, ridge):
        """Bước ②: đi từ hàng 270 lên 215; mỗi đỉnh nối vào sợi có vị trí dự đoán gần nhất (≤ link_tol, khoảng trống ≤ max_gap hàng),
        ghép tham lam theo khoảng cách nhỏ nhất; đỉnh không nối được mở sợi mới."""
        vx, vy = self.priors.vanish_x, self.priors.vanish_y[0]
        strands = []
        for row in np.flatnonzero(SEARCH_ROWS)[::-1]:
            peaks = row_peaks(ridge[row])
            alive = [s for s in strands if s.rows[-1] - row <= self.max_gap]
            predictions = np.asarray([s.predict_x(row, vx, vy) for s in alive] if peaks.size else [])
            distances = np.abs(predictions[:, None] - peaks)
            # Keep the original (distance, strand, peak) ordering for the greedy links.
            eligible = np.argwhere(~(distances > self.link_tol))
            pairs = sorted((distances[i, j], i, j) for i, j in eligible)
            used_strand, used_peak = set(), set()
            for _, i, j in pairs:
                if i in used_strand or j in used_peak:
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
        """Thử mọi cặp (trái, phải), trả cặp điểm cao nhất hoặc None."""
        best, best_score = None, -np.inf
        for left in strands:
            for right in strands:
                if left is not right:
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


class CurvedStrand(Strand):
    """Sợi dự đoán hàng trên bằng parabol khi đủ điểm (a)."""

    def predict_x(self, row, vanish_x, vanish_y):
        """≥ 3 điểm: parabol x = p(y) qua ≤ 6 điểm cuối, trả p(y_hàng); ít hơn: như v0."""
        if len(self.rows) >= 3:
            ys, xs = ROWS[self.rows[-6:]], np.array(self.xs[-6:])
            return float(np.polyval(np.polyfit(ys, xs, 2), ROWS[row]))
        return super().predict_x(row, vanish_x, vanish_y)

    def curvature(self):
        """Hệ số bậc 2 của sợi (nhớ sau lần đầu); None nếu < 3 điểm."""
        if getattr(self, "_curv", "unset") == "unset":
            self._curv = quadratic_coefficient(ROWS[self.rows], np.array(self.xs)) if len(self.rows) >= 3 else None
        return self._curv


@dataclass
class HaoLaneDetectorV01(HaoLaneDetectorV0):
    """v0 + (a) nối parabol + (b) tắt/giữ phạt điểm tụ + (b2) phạt cùng độ cong. (c) làm ở bước ④ bằng tangent_extension."""
    curve_link: bool = True
    k_curv: float = 0.0
    curv_prior: tuple = (0.0, 1.0)

    def make_strand(self):
        """Sợi parabol nếu bật (a), ngược lại sợi thẳng như v0."""
        return CurvedStrand() if self.curve_link else Strand()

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


if __name__ == "__main__":  # tự kiểm: tiếp tuyến giữ nguyên đường thẳng, và cắt đúng độ cong của parabol
    line = np.array([2.0 * ROWS + 1, -1.5 * ROWS + 900])
    assert np.allclose(tangent_extension(line), line)
    parabola = np.array([0.01 * (ROWS - 215) ** 2 + 100] * 2)
    ext = tangent_extension(parabola)
    assert np.allclose(ext[:, ROWS <= BOTTOM_Y], parabola[:, ROWS <= BOTTOM_Y])
    assert np.all(ext[:, ROWS > BOTTOM_Y] < parabola[:, ROWS > BOTTOM_Y])
    assert vanishing_row(-1, 0, 1, 0) == 0
    print("v0_1 self-check ok")
