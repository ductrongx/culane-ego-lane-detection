import os
import time

import cv2
import matplotlib.pyplot as plt
import numpy as np
from scipy import ndimage as ndi

def gaussian_blur(img, sigma):
    """Làm mờ Gauss. Được phép gọi scipy.ndimage.gaussian_filter."""
    return ndi.gaussian_filter(np.asarray(img, dtype=np.float64), sigma, mode="reflect")

def structure_tensor(img, sigma_i, sigma_d):
    """Ma trận mô-men bậc hai theo công thức (1), đã nhân sigma_d**2.
    -> (Mxx, Mxy, Myy), mỗi phần tử cùng kích thước ảnh.
    """
    img = np.asarray(img, dtype=np.float64)
    # Lx = d/dx [G(sigma_D) * I]: đạo hàm của Gauss = lọc Gauss với order=1
    # (trục 0 = hàng = y, trục 1 = cột = x)
    Lx = ndi.gaussian_filter(img, sigma_d, order=(0, 1), mode="reflect")
    Ly = ndi.gaussian_filter(img, sigma_d, order=(1, 0), mode="reflect")
    # Lấy trung bình các tích đạo hàm trong cửa sổ Gauss sigma_I
    Mxx = gaussian_blur(Lx * Lx, sigma_i)
    Mxy = gaussian_blur(Lx * Ly, sigma_i)
    Myy = gaussian_blur(Ly * Ly, sigma_i)
    s2 = sigma_d ** 2  # chuẩn hoá theo tỉ lệ (Lindeberg)
    return s2 * Mxx, s2 * Mxy, s2 * Myy

def harris_response(img, sigma_i, sigma_d, k=0.04):
    """Đáp ứng R theo công thức (2). -> mảng float cùng kích thước ảnh."""
    Mxx, Mxy, Myy = structure_tensor(img, sigma_i, sigma_d)
    det = Mxx * Myy - Mxy ** 2
    tr = Mxx + Myy
    return det - k * tr ** 2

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

def top_n(points, n_keep):
    """Đường đo cơ sở để so với ANMS: Lấy N_keep mạnh nhất."""
    points = np.asarray(points, dtype=float)
    keep = np.argsort(-points[:, 2], kind="stable")[:n_keep]
    return points[keep]

def grid_occupancy(points, img_shape, grid=(8, 8)):
    """Tỉ lệ ô lưới có chứa ít nhất một điểm.

    points: mảng (N, 3) gồm (row, col, response).
    img_shape: kích thước ảnh, chỉ dùng (H, W).
    grid: (số hàng, số cột) của lưới phủ lên ảnh.
    -> số thực trong [0, 1].
    """
    pts = np.asarray(points, dtype=float)
    if pts.size == 0:
        return 0.0

    H, W = img_shape[:2]
    n_rows, n_cols = grid

    # Mỗi điểm rơi vào ô lưới nào? (clip giữ các điểm sát mép nằm trong lưới)
    cell_r = np.clip((pts[:, 0] * n_rows / H).astype(int), 0, n_rows - 1)
    cell_c = np.clip((pts[:, 1] * n_cols / W).astype(int), 0, n_cols - 1)

    # Mỗi ô có một mã số nguyên riêng, rồi đếm xem có bao nhiêu ô khác nhau được chạm tới.
    occupied = np.unique(cell_r * n_cols + cell_c).size
    return occupied / (n_rows * n_cols)

def is_inside_of_image(points, img, border=0):
    """Điểm (x, y) có nằm trong ảnh, cách mép ít nhất `border` px không. -> mảng bool."""
    H, W = img[:2]

    x, y = points[:, 0], points[:, 1]

    return (((x >= border) & (x < W - border)) & ((y >= border) & (y < H - border)))


def repeatability(pts_a, pts_b, transform, img_shape, eps=3.0, border=6):
    """Tỉ lệ điểm của ảnh A tìm lại được trong ảnh B sau phép biến đổi.
    transform: hàm (row, col) của A -> (row, col) tương ứng ở B.
    Chỉ tính trên các điểm mà ảnh chiếu còn nằm trong B.
    -> số thực trong [0, 1].
    Nhận thêm ma trận affine 2x3 theo (x, y), như cv.getRotationMatrix2D trả về.
    border: bỏ điểm chiếu vào dải mép này của B, vì harris_classic không phát hiện ở đó
            (mặc định 6 = ceil(3σ_I) với σ_I = 2). Đặt 0 để tính đúng như đề gốc.
    """
    if callable(transform):          # đúng mô tả của đề: transform(row, col) -> (row, col)
        moved_rc = np.array([transform(r, c) for r, c in pts_a[:, :2]]).reshape(-1, 2)
        transformed_pts_a = moved_rc[:, [1, 0]]          # (row, col) -> (x, y)
    else:
        P = np.column_stack((pts_a[:, 1], pts_a[:, 0], np.ones(len(pts_a))))
        transformed_pts_a = P @ transform.T

    isInside_a = is_inside_of_image(transformed_pts_a, img_shape, border)
    transformed_pts_a = transformed_pts_a[isInside_a]
    if len(transformed_pts_a) == 0 or len(pts_b) == 0:
        return 0.0

    pts_b_xy = pts_b[:, [1, 0]]
    dists = np.linalg.norm(transformed_pts_a[:, None, :] - pts_b_xy[None, :, :], axis=2).min(axis=1)
    return np.sum(dists <= eps) / len(transformed_pts_a)

"""### 4.2. Harris cổ điển vs Adaptive non-maximal suppression"""

# Thư mục ảnh: ưu tiên anh/ (đúng đề), rồi thư mục hiện tại, rồi /content (Colab)
IMG_DIR = next((d for d in ("anh", ".", "/content") if os.path.exists(os.path.join(d, "forest.jpg"))), ".")

def load(name, w=640):
    path = os.path.join(IMG_DIR, name)
    im = cv2.imread(path, cv2.IMREAD_GRAYSCALE)
    if im is None:
        raise FileNotFoundError(f"Không tìm thấy hoặc không đọc được ảnh: {path}")
    return cv2.resize(im, (w, round(im.shape[0] * w / im.shape[1])), interpolation=cv2.INTER_AREA)

def lower_contrast_right_half(im, f=0.25):
    o = im.astype(np.float64); h = im.shape[1] // 2
    m = o[:, h:].mean(); o[:, h:] = m + (o[:, h:] - m) * f
    return o

IMGS = {"forest": load("forest.jpg"), "streets": load("Streets.jpg"), "texture": load("Texture.jpg")}
IMGS["streets_lowc"] = lower_contrast_right_half(IMGS["streets"])
CAND = {k: harris_classic(v, thresh_rel=0.0) for k, v in IMGS.items()}  # mọi cực đại địa phương
print("thư mục ảnh:", IMG_DIR)
for k, v in IMGS.items(): print(f"{k:13s} {v.shape}  ứng viên Harris: {len(CAND[k])}")

def mean_nn_dist(p):
    xy = p[:, :2]; d = np.linalg.norm(xy[:, None] - xy[None], axis=2)
    np.fill_diagonal(d, np.inf)
    return d.min(axis=1).mean()

def rotate_pair(im, ang=30):
    h, w = im.shape; M = cv2.getRotationMatrix2D((w/2, h/2), ang, 1.0)
    im_r = cv2.warpAffine(im.astype(np.float32), M, (w, h), flags=cv2.INTER_LINEAR).astype(np.float64)
    return im_r, lambda r, c: (M[1] @ [c, r, 1.0], M[0] @ [c, r, 1.0])   # (row, col) của A -> (row, col) của B

"""#### 4.2.1. Bằng chứng khác biệt

**Vì sao chọn dữ liệu này.**
- `forest`: kết cấu lá gần như đồng đều, không có vùng "đậm hẳn". Là ca ANMS ít có lỗi để sửa nhất, dùng làm đối chứng.
- `streets`: mặt tiền nhiều cửa sổ, biển hiệu xen bầu trời và mặt đường phẳng. Đúng kịch bản "dồn cụm vào vùng tương phản cao".
- `texture`: tường gạch, góc dày đặc ở mọi nơi.
- `streets_lowc`: cô lập đúng một biến, độ mạnh của góc ở nửa phải.

**Đại lượng đo** với N = 200: (i) `grid_occupancy` lưới 10×10; (ii) khoảng cách láng giềng gần nhất trung bình (px); (iii) tỉ lệ điểm nằm ở nửa phải; (iv) `repeatability` sau khi xoay 30° (`eps = 3`, `border = 6` mặc định của `bt1_Nhom_E`).
"""

N = 200
rows = []
for k, im in IMGS.items():
    c = CAND[k]; im_r, tf = rotate_pair(im); c_r = harris_classic(im_r, thresh_rel=0.0)
    for name, fn in (("top_n", top_n), ("anms", anms)):
        p = fn(c, N); p_r = fn(c_r, N)
        rows.append((k, name, grid_occupancy(p, im.shape, (10, 10)), mean_nn_dist(p),
                     (p[:, 1] >= im.shape[1] // 2).mean(), repeatability(p, p_r, tf, im.shape)))
print(f"{'ảnh':13s}{'phương pháp':>12s}{'phủ lưới':>10s}{'NN (px)':>9s}{'% nửa phải':>12s}{'repeat 30°':>12s}")
for r in rows: print(f"{r[0]:13s}{r[1]:>12s}{r[2]:10.2f}{r[3]:9.1f}{r[4]:12.2f}{r[5]:12.2f}")

# Đối chứng trùng ngẫu nhiên: cùng phép đo repeatability nhưng chiếu lệch (40, 37) px
print(f"{'ảnh':13s}{'top_n':>16s}{'ANMS':>16s}   (thật / đối chứng)")
for k, im in IMGS.items():
    im_r, tf = rotate_pair(im)
    tf_sai = lambda r, c, tf=tf: tuple(np.add(tf(r, c), (40, 37)))
    c_r = harris_classic(im_r, thresh_rel=0.0)
    cells = []
    for fn in (top_n, anms):
        p, p_r = fn(CAND[k], N), fn(c_r, N)
        cells.append(f"{repeatability(p, p_r, tf, im.shape):.2f} / {repeatability(p, p_r, tf_sai, im.shape):.2f}")
    print(f"{k:13s}{cells[0]:>16s}{cells[1]:>16s}")

fig, ax = plt.subplots(2, 4, figsize=(20, 7.5))
for j, k in enumerate(IMGS):
    for i, (name, fn) in enumerate((("top_n", top_n), ("ANMS", anms))):
        p = fn(CAND[k], N); a = ax[i, j]
        a.imshow(IMGS[k], cmap="gray", vmin=0, vmax=255); a.plot(p[:, 1], p[:, 0], "r.", ms=5)
        a.set_title(f"{k} — {name} (phủ {grid_occupancy(p, IMGS[k].shape, (10,10)):.2f})", fontsize=10); a.axis("off")
fig.tight_layout(); plt.show()

c = CAND["streets_lowc"]; half = IMGS["streets_lowc"].shape[1] // 2
right = c[:, 1] >= half
first_right = int(np.argmax(right))          # c đã sắp giảm dần theo R
print(f"Tổng ứng viên: {len(c)}  (nửa phải: {right.sum()}, nửa trái: {(~right).sum()})")
print(f"Điểm top_n đầu tiên ở nửa phải nằm ở hạng #{first_right+1}")
print(f"R(hạng 1) / R(điểm nửa phải mạnh nhất) = {c[0,2] / c[right][0,2]:.0f}x")
a = anms(c, 200); print(f"ANMS N=200: {(a[:,1]>=half).sum()} điểm ở nửa phải")

"""#### 4.2.2. Quét tham số

**Quét 1 — `c_robust` từ 0,05 đến 1,00.** Ngoài độ phủ, đo thêm một đại lượng *cơ chế*: tỉ lệ ứng viên có $r_i=\infty$ (không có điểm nào mạnh hơn $1/c_{robust}$ lần ở bất kỳ đâu). Giả thuyết: các điểm $r=\infty$ hòa nhau, nên `np.argsort(..., kind="stable")` xếp chúng theo R giảm dần, tức hành xử y hệt `top_n`.
"""

def r_values(points, c_robust):
    """Cùng công thức (4) với anms(), nhưng trả về r_i để phân tích. Chỉ dùng ở phần thí nghiệm."""
    pts = points[np.argsort(-points[:, 2])]; xy, z = pts[:, :2], pts[:, 2]
    r = np.full(len(pts), np.inf)
    for i in range(len(pts)):
        s = z[i] < c_robust * z[:i]
        if s.any(): r[i] = np.sqrt(((xy[:i][s] - xy[i]) ** 2).sum(1).min())
    return pts, r

crs = np.round(np.concatenate([np.arange(0.05, 0.50, 0.05), np.arange(0.5, 1.001, 0.025)]), 3)
occ, inf_frac = {}, {}
for k, im in IMGS.items():
    occ[k] = [grid_occupancy(anms(CAND[k], N, cr), im.shape, (10, 10)) for cr in crs]
    inf_frac[k] = [np.isinf(r_values(CAND[k], cr)[1]).mean() for cr in crs]
fig, ax = plt.subplots(1, 2, figsize=(13, 4.5))
for k in IMGS:
    ax[0].plot(crs, occ[k], "o-", ms=3, label=k)
    ax[0].axhline(grid_occupancy(top_n(CAND[k], N), IMGS[k].shape, (10, 10)), ls=":", c=ax[0].lines[-1].get_color(), alpha=.6)
    ax[1].plot(crs, inf_frac[k], "o-", ms=3, label=k)
ax[1].axhline(N / len(CAND["streets_lowc"]), c="k", ls="--", lw=1, label="N / số ứng viên (streets_lowc)")
ax[0].set(xlabel="c_robust", ylabel="phủ lưới 10×10 (N=200)", title="Độ phủ ANMS (đường chấm = top_n)")
ax[1].set(xlabel="c_robust", ylabel="tỉ lệ ứng viên có r = ∞", yscale="log", title="Ứng viên không bị 'triệt' bởi điểm nào")
for a in ax: a.legend(); a.grid(alpha=.3)
fig.tight_layout(); plt.show()
print("c_robust :", *[f"{c:.2f}" for c in crs[::3]])
for k in IMGS: print(f"{k:13s} occ:", *[f"{v:.2f}" for v in occ[k][::3]])
# c lớn nhất mà số điểm r = ∞ còn >= N (dưới mức này N điểm đầu của ANMS toàn là điểm r = ∞)
for k in IMGS:
    n_inf = np.array(inf_frac[k]) * len(CAND[k]); ok = crs[n_inf >= N]
    print(f"{k:13s} c* (n_inf >= N) = {ok.max() if len(ok) else 'không có'}")

"""**Quét 2 — số điểm giữ lại N** (thang log), độ phủ lưới 10×10 trên 4 ảnh. Tìm N mà tại đó `top_n` và ANMS phân kỳ, và N mà mỗi phương pháp đạt phủ ≥ 0,9."""

Ns = np.unique(np.round(np.logspace(np.log10(10), np.log10(1500), 22)).astype(int))
oc_top, oc_an = {}, {}
for k, im in IMGS.items():
    oc_top[k] = [grid_occupancy(top_n(CAND[k], n), im.shape, (10, 10)) for n in Ns]
    oc_an[k]  = [grid_occupancy(anms(CAND[k], n), im.shape, (10, 10)) for n in Ns]
fig, ax = plt.subplots(1, 4, figsize=(20, 4), sharey=True)
for a, k in zip(ax, IMGS):
    a.semilogx(Ns, oc_top[k], "o-", ms=3, label="top_n"); a.semilogx(Ns, oc_an[k], "s-", ms=3, label="ANMS")
    a.set(title=k, xlabel="N"); a.grid(alpha=.3); a.legend()
ax[0].set_ylabel("phủ lưới 10×10"); fig.tight_layout(); plt.show()
def first_N(curve, th=0.9):
    i = np.nonzero(np.array(curve) >= th)[0]; return int(Ns[i[0]]) if len(i) else None
for k in IMGS:
    gap = np.array(oc_an[k]) - np.array(oc_top[k])
    print(f"{k:13s} N đạt phủ>=0.9: top_n={first_N(oc_top[k])}, ANMS={first_N(oc_an[k])};  chênh lệch lớn nhất {gap.max():.2f} tại N={Ns[gap.argmax()]}")

"""**Quét `c_robust` từ 0,5 đến 1,0.** Không có điểm chuyển pha. Độ phủ tăng dần rồi bão hòa: 0,74–0,85 ở c = 0,5 và 0,91–0,97 ở c ≥ 0,8 (forest chậm nhất). Quanh c = 0,9 của đề, đổi c trong [0,8; 1,0] hầu như không đổi kết quả.
- **Giả thuyết "điểm $r=\infty$ hòa nhau nên ANMS thành `top_n`" không xảy ra trong khoảng quét.** Số điểm $r=\infty$ lớn nhất ở c = 0,5 và chỉ là 41 (forest), 15 (streets), 8 (texture, streets_lowc), thấp hơn nhiều so với N = 200. Hiện tượng này chỉ có thể xuất hiện ở c nhỏ hơn 0,5, ngoài phạm vi đề và chưa được đo.
- **Quét N.** Hai đường phân kỳ từ N ≈ 26–33. Chênh lệch lớn nhất là 0,28–0,42 tại N = 138 (streets_lowc: 0,58 tại N = 282), rồi hội tụ khi N tiến tới số ứng viên. ANMS đạt phủ ≥ 0,9 ở N = 222 (forest), 138 (streets, texture), 175 (streets_lowc). `top_n` cần 578, 1182, 455 và 1500; riêng streets_lowc, 1500 là 75% của 1991 ứng viên.

#### 4.2.3. Giải thích thay đổi

Cell dưới trực quan hóa $r_i$, đại lượng duy nhất ANMS tính khác `top_n`, trên ca cực đoan `streets_lowc` với $c=0{,}9$.
"""

c = CAND["streets_lowc"]; half = IMGS["streets_lowc"].shape[1] // 2
pts, r = r_values(c, 0.9)
rf = np.where(np.isinf(r), np.nanmax(r[np.isfinite(r)]) * 1.15, r)    # vẽ r = ∞ ở mức cao hơn r hữu hạn lớn nhất 15%
fig, ax = plt.subplots(1, 2, figsize=(14, 4.5))
rt = pts[:, 1] >= half
ax[0].scatter(np.arange(len(pts))[~rt], rf[~rt], s=6, label="nửa trái (tương phản cao)")
ax[0].scatter(np.arange(len(pts))[rt], rf[rt], s=6, label="nửa phải (tương phản ×0.25)")
ax[0].set(xlabel="hạng theo R (1 = mạnh nhất; top_n lấy từ hạng 1 trở đi)", ylabel="r_i (px)", title="r_i theo hạng R — streets_lowc, c=0.9")
ax[0].legend(); ax[0].grid(alpha=.3)
ax[1].semilogy(pts[:, 2] / pts[0, 2], "k-")
ax[1].set(xlabel="hạng theo R", ylabel="R / R_max", title="Phân bố độ mạnh góc (thang log)"); ax[1].grid(alpha=.3)
fig.tight_layout(); plt.show()
sel = np.argsort(-r, kind="stable")[:200]
print(f"r trung vị nửa phải = {np.median(rf[rt]):.1f}px, nửa trái = {np.median(rf[~rt]):.1f}px")
print(f"Trong 200 điểm ANMS giữ: {(rt[sel]).sum()} điểm nửa phải; trong 200 điểm mạnh nhất: {(rt[:200]).sum()}")
print(f"R(hạng 200)/R_max = {pts[199,2]/pts[0,2]:.3f};  R(trung vị điểm nửa phải)/R_max = {np.median(pts[rt,2])/pts[0,2]:.5f}")

"""- **Đại lượng đổi.** `top_n` xếp hạng theo $f(x_i)=R(x_i)$. ANMS xếp hạng theo $r_i=\min_j\|x_i-x_j\|$ với $f(x_i)<c\,f(x_j)$, tức khoảng cách tới điểm mạnh hơn đáng kể gần nhất. Chỉ bước chọn N điểm cuối cùng khác nhau; tập ứng viên giống hệt.
- **Vì sao `top_n` dồn cụm.** R là bậc 4 theo độ lớn gradient, nên giảm tương phản còn 0,25 làm R giảm cỡ $0{,}25^4=1/256$, khớp với tỉ số 242 đo được. R trải nhiều bậc độ lớn nên mọi điểm vùng đậm đứng trước mọi điểm vùng nhạt: 663 điểm đầu đều ở nửa trái.
- **Vì sao ANMS trải đều.** Điểm ở nửa phải chỉ bị triệt bởi điểm mạnh hơn nó *và* ở gần, mà nửa trái thì ở xa. Vì vậy $r_i$ của nó lớn và được xếp cao: $r$ trung vị nửa phải (9,8 px) gần bằng nửa trái (10,0 px) dù R chênh gần 5 bậc độ lớn. $r$ bỏ thang độ mạnh tuyệt đối, chỉ giữ thông tin hình học cục bộ.
- **Vai trò của `c_robust`.** c quy định "mạnh hơn đáng kể" là $1/c$ lần. Trong [0,5; 1,0] nó chỉ làm $r_N$ thay đổi dần, không đổi bản chất lựa chọn.
- **Hạn chế.** Mỗi ảnh chạy một lần, không có khoảng tin cậy; lưới 10×10 là thang đo thô với N nhỏ; repeatability chỉ đo với phép xoay 30° (chưa đo đổi tỉ lệ hay nhiễu).

"""