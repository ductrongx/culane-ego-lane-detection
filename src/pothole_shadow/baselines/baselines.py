"""
Các baseline phân đoạn ổ gà theo "cách làm thông thường" (Hạn chế F, TOPIC.md §3.2, §8).

File này CHỈ chứa hàm; việc chạy thử / so sánh nằm trong notebooks/02_baselines_dev.ipynb.

Giao diện chung của mọi baseline:

    mask = fn(image_rgb, lane_mask, **params)                      # np.ndarray bool (H, W)
    res  = fn(image_rgb, lane_mask, **params, return_steps=True)   # SegResult

  - image_rgb : ảnh màu (H, W, 3) uint8, thứ tự kênh RGB.
                RoadDataset trả ảnh BGR → gọi cv2.cvtColor(img, cv2.COLOR_BGR2RGB) trước.
  - lane_mask : mặt nạ mặt đường (H, W), khác 0 = mặt đường.
  - Kết quả   : mặt nạ bool cùng kích thước ảnh, True = ổ gà, luôn nằm trong lane_mask.
  - SegResult.steps : ảnh trung gian theo thứ tự các bước (dùng cho E2);
    SegResult.info  : các giá trị vô hướng (ngưỡng đã chọn, thống kê histogram…).

Tham số mặc định của B1–B3 được chọn trên tập DEV ít bóng (micro-IoU cao nhất),
xem notebooks/02_baselines_dev.ipynb §2. B0 giữ nguyên tham số của TOPIC.md §8.

Tất cả baseline cùng chung giả định cốt lõi mà thách thức C phá vỡ:
    "ổ gà là vùng TỐI hơn mặt đường xung quanh".
Chúng chỉ khác nhau ở cách định nghĩa "tối hơn" (so với ngưỡng nào), còn bước
hậu xử lý (postprocess.postprocess) dùng chung với phương pháp P.
"""
from dataclasses import dataclass, field
from typing import Callable, Dict, Tuple, Union

import cv2
import numpy as np
from scipy.ndimage import gaussian_filter1d

from ..core.postprocess import as_bool, postprocess


@dataclass
class SegResult:
    """Kết quả phân đoạn kèm ảnh trung gian (khi return_steps=True)."""
    mask: np.ndarray                                              # bool (H, W)
    steps: Dict[str, np.ndarray] = field(default_factory=dict)    # tên bước → ảnh
    info: Dict[str, float] = field(default_factory=dict)          # giá trị vô hướng


Output = Union[np.ndarray, SegResult]


# ----------------------------------------------------------------------------
# Các bước dùng chung
# ----------------------------------------------------------------------------
def preprocess_gray(image_rgb: np.ndarray, lane_mask: np.ndarray, blur_ksize: int = 5) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """
    Bước chung đầu mọi baseline: RGB → xám → lọc Gaussian (giảm nhiễu hạt nhựa đường).
    Trả (gray, blurred, road) với road là mặt nạ bool của mặt đường.
    """
    if image_rgb.ndim != 3 or image_rgb.shape[2] != 3:
        raise ValueError("image_rgb phải có dạng (H, W, 3)")
    road = as_bool(lane_mask)
    if road.shape != image_rgb.shape[:2]:
        raise ValueError("lane_mask phải cùng kích thước với ảnh")
    gray = cv2.cvtColor(image_rgb, cv2.COLOR_RGB2GRAY)
    blurred = cv2.GaussianBlur(gray, (blur_ksize, blur_ksize), 0) if blur_ksize > 1 else gray.copy()
    return gray, blurred, road


def otsu_threshold(values: np.ndarray) -> Tuple[int, float]:
    """
    Ngưỡng Otsu cho mảng giá trị uint8 (chỉ các pixel được truyền vào, không phải cả ảnh).
    Lớp tối = giá trị <= t (cùng quy ước với cv2.threshold).
    Trả (t, eta) với eta = phương sai giữa lớp / phương sai toàn phần ∈ [0, 1]
    (độ tách lớp; histogram một đỉnh Gauss cho eta ≈ 0.64).
    """
    v = np.asarray(values, dtype=np.uint8).ravel()
    if v.size == 0:
        return 0, 0.0
    hist = np.bincount(v, minlength=256).astype(np.float64)
    p = hist / hist.sum()
    levels = np.arange(256, dtype=np.float64)
    omega = np.cumsum(p)
    mu = np.cumsum(p * levels)
    mu_t = mu[-1]
    with np.errstate(divide="ignore", invalid="ignore"):
        sigma_b = (mu_t * omega - mu) ** 2 / (omega * (1.0 - omega))
    sigma_b[~np.isfinite(sigma_b)] = 0.0
    t = int(np.argmax(sigma_b))
    sigma_t = float(np.sum(p * (levels - mu_t) ** 2))
    eta = float(sigma_b[t] / sigma_t) if sigma_t > 0 else 0.0
    return t, eta


def _finish(raw: np.ndarray, road: np.ndarray, post: dict, return_steps: bool,
            steps: Dict[str, np.ndarray], info: Dict[str, float]) -> Output:
    """Cắt theo mặt đường → hậu xử lý dùng chung → đóng gói kết quả."""
    raw = raw & road
    if not return_steps:
        return postprocess(raw, road, **post)
    final, post_steps = postprocess(raw, road, return_steps=True, **post)
    steps["raw_mask"] = raw
    steps.update(post_steps)
    info["raw_fraction"] = float(raw.sum() / max(road.sum(), 1))
    return SegResult(final, steps, info)


def _default_post(open_ksize: int, close_ksize: int, min_area: int) -> dict:
    return {"open_ksize": open_ksize, "close_ksize": close_ksize, "min_area": min_area}


# ----------------------------------------------------------------------------
# B0 — Baseline chính: Otsu toàn cục
# ----------------------------------------------------------------------------
def otsu_global(
    image_rgb: np.ndarray,
    lane_mask: np.ndarray,
    blur_ksize: int = 5,
    open_ksize: int = 7,
    close_ksize: int = 7,
    min_area: int = 300,
    return_steps: bool = False,
) -> Output:
    """
    B0 — Ngưỡng Otsu toàn cục trên mặt đường (baseline mô tả ở TOPIC.md §8).

    Các bước:
      1. RGB → xám, lọc Gaussian blur_ksize×blur_ksize.
      2. Chỉ lấy pixel trong mặt đường (lane_mask).
      3. Tính ngưỡng Otsu t trên histogram các pixel mặt đường; pixel <= t → ổ gà.
      4. Hậu xử lý chung: mở/đóng elip, cắt theo mặt đường, bỏ vùng < min_area.

    Giả định ngầm:
      - Ổ gà là vùng TỐI NHẤT trên mặt đường (lớp tối của Otsu = ổ gà).
      - Histogram mặt đường có 2 nhóm: "mặt đường lành" và "ổ gà".
      - Chiếu sáng đều trên toàn mặt đường → một ngưỡng duy nhất dùng được cho cả ảnh.

    Vì sao gãy:
      - Otsu LUÔN chia đôi histogram kể cả khi không có ổ gà nổi bật → lớp tối thường
        chiếm 30–50% mặt đường (vết nứt, mảng vá, nhựa sẫm màu cũng bị tô).
      - Bóng đổ là vùng tối lớn → kéo ngưỡng về phía bóng, cả mảng bóng thành "ổ gà"
        (FP), còn ổ gà nằm trong bóng không còn tối nhất (FN).
    """
    gray, blurred, road = preprocess_gray(image_rgb, lane_mask, blur_ksize)
    t, eta = otsu_threshold(blurred[road])
    raw = blurred <= t
    steps = {"gray": gray, "blurred": blurred, "road_only": np.where(road, blurred, 0).astype(np.uint8)}
    info = {"threshold": float(t), "otsu_eta": eta}
    return _finish(raw, road, _default_post(open_ksize, close_ksize, min_area), return_steps, steps, info)


# ----------------------------------------------------------------------------
# B1 — Otsu có kiểm tra 2 đỉnh
# ----------------------------------------------------------------------------
def histogram_bimodality(
    values: np.ndarray,
    hist_sigma: float = 2.0,
    max_valley_ratio: float = 0.85,
    max_dark_fraction: float = 0.1,
) -> Dict[str, float]:
    """
    Kiểm tra histogram có thật sự 2 đỉnh tách bởi ngưỡng Otsu hay không.

    Histogram được làm trơn (Gauss, hist_sigma bin) và lấy log(1 + h) để đỉnh nhỏ
    của ổ gà (vài % số pixel) không bị đỉnh mặt đường lấn át. Gọi:
      - t           : ngưỡng Otsu,
      - dark_peak   : bin cao nhất phía <= t ; bright_peak : bin cao nhất phía > t,
      - valley      : giá trị thấp nhất giữa 2 đỉnh.
    Coi là 2 đỉnh khi:
      (a) dark_peak là cực đại thật (không nằm sát t — tức không phải sườn của đỉnh sáng),
      (b) valley <= max_valley_ratio × dark_peak   (có thung lũng rõ, trên thang log),
      (c) lớp tối chiếm <= max_dark_fraction mặt đường (ổ gà không thể phủ gần nửa đường).
    """
    v = np.asarray(values, dtype=np.uint8).ravel()
    t, eta = otsu_threshold(v)
    hist = np.bincount(v, minlength=256).astype(np.float64)
    h = np.log1p(gaussian_filter1d(hist, hist_sigma))
    dark_frac = float(hist[: t + 1].sum() / max(hist.sum(), 1))
    info = {"threshold": float(t), "otsu_eta": eta, "dark_fraction": dark_frac,
            "dark_peak": np.nan, "bright_peak": np.nan, "valley_ratio": np.nan, "bimodal": 0.0}
    if t <= 0 or t >= 255:
        return info
    dp = int(np.argmax(h[: t + 1]))
    bp = t + 1 + int(np.argmax(h[t + 1:]))
    valley = float(h[dp: bp + 1].min())
    vr = valley / h[dp] if h[dp] > 0 else np.inf
    info.update(dark_peak=float(dp), bright_peak=float(bp), valley_ratio=float(vr))
    is_peak = dp < t - 2 * hist_sigma                      # (a)
    ok = is_peak and vr <= max_valley_ratio and dark_frac <= max_dark_fraction  # (b), (c)
    info["bimodal"] = float(ok)
    return info


def otsu_bimodal(
    image_rgb: np.ndarray,
    lane_mask: np.ndarray,
    blur_ksize: int = 5,
    hist_sigma: float = 2.0,
    max_valley_ratio: float = 0.85,
    max_dark_fraction: float = 0.1,
    open_ksize: int = 7,
    close_ksize: int = 7,
    min_area: int = 300,
    return_steps: bool = False,
) -> Output:
    """
    B1 — Otsu CHỈ khi histogram mặt đường thật sự có 2 đỉnh; ngược lại báo "không có ổ gà".

    Các bước:
      1. RGB → xám, lọc Gaussian; lấy pixel mặt đường.
      2. Kiểm tra 2 đỉnh (histogram_bimodality): đỉnh tối riêng biệt, có thung lũng,
         lớp tối chiếm ít hơn max_dark_fraction mặt đường.
      3. Nếu đạt → pixel <= ngưỡng Otsu là ổ gà; nếu không → mặt nạ rỗng.
      4. Hậu xử lý chung.

    Sửa lỗi gì của B0: Otsu bị ép chia đôi histogram 1 đỉnh (đường lành) → tô bừa
    30–50% mặt đường. B1 từ chối phân ngưỡng trong trường hợp đó.

    Giả định ngầm:
      - Ổ gà tạo thành một ĐỈNH TỐI riêng trong histogram (đủ nhiều pixel, đủ tối).
      - Chiếu sáng đều; một ngưỡng toàn cục cho cả ảnh.

    Vì sao gãy:
      - Ổ gà nhỏ / không tối hơn mặt đường → không tạo được đỉnh → bỏ sót (FN) cả ảnh.
      - Bóng đổ tạo ĐÚNG một đỉnh tối rõ ràng (đường trong bóng) → kiểm tra 2 đỉnh
        lại càng "đạt" → cả mảng bóng bị tô (FP). Bộ lọc này không phân biệt được
        đỉnh tối do ổ gà với đỉnh tối do bóng.
    """
    gray, blurred, road = preprocess_gray(image_rgb, lane_mask, blur_ksize)
    info = histogram_bimodality(blurred[road], hist_sigma, max_valley_ratio, max_dark_fraction)
    raw = (blurred <= info["threshold"]) if info["bimodal"] else np.zeros_like(road)
    steps = {"gray": gray, "blurred": blurred, "road_only": np.where(road, blurred, 0).astype(np.uint8)}
    return _finish(raw, road, _default_post(open_ksize, close_ksize, min_area), return_steps, steps, info)


# ----------------------------------------------------------------------------
# B2 — Ngưỡng thích nghi cục bộ
# ----------------------------------------------------------------------------
def masked_local_mean(img: np.ndarray, mask: np.ndarray, block_size: int) -> np.ndarray:
    """
    Trung bình cục bộ cửa sổ block_size×block_size CHỈ trên các pixel thuộc mask
    (tích chập chuẩn hóa: box(I·M) / box(M)). Tránh việc pixel ngoài mặt đường
    (lề, cỏ, vùng đen) kéo lệch trung bình ở mép làn như cv2.adaptiveThreshold.
    """
    m = mask.astype(np.float32)
    num = cv2.boxFilter(img.astype(np.float32) * m, -1, (block_size, block_size), normalize=False,
                        borderType=cv2.BORDER_CONSTANT)
    den = cv2.boxFilter(m, -1, (block_size, block_size), normalize=False, borderType=cv2.BORDER_CONSTANT)
    return np.where(den > 0, num / np.maximum(den, 1e-6), 0).astype(np.float32)


def adaptive_local(
    image_rgb: np.ndarray,
    lane_mask: np.ndarray,
    blur_ksize: int = 5,
    block_size: int = 75,
    offset: float = 5.0,
    open_ksize: int = 7,
    close_ksize: int = 7,
    min_area: int = 300,
    return_steps: bool = False,
) -> Output:
    """
    B2 — Ngưỡng thích nghi cục bộ: pixel tối hơn trung bình láng giềng một lượng offset.

    Các bước:
      1. RGB → xám, lọc Gaussian; lấy mặt đường.
      2. Trung bình cục bộ μ(x) trong cửa sổ block_size×block_size, chỉ tính trên
         pixel mặt đường (masked_local_mean).
      3. Pixel có I(x) < μ(x) − offset → ổ gà.
      4. Hậu xử lý chung.

    Sửa lỗi gì của B0: không cần 1 ngưỡng chung cho cả ảnh → chịu được độ sáng thay
    đổi CHẬM trên mặt đường (gần/xa, nắng nghiêng), và không bị ép chia đôi histogram.

    Giả định ngầm:
      - Ổ gà tối hơn mặt đường XUNG QUANH nó ít nhất offset mức xám.
      - Ổ gà nhỏ hơn cửa sổ (nếu không, μ bị chính ổ gà kéo xuống → chỉ còn viền).
      - Chiếu sáng gần như hằng số trong mỗi cửa sổ (biến thiên chậm hơn block_size).

    Vì sao gãy:
      - Bóng LỚN hơn cửa sổ: phần trong bóng được chuẩn hóa tốt, nhưng dọc MÉP bóng
        μ là trung bình của vùng nắng + vùng bóng → một dải rộng ~block_size/2 phía
        trong bóng bị tô (FP) — chính là điểm gãy #1 dự đoán cho P (TOPIC §9.3).
      - Bóng lá lốm đốm cỡ ổ gà (nhỏ hơn cửa sổ): đúng là "vùng tối hơn xung quanh"
        → bị tô y như ổ gà (điểm gãy #2).
      - Trong bóng, độ tương phản ổ gà giảm theo hệ số chiếu sáng (I = R·L) nhưng
        offset là hằng số cộng → ổ gà trong bóng dễ bị bỏ sót (FN).
    """
    gray, blurred, road = preprocess_gray(image_rgb, lane_mask, blur_ksize)
    if block_size % 2 == 0:
        block_size += 1
    local_mean = masked_local_mean(blurred, road, block_size)
    diff = local_mean - blurred.astype(np.float32)          # > 0: tối hơn xung quanh
    raw = diff > offset
    steps = {
        "gray": gray,
        "blurred": blurred,
        "local_mean": np.clip(local_mean, 0, 255).astype(np.uint8),
        "darker_than_local": np.clip(np.where(road, diff, 0) * 4 + 128, 0, 255).astype(np.uint8),
    }
    info = {"block_size": float(block_size), "offset": float(offset)}
    return _finish(raw, road, _default_post(open_ksize, close_ksize, min_area), return_steps, steps, info)


# ----------------------------------------------------------------------------
# B3 — Ngưỡng tương đối theo trung vị mặt đường
# ----------------------------------------------------------------------------
def relative_median(
    image_rgb: np.ndarray,
    lane_mask: np.ndarray,
    blur_ksize: int = 5,
    ratio: float = 0.9,
    open_ksize: int = 7,
    close_ksize: int = 7,
    min_area: int = 300,
    return_steps: bool = False,
) -> Output:
    """
    B3 — Ngưỡng tương đối: pixel tối hơn ratio × trung vị độ sáng mặt đường là ổ gà.

    Các bước:
      1. RGB → xám, lọc Gaussian; lấy mặt đường.
      2. m = trung vị độ xám mặt đường (bền với ổ gà/vạch sơn vì chúng chiếm ít pixel).
      3. Ngưỡng t = ratio × m; pixel <= t → ổ gà.
      4. Hậu xử lý chung.

    Sửa lỗi gì của B0: ngưỡng không bị ép chia đôi histogram — đường lành (gần trung
    vị) cho mặt nạ gần rỗng. Dạng nhân (ratio × m) thay vì trừ hằng số giúp ngưỡng
    tự co giãn theo độ sáng chung của ảnh (ảnh chụp sáng/tối khác nhau).

    Giả định ngầm:
      - Ổ gà tối hơn mặt đường "điển hình" theo một TỈ LỆ cố định ratio.
      - Chiếu sáng đều trên toàn mặt đường (trung vị đại diện cho cả ảnh).
      - Mặt đường lành chiếm đa số pixel (trung vị rơi vào mặt đường lành).

    Vì sao gãy:
      - Bóng có độ tương phản (sáng trong bóng / sáng ngoài bóng) < ratio → TOÀN BỘ
        vùng bóng bị tô (FP). Khi bóng phủ > 50% mặt đường, trung vị rơi vào vùng
        bóng → ngưỡng tụt theo, ổ gà ngoài nắng không còn đủ tối để dưới ngưỡng (FN).
      - Ổ gà có đáy sáng (lộ đá dăm) không bao giờ thỏa → bỏ sót (FN).
    """
    gray, blurred, road = preprocess_gray(image_rgb, lane_mask, blur_ksize)
    med = float(np.median(blurred[road])) if road.any() else 0.0
    t = ratio * med
    raw = blurred <= t
    steps = {"gray": gray, "blurred": blurred, "road_only": np.where(road, blurred, 0).astype(np.uint8)}
    info = {"median": med, "threshold": float(t), "ratio": float(ratio)}
    return _finish(raw, road, _default_post(open_ksize, close_ksize, min_area), return_steps, steps, info)


# ----------------------------------------------------------------------------
# P_row — Phương pháp đề xuất (độ nhám tương đối theo hàng), để chung bảng tra để so sánh
# ----------------------------------------------------------------------------
def p_row(
    image_rgb: np.ndarray,
    lane_mask: np.ndarray,
    median_k: int = 15,
    win: int = 31,
    rel_thr: float = 2.0,
    fixed_thr: float = 0.05,
    return_steps: bool = False,
) -> Output:
    """
    P_row (KHÔNG dựa vào độ tối — khác giả định của B0–B3), lý thuyết: docs/proposed_method_theory.md.
        g = ln I − median_k(ln I)                      (khử chiếu sáng giữ viền)
        σ_W = sqrt(E_W[g²] − E_W[g]²)                  (độ nhám, ô win×win)
        ổ gà ⇔ σ_W / median_hàng(σ_W) > rel_thr  VÀ  σ_W > fixed_thr
    Tham số mặc định đã chốt trên DEV (nhánh research/autoresearch); chỉ gọi texture_segment.
    """
    from ..proposed.texture_seg import texture_segment  # import trong hàm: texture_seg import ngược baselines → vòng import

    return texture_segment(image_rgb, lane_mask, illum="median", median_k=median_k, win=win,
                           rel_thr=rel_thr, fixed_thr=fixed_thr, return_steps=return_steps)


# ----------------------------------------------------------------------------
# Biến thể của P_row: đổi vùng lấy trung vị (thí nghiệm P-N, experiments/p_neighborhood)
# ----------------------------------------------------------------------------
def p_neighborhood(
    image_rgb: np.ndarray,
    lane_mask: np.ndarray,
    neighborhood: str,
    median_k: int = 15,
    win: int = 31,
    rel_thr: float = 2.0,
    fixed_thr: float = 0.05,
    return_steps: bool = False,
) -> Output:
    """
    Giống P_row ở bước ②–③ (g = ln I − median_k(ln I), σ_W ô win×win), khác ở vùng N lấy trung vị:
        ổ gà ⇔ σ_W / median_N(σ_W) > rel_thr  VÀ  σ_W > fixed_thr
      neighborhood = "col"   : N = cột qua pixel
                     "cross" : N = hàng ∪ cột qua pixel
                     "and"   : (theo hàng > rel_thr) VÀ (theo cột > rel_thr)
                     "or"    : (theo hàng > rel_thr) HOẶC (theo cột > rel_thr)
    """
    from ..proposed.texture_seg import cross_relative, local_std, remove_illumination, row_relative  # tránh vòng import

    gray, blurred, road = preprocess_gray(image_rgb, lane_mask, 3)
    g = remove_illumination(blurred, "median", median_k=median_k)
    sw = local_std(g, road, win)

    if neighborhood == "cross":
        rel = cross_relative(sw, road) > rel_thr
    elif neighborhood in ("col", "and", "or"):
        by_col = row_relative(sw.T, road.T).T > rel_thr          # cột = hàng của ảnh chuyển vị
        by_row = row_relative(sw, road) > rel_thr
        rel = {"col": by_col, "and": by_row & by_col, "or": by_row | by_col}[neighborhood]
    else:
        raise ValueError(f"neighborhood không hợp lệ: {neighborhood}")
    raw = road & rel & (sw > fixed_thr)

    hi = float(np.percentile(sw[road], 99.5)) if road.any() else 1.0
    steps = {"gray": gray, "illum_out": g, "sigma_w": np.clip(sw / max(hi, 1e-6) * 255.0, 0, 255).astype(np.uint8)}
    return _finish(raw, road, _default_post(7, 7, 300), return_steps, steps, {"rel_thr": rel_thr, "fixed_thr": fixed_thr})


def p_col(image_rgb: np.ndarray, lane_mask: np.ndarray, **kw) -> Output:
    """P_col: σ_W / trung vị CỘT > 2 VÀ σ_W > 0.05."""
    return p_neighborhood(image_rgb, lane_mask, "col", **kw)


def p_cross(image_rgb: np.ndarray, lane_mask: np.ndarray, **kw) -> Output:
    """P_cross: σ_W / trung vị (HÀNG ∪ CỘT) > 2 VÀ σ_W > 0.05."""
    return p_neighborhood(image_rgb, lane_mask, "cross", **kw)


def p_and(image_rgb: np.ndarray, lane_mask: np.ndarray, **kw) -> Output:
    """P_and: (theo hàng > 2) VÀ (theo cột > 2) VÀ σ_W > 0.05."""
    return p_neighborhood(image_rgb, lane_mask, "and", **kw)


def p_or(image_rgb: np.ndarray, lane_mask: np.ndarray, **kw) -> Output:
    """P_or: (theo hàng > 2 HOẶC theo cột > 2) VÀ σ_W > 0.05."""
    return p_neighborhood(image_rgb, lane_mask, "or", **kw)


# ----------------------------------------------------------------------------
# Bảng tra
# ----------------------------------------------------------------------------
BASELINES: Dict[str, Callable[..., Output]] = {
    "B0_otsu_global": otsu_global,
    "B1_otsu_bimodal": otsu_bimodal,
    "B2_adaptive_local": adaptive_local,
    "B3_relative_median": relative_median,
    "P_row": p_row,
    "P_col": p_col,
    "P_cross": p_cross,
    "P_and": p_and,
    "P_or": p_or,
}
"""Tên → hàm baseline. Dùng trong notebook / script thí nghiệm để lặp qua các biến thể."""
