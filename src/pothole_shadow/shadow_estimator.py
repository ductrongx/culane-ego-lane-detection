import cv2
import numpy as np

def estimate_shadow_mask(
    image_bgr: np.ndarray,
    lane_mask: np.ndarray,
    min_shadow_area: int = 400
) -> np.ndarray:
    """
    Ước lượng vùng bóng đổ trên mặt đường (vùng LANE).

    Cải tiến:
      1. Tách và loại bỏ các vạch sơn kẻ đường / vạch đi bộ màu trắng sáng (L >= 195)
         để không bị nhầm mặt nhựa bình thường thành 'vùng bóng' khi so với vạch sơn trắng.
      2. Đo biến thiên độ sáng (std và contrast) thuần túy trên bề mặt nhựa đường (asphalt).
      3. Phát hiện chính xác các vệt bóng cây có độ chênh lệch sáng tối rõ rệt.
    """
    valid_road = (lane_mask > 0)
    total_road_pixels = np.count_nonzero(valid_road)
    if total_road_pixels == 0:
        return np.zeros(lane_mask.shape, dtype=np.uint8)

    # Chuyển sang LAB để lấy kênh L (Luminance)
    lab = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2LAB)
    l_channel = lab[:, :, 0]

    # Làm mờ Gaussian để khử kết cấu hạt nhựa, chỉ giữ lại trường chiếu sáng
    l_blur = cv2.GaussianBlur(l_channel, (21, 21), 0)

    # 1. Tách vạch sơn kẻ đường (vạch người đi bộ, vạch làn màu trắng tinh)
    # Các vạch sơn trắng có độ sáng rất cao (thường L >= 195 - 200)
    white_markings = (l_blur >= 195) & valid_road

    # Bề mặt nhựa đường thuần túy (không tính vạch sơn trắng)
    asphalt_mask = valid_road & (~white_markings)
    asphalt_pixels = np.count_nonzero(asphalt_mask)

    # Nếu mặt đường hầu như không có nhựa (trường hợp cực đoan) thì dùng valid_road
    if asphalt_pixels < total_road_pixels * 0.2:
        asphalt_mask = valid_road

    road_l = l_blur[asphalt_mask]
    if road_l.size == 0:
        return np.zeros(lane_mask.shape, dtype=np.uint8)

    std_l = float(road_l.std())
    p10 = float(np.percentile(road_l, 10))
    p90 = float(np.percentile(road_l, 90))
    contrast_ratio = p10 / (p90 + 1e-5)

    # ĐIỀU KIỆN NHẬN BIẾT BÓNG TRÊN NỀN NHỰA:
    # Mặt đường phải có độ phân tán sáng (std >= 18.0) và chênh lệch tối/sáng rõ rệt (contrast <= 0.72)
    if std_l < 18.0 or contrast_ratio > 0.72:
        return np.zeros(lane_mask.shape, dtype=np.uint8)

    # Tính ngưỡng phân tách giữa vùng nắng và vùng bóng trên mặt nhựa
    # Ngưỡng là điểm phân cách dựa trên phân vị hoặc trung bình
    threshold = (p10 * 0.6 + p90 * 0.4)

    # Vùng bóng là vùng nhựa có độ sáng thấp hơn ngưỡng
    raw_shadow = (l_blur < threshold) & asphalt_mask
    shadow_uint8 = (raw_shadow.astype(np.uint8)) * 255

    # Làm liền khối bóng và xóa đốm nhiễu hạt
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (15, 15))
    shadow_clean = cv2.morphologyEx(shadow_uint8, cv2.MORPH_CLOSE, kernel)
    shadow_clean = cv2.morphologyEx(shadow_clean, cv2.MORPH_OPEN, kernel)

    # Lọc bỏ các khối nhỏ hơn min_shadow_area
    num_labels, labels, stats, _ = cv2.connectedComponentsWithStats(shadow_clean)
    final_shadow = np.zeros_like(shadow_clean)
    for i in range(1, num_labels):
        if stats[i, cv2.CC_STAT_AREA] >= min_shadow_area:
            final_shadow[labels == i] = 255

    return final_shadow

def stratify_shadow_sample(
    shadow_mask: np.ndarray,
    lane_mask: np.ndarray,
    pothole_mask: np.ndarray
):
    """
    Phân tầng mức độ bóng theo Mục 3.5 TOPIC.md:
      - Tầng 1 (tier_1): Tỉ lệ bóng < 5% (đường nắng đều / không có bóng rõ)
      - Tầng 2 (tier_2): Tỉ lệ bóng 5% - 30%, KHÔNG chạm/đè lên ổ gà
      - Tầng 3 (tier_3): Tỉ lệ bóng > 30% HOẶC bóng đè lên/chạm ổ gà
    """
    road_pixels = np.count_nonzero(lane_mask > 0)
    shadow_pixels = np.count_nonzero((shadow_mask > 0) & (lane_mask > 0))

    if road_pixels == 0 or shadow_pixels == 0:
        return {
            "shadow_ratio_percent": 0.0,
            "shadow_overlaps_pothole": False,
            "shadow_tier": "tier_1"
        }

    shadow_ratio = (shadow_pixels / road_pixels) * 100.0

    # Kiểm tra giao cắt giữa bóng và ổ gà (dilated nhẹ ổ gà 5px)
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
    dilated_pothole = cv2.dilate((pothole_mask > 0).astype(np.uint8), kernel)
    overlap_pixels = np.count_nonzero((shadow_mask > 0) & (dilated_pothole > 0))
    has_overlap = (overlap_pixels > 0)

    if shadow_ratio < 5.0:
        tier = "tier_1"
    elif shadow_ratio <= 30.0 and not has_overlap:
        tier = "tier_2"
    else:
        tier = "tier_3"

    return {
        "shadow_ratio_percent": round(shadow_ratio, 2),
        "shadow_overlaps_pothole": has_overlap,
        "shadow_tier": tier
    }
