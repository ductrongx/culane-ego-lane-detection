"""Create a small, synthetic lane clip for an offline demo smoke test."""

import argparse
from pathlib import Path

import cv2
import numpy as np


SIZE = (640, 360)
FPS = 25
FRAMES = 150


def sample_frame(index, texture, *, frames=FRAMES, light_amp=0., light_period=250., cloud_amp=0.):
    image = np.empty((SIZE[1], SIZE[0], 3), dtype=np.uint8)
    image[:177] = (190, 155, 108)
    image[177:] = (54, 73, 58)
    y = np.arange(177, SIZE[1])
    t = (y - 215) / 52.5 - 1
    bend = 8 + 13 * np.sin(2 * np.pi * index / frames)
    center = 322 + .15 * (y - 215) + bend * (t**2 - 1)
    half_width = np.maximum(5, 44 + .89 * (y - 215))
    left, right = center - half_width, center + half_width

    def points(x):
        return np.column_stack((np.rint(x), y)).astype(np.int32)

    road = np.vstack((points(left - 16), points(right + 19)[::-1]))
    cv2.fillPoly(image, [road], (84, 83, 80), cv2.LINE_AA)
    cv2.polylines(image, [points(left)], False, (19, 204, 246), 4, cv2.LINE_AA)
    cv2.polylines(image, [points(right)], False, (226, 228, 232), 4, cv2.LINE_AA)
    shade = np.zeros(image.shape[:2], dtype=np.uint8)
    shift = int(1.05 * index) % 780
    cv2.fillPoly(shade, [np.array([[0, 242 - shift], [640, 290 - shift], [640, 326 - shift],
                                  [0, 282 - shift]], np.int32)], 1)
    dark = shade.astype(bool) & (np.arange(SIZE[1])[:, None] >= 177)
    image[dark] = np.rint(image[dark] * .67).astype(np.uint8)
    image = image.astype(np.float32)
    if light_amp:
        phase = 2 * np.pi * index / max(1., light_period)
        image *= 1 - light_amp * (0.5 - 0.5 * np.cos(phase))
    if cloud_amp:
        sigma = 140.
        x0 = (index / max(1., light_period) % 1.) * (SIZE[0] + 2 * sigma) - sigma
        cloud = 1 - cloud_amp * np.exp(-0.5 * ((np.arange(SIZE[0])[None, :] - x0) / sigma) ** 2)
        image *= cloud[..., None]
    return np.clip(image.astype(np.int16) + texture, 0, 255).astype(np.uint8)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=Path("samples"))
    parser.add_argument("--name", default="cua_cong_mo_phong")
    parser.add_argument("--frames", type=int, default=FRAMES)
    parser.add_argument("--fps", type=float, default=FPS)
    parser.add_argument("--light-amp", type=float, default=0.,
                        help="Biên độ thay đổi sáng toàn khung (0–0.8), chu kỳ --light-period")
    parser.add_argument("--light-period", type=float, default=250.,
                        help="Chu kỳ thay đổi sáng, tính bằng khung")
    parser.add_argument("--cloud-amp", type=float, default=0.,
                        help="Biên độ mảng tối (mây/bóng mềm) quét ngang")
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    video = args.output_dir / f"{args.name}.mp4"
    still = args.output_dir / f"{args.name}.png"
    rng = np.random.default_rng(121036)
    texture = rng.integers(-4, 5, size=(SIZE[1], SIZE[0], 1), dtype=np.int16)
    writer = cv2.VideoWriter(str(video), cv2.VideoWriter_fourcc(*"mp4v"), args.fps, SIZE)
    if not writer.isOpened():
        raise RuntimeError(f"Cannot write {video}")
    try:
        for index in range(args.frames):
            writer.write(sample_frame(index, texture, frames=args.frames, light_amp=args.light_amp,
                                      light_period=args.light_period, cloud_amp=args.cloud_amp))
    finally:
        writer.release()
    encoded, image = cv2.imencode(".png", sample_frame(args.frames // 4, texture, frames=args.frames,
                                                       light_amp=args.light_amp, light_period=args.light_period,
                                                       cloud_amp=args.cloud_amp))
    if not encoded:
        raise RuntimeError(f"Cannot write {still}")
    image.tofile(still)
    print(f"{still} and {video}")


if __name__ == "__main__":
    main()
