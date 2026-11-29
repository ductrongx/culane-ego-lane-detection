"""
Lọc ở mức VÙNG (bước ⑤ trong docs/proposed_method_theory.md): mặt nạ ứng viên (ngưỡng pixel thấp)
→ thành phần liên thông → đặc trưng mỗi vùng → giữ/bỏ cả vùng.

Mỗi đặc trưng là một công thức, tính trên vùng A và "vành" B quanh nó (A giãn ring px, trừ A, trong mặt đường).
"""
import cv2
import numpy as np
import pandas as pd


def solidity(region: np.ndarray) -> float:
    """Độ đặc = |A| / |bao lồi(A)|. Vết nứt phân nhánh ≪ 1, ổ gà khối gọn ≈ 1."""
    cnts, _ = cv2.findContours(region.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    hull = cv2.convexHull(np.vstack(cnts))
    return float(region.sum() / max(cv2.contourArea(hull), 1.0))


def elongation(region: np.ndarray) -> float:
    """Độ thuôn = sqrt(λ1/λ2), λ1 ≥ λ2 trị riêng hiệp phương sai toạ độ pixel. Tròn = 1, dải dài ≫ 1."""
    ys, xs = np.nonzero(region)
    if xs.size < 3:
        return 1.0
    lam = np.linalg.eigvalsh(np.cov(np.stack([xs, ys]).astype(np.float64)))
    return float(np.sqrt(lam[1] / max(lam[0], 1e-9)))


def region_features(cand: np.ndarray, sw: np.ndarray, log_gray: np.ndarray, road: np.ndarray, ring: int = 15):
    """
    Trả (labels, df): labels = ảnh nhãn vùng (0 = nền), df = một dòng / vùng với
      area_pct      = 100·|A| / |mặt đường|
      rough_contrast= mean_A(σ_W) / mean_B(σ_W)       (nhám hơn vành xung quanh bao nhiêu lần)
      darkness      = mean_A(ln I) − mean_B(ln I)     (< 0: tối hơn xung quanh; bất biến tối đều)
      solidity, elongation (xem hàm cùng tên).
    """
    n, labels = cv2.connectedComponents(cand.astype(np.uint8), connectivity=8)
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * ring + 1, 2 * ring + 1))
    road_px = max(int(road.sum()), 1)
    rows = []
    for i in range(1, n):
        a = labels == i
        b = cv2.dilate(a.astype(np.uint8), kernel).astype(bool) & ~a & road
        if not b.any():
            b = road & ~a
        rows.append({
            "region": i,
            "area_pct": 100.0 * a.sum() / road_px,
            "rough_contrast": float(sw[a].mean() / max(sw[b].mean(), 1e-6)),
            "darkness": float(log_gray[a].mean() - log_gray[b].mean()),
            "solidity": solidity(a),
            "elongation": elongation(a),
        })
    return labels, pd.DataFrame(rows)


def keep_regions(labels: np.ndarray, keep_ids) -> np.ndarray:
    """Mặt nạ bool chỉ gồm các vùng có id trong keep_ids."""
    return np.isin(labels, np.asarray(list(keep_ids), dtype=labels.dtype)) & (labels > 0)
