import math
import time
import heapq
import numpy as np


def _get_neighbors(r, c, H, W, connectivity=4):
    """Trả về danh sách các điểm lân cận hợp lệ (nr, nc)."""
    if connectivity == 4:
        offsets = [(-1, 0), (1, 0), (0, -1), (0, 1)]
    elif connectivity == 8:
        offsets = [(-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1)]
    else:
        raise ValueError("connectivity chỉ nhận giá trị 4 hoặc 8.")

    neighbors = []
    for dr, dc in offsets:
        nr, nc = r + dr, c + dc
        if 0 <= nr < H and 0 <= nc < W:
            neighbors.append((nr, nc))
    return neighbors


def _normalize_seeds(seeds):
    """
    Chuẩn hóa danh sách seeds về dạng: list các vùng, mỗi vùng là list các tuple (r, c).
    Hỗ trợ cả trường hợp mỗi seed là 1 pixel (r, c) hoặc 1 tập pixel [(r1, c1), (r2, c2), ...].
    """
    norm_seeds = []
    for s in seeds:
        if (
            isinstance(s, (list, tuple, np.ndarray))
            and len(s) == 2
            and np.isscalar(s[0])
            and np.isscalar(s[1])
        ):
            norm_seeds.append([(int(s[0]), int(s[1]))])
        else:
            region_pts = [(int(pt[0]), int(pt[1])) for pt in s]
            norm_seeds.append(region_pts)
    return norm_seeds


def region_growing_classic(img, seeds, T, order="stack"):
    """Region growing cổ điển, một hoặc nhiều hạt giống.
    order: "stack" (LIFO) hoặc "queue" (FIFO).
    -> mảng nhãn int32, -1 cho pixel không thuộc vùng nào.
    """
    img_f = np.asarray(img, dtype=np.float64)
    H, W = img_f.shape[:2]
    labels = np.full((H, W), -1, dtype=np.int32)

    norm_seeds = _normalize_seeds(seeds)

    for idx, region_pts in enumerate(norm_seeds):
        container = []
        valid_pts = []
        for r, c in region_pts:
            if 0 <= r < H and 0 <= c < W and labels[r, c] == -1:
                labels[r, c] = idx
                container.append((r, c))
                valid_pts.append((r, c))

        if not valid_pts:
            continue

        mu = float(np.mean([img_f[r, c] for r, c in valid_pts]))
        n = len(valid_pts)

        head = 0
        while True:
            if order == "stack":
                if not container:
                    break
                pr, pc = container.pop()
            elif order == "queue":
                if head >= len(container):
                    break
                pr, pc = container[head]
                head += 1
            else:
                raise ValueError("order phải là 'stack' hoặc 'queue'.")

            for qr, qc in _get_neighbors(pr, pc, H, W, connectivity=4):
                if labels[qr, qc] == -1:
                    val = float(img_f[qr, qc])
                    if abs(val - mu) <= T:
                        labels[qr, qc] = idx
                        mu = (mu * n + val) / (n + 1)
                        n += 1
                        container.append((qr, qc))

    return labels


def _compute_delta_and_boundary(r, c, img_f, labels, region_means, H, W, connectivity):
    """
    Tìm vùng kề làm delta nhỏ nhất cho pixel (r, c) và kiểm tra xem có kề nhiều vùng khác nhau không.
    Trả về: (min_delta, best_region_idx, is_boundary_candidate)
    """
    adj_regions = set()
    for nr, nc in _get_neighbors(r, c, H, W, connectivity):
        lbl = labels[nr, nc]
        if lbl >= 0:
            adj_regions.add(int(lbl))

    is_boundary = len(adj_regions) > 1
    val = float(img_f[r, c])

    best_delta = float("inf")
    best_region = -1
    # Duyệt theo thứ tự chỉ số vùng tăng dần để đảm bảo tính tất định
    for reg_idx in sorted(adj_regions):
        d = abs(val - region_means[reg_idx])
        if d < best_delta:
            best_delta = d
            best_region = reg_idx

    return best_delta, best_region, is_boundary


def _make_tie_key(tie, r, c, W, counter, rng):
    """Tạo khóa phá hòa tất định theo cấu hình tie."""
    if tie == "insertion":
        return counter
    elif tie == "raster":
        return r * W + c
    elif tie == "random":
        return rng.random()
    else:
        raise ValueError("tie phải là 'insertion', 'raster' hoặc 'random'.")


def srg(img, seeds, connectivity=4, stale="lazy", tie="insertion", callback=None):
    """Seeded Region Growing (Adams & Bischof 1994), công thức (5). Dùng heapq.
    stale: "lazy" -> tính lại delta khi pop, đẩy lại nếu đã cũ
           "frozen" -> delta theo giá trị hạt giống
    tie: quy tắc phá hoà tất định: "insertion" | "raster" | "random"
    callback: hàm gọi lại để theo dõi tiến trình (nếu cần)
    -> (labels, boundary_mask); mọi pixel đều có nhãn >= 0.
    """
    if stale not in ("lazy", "frozen"):
        raise ValueError("stale phải là 'lazy' hoặc 'frozen'.")

    img_f = np.asarray(img, dtype=np.float64)
    H, W = img_f.shape[:2]
    labels = np.full((H, W), -1, dtype=np.int32)
    boundary_mask = np.zeros((H, W), dtype=bool)

    norm_seeds = _normalize_seeds(seeds)
    num_regions = len(norm_seeds)
    if num_regions == 0:
        raise ValueError("Cần ít nhất 1 hạt giống.")

    region_means = np.zeros(num_regions, dtype=np.float64)
    region_counts = np.zeros(num_regions, dtype=np.int64)

    for idx, region_pts in enumerate(norm_seeds):
        vals = []
        for r, c in region_pts:
            if 0 <= r < H and 0 <= c < W:
                labels[r, c] = idx
                vals.append(float(img_f[r, c]))
        if vals:
            region_means[idx] = float(np.mean(vals))
            region_counts[idx] = len(vals)

    rng = np.random.RandomState(42)
    pq = []
    counter = 0
    in_T = np.zeros((H, W), dtype=bool)

    # Khởi tạo tập T ban đầu từ các lân cận của tất cả hạt giống
    initial_T = []
    for idx, region_pts in enumerate(norm_seeds):
        for r, c in region_pts:
            for nr, nc in _get_neighbors(r, c, H, W, connectivity):
                if labels[nr, nc] == -1 and not in_T[nr, nc]:
                    in_T[nr, nc] = True
                    initial_T.append((nr, nc))

    for r, c in initial_T:
        delta, best_reg, is_bnd = _compute_delta_and_boundary(
            r, c, img_f, labels, region_means, H, W, connectivity
        )
        if is_bnd:
            boundary_mask[r, c] = True
        t_key = _make_tie_key(tie, r, c, W, counter, rng)
        counter += 1
        heapq.heappush(pq, (delta, t_key, counter, r, c, best_reg))

    eps = 1e-12
    n_done = int((labels != -1).sum())
    while pq:
        delta, t_key, cnt, r, c, reg_idx = heapq.heappop(pq)

        if labels[r, c] != -1:
            continue

        # Kiểm tra lại các vùng kề hiện tại của (r, c)
        cur_delta, cur_best_reg, is_bnd = _compute_delta_and_boundary(
            r, c, img_f, labels, region_means, H, W, connectivity
        )
        if is_bnd:
            boundary_mask[r, c] = True

        if stale == "lazy":
            # Nếu delta đã thay đổi so với giá trị lưu trong heap thì đẩy lại
            if abs(cur_delta - delta) > eps or cur_best_reg != reg_idx:
                new_t_key = _make_tie_key(tie, r, c, W, counter, rng)
                counter += 1
                heapq.heappush(pq, (cur_delta, new_t_key, counter, r, c, cur_best_reg))
                continue
            target_reg = cur_best_reg
        else:
            # Với frozen, region_means không đổi nhưng có thể có vùng mới chạm tới pixel này
            target_reg = cur_best_reg if cur_delta < delta - eps else reg_idx

        # Kết nạp pixel (r, c) vào vùng target_reg
        labels[r, c] = target_reg
        n_done += 1
        if callback:
            callback(labels, n_done)
        if stale == "lazy":
            n = region_counts[target_reg]
            region_means[target_reg] = (
                region_means[target_reg] * n + float(img_f[r, c])
            ) / (n + 1)
            region_counts[target_reg] = n + 1

        # Đưa các lân cận chưa gán nhãn vào T
        for nr, nc in _get_neighbors(r, c, H, W, connectivity):
            if labels[nr, nc] == -1:
                ndelta, nreg, nbnd = _compute_delta_and_boundary(
                    nr, nc, img_f, labels, region_means, H, W, connectivity
                )
                if nbnd:
                    boundary_mask[nr, nc] = True
                if not in_T[nr, nc] or ndelta < float("inf"):
                    in_T[nr, nc] = True
                    nt_key = _make_tie_key(tie, nr, nc, W, counter, rng)
                    counter += 1
                    heapq.heappush(pq, (ndelta, nt_key, counter, nr, nc, nreg))

    return labels, boundary_mask


def srg_step_frames(img, seeds, n_frames=8, **kwargs):
    """Ảnh nhãn tại các mốc tiến trình (12%, 25%, ...).
    -> danh sách n_frames mảng nhãn.
    """
    H, W = img.shape[:2]
    marks = [math.ceil(H * W * (k + 1) / n_frames) for k in range(n_frames)]
    frames = []

    def cb(labels, n_done):
        while marks and n_done >= marks[0]:
            frames.append(labels.copy())  # phải copy, vì labels bị sửa tiếp
            marks.pop(0)

    labels, _ = srg(img, seeds, callback=cb, **kwargs)
    while len(frames) < n_frames:  # pixel không với tới được: bù khung cuối
        frames.append(labels.copy())
    return frames


def seed_sensitivity(img, seeds, segment_fn, n_trials=20, jitter=3):
    """Chạy lại segment_fn với hạt giống bị nhiễu +-jitter px.
    -> bản đồ tần suất: mỗi pixel đổi nhãn bao nhiêu lần trên n_trials.
    Cách định lượng độ ổn định mà không cần ground truth.
    """
    img_f = np.asarray(img, dtype=np.float64)
    H, W = img_f.shape[:2]
    norm_seeds = _normalize_seeds(seeds)

    def _extract_labels(res):
        return res[0] if isinstance(res, tuple) else res

    base_labels = _extract_labels(segment_fn(img_f, norm_seeds))
    change_counts = np.zeros((H, W), dtype=np.int32)
    rng = np.random.RandomState(42)

    for _ in range(n_trials):
        jit = [
            [
                (
                    int(np.clip(r + rng.randint(-jitter, jitter + 1), 0, H - 1)),
                    int(np.clip(c + rng.randint(-jitter, jitter + 1), 0, W - 1)),
                )
                for r, c in region
            ]
            for region in norm_seeds
        ]

        trial_labels = _extract_labels(segment_fn(img_f, jit))
        change_counts += (trial_labels != base_labels).astype(np.int32)

    return change_counts / n_trials


if __name__ == "__main__":
    import matplotlib.pyplot as plt
    from skimage import data

    img = data.camera()
    seeds = [[(100, 100)], [(300, 300)]]
    labels, boundary_mask = srg(
        img, seeds, connectivity=4, stale="lazy", tie="insertion"
    )
    # 1. Phân hoạch đầy đủ
    assert (labels >= 0).all()
    # 2. Bảo toàn số vùng
    assert len(np.unique(labels)) == len(seeds)
    # 3. Bất biến thứ tự hạt giống
    K = len(seeds)
    a, _ = srg(img, seeds)
    b, _ = srg(img, seeds[::-1])
    b = (K - 1) - b  # nhãn i của bản đảo ứng với nhãn K-1-i của bản gốc
    print("khác nhau:", int((a != b).sum()), "pixel")  # mong đợi 0
    # 4. Đối chiếu với Region Growing
    thresh = float(img.max() - img.min())
    thresh = float(img.max() - img.min())
    r_stack = region_growing_classic(img, seeds, thresh, order="stack")  # DFS
    r_queue = region_growing_classic(img, seeds, thresh, order="queue")  # BFS
    r_srg, _ = srg(img, seeds)

    for name, (x, y) in {
        "stack vs queue": (r_stack, r_queue),
        "stack vs srg": (r_stack, r_srg),
        "queue vs srg": (r_queue, r_srg),
    }.items():
        d = int((x != y).sum())
        print(f"{name}: {d} pixel khác ({d / x.size * 100:.2f}%)")

    # 5. Ảnh phẳng
    flat = np.full((15, 31), 100.0)
    seeds = [(7, 5), (7, 25)]  # hai seed ở hai đầu
    for tie in ("insertion", "raster", "random"):
        labels, _ = srg(flat, seeds, tie=tie)
        # plt.imshow(labels)
    # plt.figure(figsize=(12, 6))
    # plt.subplot(1, 3, 1)
    # plt.imshow(img, cmap="gray")
    # plt.title("Original Image")
    # # plt.axis("off")

    # plt.subplot(1, 3, 2)
    # plt.imshow(labels, cmap="nipy_spectral")
    # plt.title("Region Growing Labels")
    # # plt.axis("off")

    # plt.subplot(1, 3, 3)
    # plt.imshow(boundary_mask, cmap="gray")
    # plt.title("Boundary Mask")
    # # plt.axis("off")

    # plt.tight_layout()
    # plt.show()
