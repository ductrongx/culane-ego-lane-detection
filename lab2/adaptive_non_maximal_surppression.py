
import numpy as np
import scipy.ndimage as ndi
import matplotlib.pyplot as plt
import cv2

def gaussian_blur(img, sigma):
    """Làm mờ Gauss. Được phép gọi scipy.ndimage.gaussian_filter."""
    return ndi.gaussian_filter(np.asarray(img, dtype=np.float64), sigma)

def structure_tensor(img, sigma_i, sigma_d):
    """Ma trận mô-men bậc hai theo công thức (1), đã nhân sigma_d**2.
    sigma_d: độ mờ trước khi lấy đạo hàm.
    sigma_i: bán kính cửa sổ lấy trung bình các tích đạo hàm.
    -> (Mxx, Mxy, Myy), mỗi phần tử cùng kích thước ảnh.
    """
    img = np.asarray(img, dtype=np.float64)
    if img.ndim != 2:
        raise ValueError("structure_tensor cần ảnh xám 2 chiều (H, W)")

    L = gaussian_blur(img, sigma_d)        # L = G(sigma_d) * I
    Ly, Lx = np.gradient(L)                # np.gradient trả (theo hàng, theo cột) = (Ly, Lx)

    s = sigma_d ** 2                       # chuẩn hoá tỉ lệ
    Mxx = s * gaussian_blur(Lx * Lx, sigma_i)
    Mxy = s * gaussian_blur(Lx * Ly, sigma_i)
    Myy = s * gaussian_blur(Ly * Ly, sigma_i)
    return Mxx, Mxy, Myy

def harris_response(img, sigma_i, sigma_d, k=0.04):
    """Đáp ứng R theo công thức (2): R = det M - k (tr M)^2. -> mảng float cùng kích thước ảnh."""
    Mxx, Mxy, Myy = structure_tensor(img, sigma_i, sigma_d)
    det = Mxx * Myy - Mxy ** 2
    tr = Mxx + Myy
    return det - k * tr ** 2

def harris_classic(img, sigma_i=2.0, sigma_d=1.4, k=0.04, thresh_rel=0.01):
    """Harris một tỉ lệ: R -> nms_2d -> ngưỡng tương đối theo max(R).
    -> mảng (N, 3): (row, col, response), sắp xếp giảm dần theo response.
    """
    R = harris_response(img, sigma_i, sigma_d, k)
    mask = nms_2d(R) & (R > thresh_rel * R.max()) & (R > 0)
    rows, cols = np.nonzero(mask)
    resp = R[rows, cols]
    order = np.argsort(-resp)
    return np.column_stack([rows, cols, resp])[order].astype(np.float64)

def nms_2d(response, window=3):
    """Cực đại địa phương trong cửa sổ window x window. -> mảng bool."""
    mx = ndi.maximum_filter(response, size=window, mode="constant", cval=-np.inf)
    is_max = response == mx
    # Xử lý "cao nguyên": khi góc nằm đúng giữa 2-4 pixel (vd. bàn cờ), các pixel
    # đó có R bằng hệt nhau và cùng là cực đại -> chỉ giữ 1 pixel mỗi cụm.
    lab, n = ndi.label(is_max, structure=np.ones((3, 3)))
    if n == np.count_nonzero(is_max):
        return is_max
    out = np.zeros_like(is_max)
    for sl_idx, sl in enumerate(ndi.find_objects(lab), start=1):
        rr, cc = np.nonzero(lab[sl] == sl_idx)
        out[sl[0].start + rr[0], sl[1].start + cc[0]] = True
    return out

"""## Adaptive non maximal surppression

"""
IMG_PATH = "anh/Streets.jpg"

# Đọc ảnh xám từ file. Nếu ảnh màu, cv2 sẽ tự động chuyển sang xám.
img = cv2.imread(IMG_PATH, cv2.IMREAD_GRAYSCALE)

# Kiểm tra xem ảnh có đọc được không 
if img is None:
    raise FileNotFoundError(f"Không đọc được ảnh: {IMG_PATH}")


def anms(points, n_keep, c_robust=0.9):
    """Adaptive non-maximal suppression theo công thức (4).
    points: mảng (N, 3) như đầu ra của harris_classic.
    -> mảng (n_keep, 3), sắp xếp giảm dần theo r.
    """
    points = np.asarray(points, dtype=float)
    if len(points) == 0:
        return points
    points = points[np.argsort(-points[:, 2])]
    xy, z = points[:, :2], points[:, 2]

    r = np.full(len(points), np.inf)
    for i in range(len(points)):
        stronger = z[i] < c_robust * z[:i]
        if stronger.any():
            offsets = xy[:i][stronger] - xy[i]
            r[i] = np.sqrt((offsets ** 2).sum(axis=1).min())

    keep = np.argsort(-r, kind="stable")[:n_keep]
    return points[keep]

"""##`top_n`"""

def top_n(points, n_keep):
    """Đường đo cơ sở để so với ANMS: Lấy N_keep mạnh nhất."""
    points = np.asarray(points, dtype=float)
    keep = np.argsort(-points[:, 2], kind="stable")[:n_keep]
    return points[keep]

cand_all = harris_classic(img, thresh_rel=0.0)
p_top, p_anms = top_n(cand_all, 200), anms(cand_all, 200)
fig, ax = plt.subplots(1, 2, figsize=(11, 5.5))
for a, p, t in [(ax[0], p_top, 'top_n (200)'), (ax[1], p_anms, 'ANMS (200)')]:
    a.imshow(img, cmap='gray'); a.plot(p[:, 1], p[:, 0], 'r.'); a.set_title(t); a.axis('off')
plt.show()

"""## 11. `repeatability`"""

def repeatability(pts_a, pts_b, transform, img_shape, eps=3.0):
    """Tỉ lệ điểm của ảnh A tìm lại được trong ảnh B sau phép biến đổi.
    transform: hàm (row, col) của A -> (row, col) tương ứng ở B.
    img_shape: kích thước ảnh B.
    Chỉ tính trên các điểm mà ảnh chiếu còn nằm trong B. -> số thực trong [0, 1].
    """
    pts_a = np.asarray(pts_a, dtype=np.float64)
    pts_b = np.asarray(pts_b, dtype=np.float64)
    if len(pts_a) == 0 or len(pts_b) == 0:
        return 0.0
    pr, pc = transform(pts_a[:, 0], pts_a[:, 1])
    pr, pc = np.asarray(pr, float), np.asarray(pc, float)
    H, W = img_shape[:2]
    inside = (pr >= 0) & (pr <= H - 1) & (pc >= 0) & (pc <= W - 1)
    if not inside.any():
        return 0.0
    proj = np.column_stack([pr[inside], pc[inside]])
    from scipy.spatial import cKDTree
    d, _ = cKDTree(pts_b[:, :2]).query(proj)
    return float(np.mean(d <= eps))

"""## 12. `grid_occupancy`"""

def grid_occupancy(points, img_shape, grid=(10, 10)):
    """Tỉ lệ ô lưới có ít nhất một điểm."""
    H, W = img_shape[:2]
    gr = np.clip((points[:, 0] * grid[0] / H).astype(int), 0, grid[0] - 1)
    gc = np.clip((points[:, 1] * grid[1] / W).astype(int), 0, grid[1] - 1)
    return len(set(zip(gr, gc))) / (grid[0] * grid[1])

print("top_n:", grid_occupancy(p_top, img.shape, (10, 10)),
      " | anms:", grid_occupancy(p_anms, img.shape, (10, 10)))