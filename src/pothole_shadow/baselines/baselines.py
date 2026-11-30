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

B0–B3 dựa vào giả định ổ gà tối hơn mặt đường xung quanh. B4 dùng năng lượng
wavelet và MRF của Wang. B5 tìm đường bao theo tia và đồ thị của Jakštys.
B6 dùng ngưỡng thích nghi và lọc hình dạng ở chiều rộng cố định.
"""
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from typing import Callable, Dict, Tuple, Union

import cv2
import numpy as np
from scipy.ndimage import gaussian_filter1d

from ..core.postprocess import as_bool, postprocess
from ..core.preprocessing import RegionMode, preprocess_gray, processing_crops, processing_regions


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
# B4 — Wang
# ----------------------------------------------------------------------------
def wang_baseline(
    image_rgb: np.ndarray,
    lane_mask: np.ndarray,
    blur_ksize: int = 1,
    open_ksize: int = 1,
    close_ksize: int = 1,
    min_area: int = 1,
    return_steps: bool = False,
    *,
    mode: RegionMode = "lane",
    boxes: Iterable[Sequence[int]] | None = None,
    **wang_params,
) -> Output:
    """Run Wang on the lane or independently in each box and merge the results.

    Box mode takes [x, y, width, height] in original-image pixels. An empty
    list yields an empty mask. Extra morphology defaults to identity because
    Wang already refines its mask. Per-box diagnostics use the box_N_ prefix.
    """
    from .wang import WANG_BOX_PARAMS, WANG_DEV_PARAMS, wang_wavelet

    if image_rgb.dtype != np.uint8:
        raise ValueError("image_rgb must have dtype uint8")
    defaults = WANG_BOX_PARAMS if mode == "boxes" else WANG_DEV_PARAMS
    parameters = {**defaults, **wang_params}

    raw = np.zeros(image_rgb.shape[:2], dtype=bool)
    valid = np.zeros_like(raw)
    steps = {}
    info = {}
    regions = processing_regions(image_rgb, lane_mask, mode=mode, boxes=boxes)
    for index, region in enumerate(regions, 1):
        result = wang_wavelet(
            image_rgb, region, blur_ksize=blur_ksize, return_steps=return_steps, **parameters
        )
        valid |= region
        if return_steps:
            prefix = f"box_{index}_" if mode == "boxes" else ""
            steps.update({prefix + name: value for name, value in result.steps.items()})
            info.update({prefix + name: value for name, value in result.info.items()})
            raw |= result.mask
        else:
            raw |= result
    return _finish(raw, valid, _default_post(open_ksize, close_ksize, min_area), return_steps, steps, info)


def jakstys_baseline(
    image_rgb: np.ndarray,
    lane_mask: np.ndarray,
    blur_ksize: int = 1,
    open_ksize: int = 1,
    close_ksize: int = 1,
    min_area: int = 1,
    return_steps: bool = False,
    *,
    mode: RegionMode = "lane",
    boxes: Iterable[Sequence[int]] | None = None,
    **jakstys_params,
) -> Output:
    """Segment each supplied box independently or use the lane's bounding rectangle."""
    from .jakstys import jakstys_radial

    if image_rgb.dtype != np.uint8:
        raise ValueError("image_rgb must have dtype uint8")
    raw = np.zeros(image_rgb.shape[:2], dtype=bool)
    valid = np.zeros_like(raw)
    steps = {}
    info = {}
    crops = processing_crops(image_rgb, lane_mask, mode=mode, boxes=boxes)
    for index, (crop, road) in enumerate(crops, 1):
        if mode == "lane":
            x, y, w, h = cv2.boundingRect(road.astype(np.uint8))
            if not w or not h:
                continue
            crop = np.s_[y:y + h, x:x + w]
            road = road[crop]
        result = jakstys_radial(
            image_rgb[crop], road, blur_ksize=blur_ksize, return_steps=return_steps, **jakstys_params
        )
        valid[crop] |= road
        if return_steps:
            prefix = f"box_{index}_" if mode == "boxes" else ""
            for name, value in result.steps.items():
                step = np.zeros(raw.shape, dtype=value.dtype)
                step[crop] = value
                steps[prefix + name] = step
            info.update({prefix + key: value for key, value in result.info.items()})
            raw[crop] |= result.mask
        else:
            raw[crop] |= result
    return _finish(raw, valid, _default_post(open_ksize, close_ksize, min_area), return_steps, steps, info)


def adaptive_threshold_v2(
    image_rgb: np.ndarray,
    lane_mask: np.ndarray,
    blur_ksize: int = 5,
    block_size: int = 75,
    offset: float = 5.0,
    open_ksize: int = 7,
    close_ksize: int = 7,
    min_area: float = 300,
    max_area: float = 1500,
    max_aspect_ratio: float = 4.0,
    min_solidity: float = 0.65,
    target_width: int = 640,
    return_steps: bool = False,
) -> Output:
    """Resize, segment dark regions locally, and filter contours in working pixels.

    Area is contour area, aspect ratio is long/short side of the bounding
    rectangle, and solidity is contour area divided by convex hull area.
    Accepted components retain their original foreground pixels, including holes.
    """
    road = as_bool(lane_mask)
    if image_rgb.ndim != 3 or image_rgb.shape[2] != 3 or image_rgb.dtype != np.uint8:
        raise ValueError("image_rgb phải là ảnh RGB uint8 dạng (H, W, 3)")
    height, width = image_rgb.shape[:2]
    if road.shape != (height, width) or min(height, width, target_width) < 1:
        raise ValueError("LANE phải cùng kích thước ảnh và kích thước phải dương")
    if block_size < 3 or block_size % 2 == 0:
        raise ValueError("block_size phải là số lẻ lớn hơn hoặc bằng 3")
    if not (0 <= min_area <= max_area and max_aspect_ratio >= 1 and 0 <= min_solidity <= 1):
        raise ValueError("Ngưỡng diện tích, tỷ lệ khung hoặc độ đặc không hợp lệ")

    size = (target_width, max(1, round(height * target_width / width)))
    interpolation = cv2.INTER_AREA if target_width <= width else cv2.INTER_LINEAR
    resized = cv2.resize(image_rgb, size, interpolation=interpolation)
    road_small = cv2.resize(road.astype(np.uint8), size, interpolation=cv2.INTER_NEAREST) > 0
    gray, blurred, valid = preprocess_gray(resized, road_small, blur_ksize)
    local_mean = masked_local_mean(blurred, valid, block_size)
    threshold = (local_mean - blurred > offset) & valid
    cleaned = postprocess(threshold, valid, open_ksize=open_ksize, close_ksize=close_ksize, min_area=1)

    n, labels, stats, _ = cv2.connectedComponentsWithStats(cleaned.astype(np.uint8), connectivity=8)
    keep = np.zeros(n, dtype=bool)
    for label, (x, y, w, h, pixel_count) in enumerate(stats[1:], 1):
        if pixel_count < min_area or max(w, h) / min(w, h) > max_aspect_ratio:
            continue
        component = (labels[y:y + h, x:x + w] == label).astype(np.uint8)
        contours, _ = cv2.findContours(component, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        contour = max(contours, key=cv2.contourArea)
        area = cv2.contourArea(contour)
        if min_area <= area <= max_area:
            hull_area = cv2.contourArea(cv2.convexHull(contour))
            keep[label] = hull_area > 0 and area / hull_area >= min_solidity

    mask = cv2.resize(keep[labels].astype(np.uint8), (width, height), interpolation=cv2.INTER_NEAREST) > 0
    mask &= road
    if not return_steps:
        return mask
    bounding_boxes = np.zeros_like(gray)
    for x, y, w, h, _ in stats[keep]:
        cv2.rectangle(bounding_boxes, (x, y), (x + w - 1, y + h - 1), 1, 1)
    steps = {
        "gray": gray,
        "blurred": blurred,
        "local_mean": local_mean.astype(np.uint8),
        "raw_mask": threshold,
        "post_close": cleaned,
        "bounding_boxes": bounding_boxes > 0,
    }
    steps = {key: cv2.resize(value.astype(np.uint8), (width, height), interpolation=cv2.INTER_NEAREST)
             .astype(value.dtype) for key, value in steps.items()}
    steps["post_final"] = mask
    info = {"target_width": float(target_width), "n_candidates": float(n - 1), "n_kept": float(keep.sum())}
    return SegResult(mask, steps, info)


BASELINES: Dict[str, Callable[..., Output]] = {
    "B0_otsu_global": otsu_global,
    "B1_otsu_bimodal": otsu_bimodal,
    "B2_adaptive_local": adaptive_local,
    "B3_relative_median": relative_median,
    "B4_wang": wang_baseline,
    "B5_jakstys": jakstys_baseline,
    "B6_adaptive_threshold_v2": adaptive_threshold_v2,
}
"""Tên → hàm baseline (B0–B6). Phương pháp đề xuất ở pothole_shadow.proposed.PROPOSED."""
