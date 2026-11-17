from collections import deque
from pathlib import Path
import numpy as np

import cv2 


# check record of invalid pixels
def is_invalid_px(row, col, img):
    return not (0 <= row < img.shape[0] and 0 <= col < img.shape[1])


def log_mu(n, mu):
    # mu theo thứ tự kênh của ảnh (cv2 đọc ảnh màu là BGR)
    mu_str = ", ".join(f"{v:7.2f}" for v in mu)
    print(f"N = {n:>8d} | mu = [{mu_str}]")


def region_growing(img, seed, T, order = "stack", log_every = 0):
    # log_every = 0: không log; = 1: log mỗi khi N tăng; = k: log mỗi k lần N tăng

    if img.ndim == 2:
        img = img[:, :, None]
    elif img.ndim != 3:
        raise ValueError("img phải là (H, W) hoặc (H, W, C)")


    if(is_invalid_px(seed[0], seed[1], img)):
        raise ValueError("Invalid seed")

    mask = np.zeros(img.shape[:2], dtype=np.uint8)
    seed_row = seed[0]
    seed_col = seed[1]


    mu = img[seed_row, seed_col, :].astype(np.float64)
    n = 1
    mask[seed_row, seed_col] = 255
    if log_every:
        log_mu(n, mu)


    frontier = deque([(seed_row,seed_col)])
    while frontier:
        if order == "stack":
            row, col = frontier.pop()        # lấy cuối
        else:
            row, col = frontier.popleft()    # lấy đầu

        neighbor = [
             (row+1, col),
             (row-1, col),
             (row, col+1),
             (row, col-1)
              ]

        for nr, nc in neighbor :

            if is_invalid_px(nr, nc, img) or mask[nr, nc] != 0:
                continue

            pixel = img[nr, nc, :].astype(np.float64)

            if np.all(np.abs(pixel - mu) <= T):

                mask[nr, nc] = 255
                mu = (mu * n + pixel) / (n + 1)
                n += 1
                if log_every and n % log_every == 0:
                    log_mu(n, mu)
                frontier.append((nr, nc))

    if log_every and n % log_every != 0:
        log_mu(n, mu)   # luôn log giá trị cuối cùng
    return mask


def segment_image(path, seed, T, order="queue", scale=0.25, log_every=1000,
                  out_dir=None, show=True):
    """Đọc ảnh từ `path`, chạy region growing tại `seed` (row, col) trên ảnh GỐC,
    log mu mỗi khi N tăng, rồi lưu + hiển thị kết quả segmentation.

    scale: thu nhỏ ảnh trước khi chạy (ảnh gốc ~18 triệu pixel, chạy Python thuần rất lâu).
    """
    img = cv2.imread(str(path))
    if img is None:
        raise FileNotFoundError(f"Không đọc được ảnh: {path}")

    if scale != 1:
        img = cv2.resize(img, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    seed_s = (int(seed[0] * scale), int(seed[1] * scale))

    print(f"Ảnh: {path} | shape sau resize: {img.shape} | seed={seed_s} "
          f"| pixel seed (BGR)={img[seed_s].tolist()} | T={T} | order={order}")
    print("mu theo thứ tự kênh BGR")

    mask = region_growing(img, seed_s, T, order=order, log_every=log_every)

    n_px = int(np.count_nonzero(mask))
    print(f"Tổng số pixel trong vùng: {n_px} ({100 * n_px / mask.size:.2f}% ảnh)")

    # Overlay: vùng segment tô xanh lá, viền đỏ, seed chấm xanh dương
    overlay = img.copy()
    overlay[mask > 0] = (0.5 * overlay[mask > 0] + 0.5 * np.array([0, 255, 0])).astype(np.uint8)
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    cv2.drawContours(overlay, contours, -1, (0, 0, 255), 2)
    cv2.circle(overlay, (seed_s[1], seed_s[0]), 6, (255, 0, 0), -1)

    out_dir = Path(out_dir) if out_dir else Path(path).parent
    stem = Path(path).stem
    cv2.imwrite(str(out_dir / f"{stem}_mask.png"), mask)
    cv2.imwrite(str(out_dir / f"{stem}_overlay.png"), overlay)
    print(f"Đã lưu: {out_dir / f'{stem}_mask.png'} và {out_dir / f'{stem}_overlay.png'}")

    if show:
        import matplotlib.pyplot as plt
        fig, ax = plt.subplots(1, 3, figsize=(15, 7))
        ax[0].imshow(cv2.cvtColor(img, cv2.COLOR_BGR2RGB)); ax[0].set_title("Ảnh gốc")
        ax[1].imshow(mask, cmap="gray"); ax[1].set_title(f"Mask (N={n_px})")
        ax[2].imshow(cv2.cvtColor(overlay, cv2.COLOR_BGR2RGB)); ax[2].set_title("Overlay")
        for a in ax:
            a.axis("off")
        plt.tight_layout()
        plt.show()

    return mask

def test8x8(): 

    img = np.array([
        [10, 12, 14, 16, 30, 70, 90, 92],
        [11, 13, 15, 18, 32, 72, 91, 93],
        [12, 14, 16, 20, 34, 74, 92, 94],
        [13, 15, 22, 24, 36, 76, 93, 95],
        [14, 16, 23, 25, 38, 78, 94, 96],
        [40, 42, 44, 46, 48, 80, 95, 97],
        [41, 43, 45, 47, 49, 82, 96, 98],
        [42, 44, 46, 48, 50, 84, 97, 99],
    ], dtype=np.uint8)


    seed = (0, 0)  
    T = 4

    mine = (region_growing(img, seed, T, order="queue") > 0).astype(np.uint8)

    h, w = img.shape
    lib_mask = np.zeros((h + 2, w + 2), np.uint8)
    flags = 4 | cv2.FLOODFILL_MASK_ONLY | cv2.FLOODFILL_FIXED_RANGE
    cv2.floodFill(img.copy(), lib_mask, (seed[1], seed[0]), 0, T, T, flags)
    lib = lib_mask[1:-1, 1:-1]


    print("INPUT")
    print(img)
    print(f"seed={seed} value={int(img[seed])} T={T}")
    print("\nCUA BAN")
    print(mine)
    print("\nOpenCV FIXED_RANGE")
    print(lib)
    print("\ngiong nhau:", np.array_equal(mine, lib))
    for r, c in np.argwhere(mine != lib):
        print(
            f"  ({r},{c}) value={int(img[r, c])} "
            f"ban={int(mine[r, c])} opencv={int(lib[r, c])}"
        )
 

if __name__ == "__main__":
    import argparse

    # Tham số cố định (sửa trực tiếp ở đây nếu cần)
    SEED = (300, 222)   # (row, col) theo toạ độ ảnh gốc, nằm trên khăn trắng
    T = 15
    ORDER = "queue"
    SCALE = 0.25

    parser = argparse.ArgumentParser(description="Region growing trên ảnh")
    parser.add_argument("--img", default=str(Path(__file__).parent / "anh" / "5B-region_growing" / "img01-5B.jpg"),
                        help="đường dẫn ảnh input")
    parser.add_argument("--log-every", type=int, default=200,
                        help="log mu sau mỗi bao nhiêu lần cập nhật (mặc định 200)")
    args = parser.parse_args()

    segment_image(args.img, SEED, T, order=ORDER, scale=SCALE, log_every=args.log_every)
