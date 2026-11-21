import cv2
import numpy as np

def estimate_shadow_mask(
    image_bgr: np.ndarray,
    lane_mask: np.ndarray,
    min_shadow_area: int = 500
) -> np.ndarray:
    """
    Ước lượng vùng bóng đổ (shadow mask) trên mặt đường (vùng LANE).
    Kết hợp 2 chỉ số vật lý:
      - Độ lệch chuẩn ánh sáng (std >= 25.0)
      - Độ tương phản giữa vùng tối và vùng sáng (contrast ratio <= 0.60)
    để đảm bảo KHÔNG nhận nhầm mặt đường nhựa phẳng/nắng đều thành bóng.

    Args:
        image_bgr: Ảnh BGR (H, W, 3).
        lane_mask: Mặt nạ mặt đường (H, W), >0 là vùng mặt đường.
        min_shadow_area: Diện tích tối thiểu để giữ lại khối bóng.

    Returns:
        np.ndarray: Mặt nạ bóng nhị phân (H, W), uint8 (255: bóng, 0: không bóng).
    """
    valid_road = (lane_mask > 0)
    total_road_pixels = np.count_nonzero(valid_road)
    if total_road_pixels == 0:
        return np.zeros(lane_mask.shape, dtype=np.uint8)

    # Chuyển sang LAB để lấy kênh L (Luminance)
    lab = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2LAB)
    l_channel = lab[:, :, 0]

    # Làm mịn Gaussian lớn để xóa nhiễu hạt nhựa đường, giữ biến thiên chiếu sáng
    l_blur = cv2.GaussianBlur(l_channel, (21, 21), 0)
    road_l = l_blur[valid_road]

    std_l = float(road_l.std())
    p10 = float(np.percentile(road_l, 10))
    p90 = float(np.percentile(road_l, 90))
    contrast_ratio = p10 / (p90 + 1e-5)

    # ĐIỀU KIỆN TIÊN QUYẾT: Nếu độ lệch chuẩn thấp hoặc tương phản yếu -> KHÔNG CÓ BÓNG THẬT SỰ
    if std_l < 25.0 or contrast_ratio > 0.60:
        return np.zeros(lane_mask.shape, dtype=np.uint8)

    # Khi đã xác định có bóng rõ rệt, tính ngưỡng tách sáng/tối
    # Ngưỡng tách lấy theo phân vị hoặc Otsu
    threshold = (p10 + p90) / 2.0

    raw_shadow = (l_blur < threshold) & valid_road
    shadow_uint8 = (raw_shadow.astype(np.uint8)) * 255

    # Làm liền khối bóng bằng hình thái học
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (15, 15))
    shadow_clean = cv2.morphologyEx(shadow_uint8, cv2.MORPH_CLOSE, kernel)
    shadow_clean = cv2.morphologyEx(shadow_clean, cv2.MORPH_OPEN, kernel)

    # Lọc bỏ các đốm nhỏ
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
      - Tầng 1 (tier_1): Tỉ lệ bóng < 5% (đường nắng đều, không có bóng rõ)
      - Tầng 2 (tier_2): Tỉ lệ bóng 5% - 30%, KHÔNG chạm ổ gà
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

    # Kiểm tra giao cắt giữa bóng và ổ gà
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
