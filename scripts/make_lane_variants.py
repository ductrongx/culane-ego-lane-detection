"""Generate 10 synthetic lane clips with varied appearance, each straight + curve.

Every clip is 60 s at 25 fps and has the same geometry schedule so straight and
curved sections can be compared across appearances:

    0–15 s   straight
    15–30 s  curve (left)
    30–45 s  straight
    45–60 s  curve (right)

Usage::

    .venv/bin/python scripts/make_lane_variants.py
    .venv/bin/python scripts/make_lane_variants.py --output-dir data_linh/videos
"""

from __future__ import annotations

import argparse
import csv
from pathlib import Path

import cv2
import numpy as np


SIZE = (640, 360)
FPS = 25.0
DURATION = 60.0
FRAMES = int(FPS * DURATION)
STRAIGHT = ((0, 15), (30, 45))
CURVES = ((15, 30), (45, 60))

APPEARANCES = (
    dict(name="pho_ngay", note="trời xanh, nhựa xám, vạch trắng",
         sky=(196, 156, 112), ground=(70, 90, 66), road=(86, 86, 84),
         left=(245, 245, 245), right=(245, 245, 245), noise=3,
         light_amp=.25, light_period=200., cloud_amp=.10, shadow=.55, paint=4, curve_amp=50),
    dict(name="cao_toc_nang", note="nắng gắt, nhựa sáng, vạch trắng mảnh",
         sky=(210, 190, 150), ground=(96, 104, 92), road=(112, 112, 110),
         left=(250, 250, 250), right=(250, 250, 250), noise=2,
         light_amp=.15, light_period=300., cloud_amp=.05, shadow=.45, paint=3, curve_amp=45),
    dict(name="hoang_hon", note="trời cam, nhựa ám vàng, vạch vàng",
         sky=(90, 130, 200), ground=(64, 74, 72), road=(78, 84, 92),
         left=(70, 200, 240), right=(70, 200, 240), noise=3,
         light_amp=.30, light_period=240., cloud_amp=.12, shadow=.55, paint=4, curve_amp=55),
    dict(name="mua_am", note="trời xám, đường ướt tối, tương phản thấp",
         sky=(150, 150, 150), ground=(58, 62, 60), road=(58, 60, 60),
         left=(210, 210, 210), right=(210, 210, 210), noise=4,
         light_amp=.35, light_period=180., cloud_amp=.18, shadow=.50, paint=4, curve_amp=50),
    dict(name="ham_toi", note="trong hầm, nền tối, sáng thay đổi nhanh",
         sky=(28, 28, 30), ground=(24, 26, 26), road=(40, 42, 44),
         left=(235, 235, 235), right=(235, 235, 235), noise=2,
         light_amp=.50, light_period=120., cloud_amp=.00, shadow=.45, paint=5, curve_amp=60),
    dict(name="duong_dat", note="nền cỏ, đường đất nâu, vạch trắng",
         sky=(150, 176, 160), ground=(62, 96, 58), road=(72, 92, 108),
         left=(240, 240, 240), right=(240, 240, 240), noise=5,
         light_amp=.20, light_period=260., cloud_amp=.08, shadow=.55, paint=4, curve_amp=45),
    dict(name="vach_vang", note="nhựa tối, vạch vàng dày",
         sky=(120, 130, 140), ground=(52, 58, 52), road=(64, 64, 62),
         left=(60, 205, 240), right=(60, 205, 240), noise=3,
         light_amp=.28, light_period=220., cloud_amp=.10, shadow=.50, paint=5, curve_amp=50),
    dict(name="nhieu_hat", note="nhiễu hạt mạnh trên mặt đường",
         sky=(170, 165, 150), ground=(74, 78, 70), road=(92, 90, 86),
         left=(245, 245, 245), right=(245, 245, 245), noise=9,
         light_amp=.22, light_period=210., cloud_amp=.09, shadow=.55, paint=4, curve_amp=45),
    dict(name="bong_cay", note="bóng cây đổ ngang mặt đường",
         sky=(190, 175, 130), ground=(66, 88, 62), road=(84, 88, 84),
         left=(245, 245, 245), right=(245, 245, 245), noise=3,
         light_amp=.24, light_period=230., cloud_amp=.06, shadow=.62, paint=4, curve_amp=55),
    dict(name="dem_den", note="đêm, đường tối, vạch sáng",
         sky=(34, 30, 26), ground=(26, 28, 26), road=(46, 46, 48),
         left=(250, 250, 250), right=(250, 250, 250), noise=2,
         light_amp=.45, light_period=150., cloud_amp=.00, shadow=.40, paint=5, curve_amp=55),
)


def smoothstep(x: float) -> float:
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


def bend_at(t: float, amplitude: float) -> float:
    left = smoothstep((t - 15) / 2) * (1 - smoothstep((t - 30) / 2))
    right = smoothstep((t - 45) / 2) * (1 - smoothstep((t - 60) / 2))
    return amplitude * (left - right)


def _lanes(index: int, spec: dict, rows: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    t01 = (rows - 215) / 52.5 - 1
    bend = bend_at(index / FPS, spec["curve_amp"])
    center = 322 + .15 * (rows - 215) + bend * (t01**2 - 1)
    half_width = np.maximum(5, 44 + .89 * (rows - 215))
    return center - half_width, center + half_width


def lane_truth(index: int, spec: dict) -> np.ndarray:
    """Ground-truth x of the two lane boundaries at rows 215..320 step 5."""
    left, right = _lanes(index, spec, np.arange(215, 321, 5))
    return np.stack((left, right))


def sample_frame(index: int, spec: dict, texture: np.ndarray) -> np.ndarray:
    image = np.empty((SIZE[1], SIZE[0], 3), dtype=np.uint8)
    image[:177] = spec["sky"]
    image[177:] = spec["ground"]
    rows = np.arange(177, SIZE[1])
    left, right = _lanes(index, spec, rows)

    def points(x):
        return np.column_stack((np.rint(x), rows)).astype(np.int32)

    road = np.vstack((points(left - 16), points(right + 19)[::-1]))
    cv2.fillPoly(image, [road], spec["road"], cv2.LINE_AA)
    cv2.polylines(image, [points(left)], False, spec["left"], spec["paint"], cv2.LINE_AA)
    cv2.polylines(image, [points(right)], False, spec["right"], spec["paint"], cv2.LINE_AA)

    shade = np.zeros(image.shape[:2], dtype=np.uint8)
    shift = int(1.05 * index) % 780
    cv2.fillPoly(shade, [np.array([[0, 242 - shift], [640, 290 - shift], [640, 326 - shift],
                                  [0, 282 - shift]], np.int32)], 1)
    dark = shade.astype(bool) & (np.arange(SIZE[1])[:, None] >= 177)
    image[dark] = np.rint(image[dark] * spec["shadow"]).astype(np.uint8)

    image = image.astype(np.float32)
    phase = 2 * np.pi * index / spec["light_period"]
    image *= 1 - spec["light_amp"] * (0.5 - 0.5 * np.cos(phase))
    if spec["cloud_amp"]:
        sigma = 140.
        cx = (index / spec["light_period"] % 1.) * (SIZE[0] + 2 * sigma) - sigma
        cloud = 1 - spec["cloud_amp"] * np.exp(-0.5 * ((np.arange(SIZE[0])[None, :] - cx) / sigma) ** 2)
        image *= cloud[..., None]
    return np.clip(image.astype(np.int16) + texture, 0, 255).astype(np.uint8)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=Path("data_linh/videos"))
    parser.add_argument("--frames", type=int, default=FRAMES)
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(121036)
    manifest = []
    for number, spec in enumerate(APPEARANCES, 1):
        texture = rng.integers(-spec["noise"], spec["noise"] + 1,
                               size=(SIZE[1], SIZE[0], 1), dtype=np.int16)
        video = args.output_dir / f"nhan_tao_{number:02d}_{spec['name']}.mp4"
        writer = cv2.VideoWriter(str(video), cv2.VideoWriter_fourcc(*"mp4v"), FPS, SIZE)
        if not writer.isOpened():
            raise RuntimeError(f"Cannot write {video}")
        try:
            for index in range(args.frames):
                writer.write(sample_frame(index, spec, texture))
        finally:
            writer.release()
        manifest.append(dict(file=video.name, appearance=spec["name"], note=spec["note"],
                             straight_seconds="0-15, 30-45", curve_seconds="15-30 (trái), 45-60 (phải)"))
        print(video, flush=True)
    with (args.output_dir / "nhan_tao_10.csv").open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=["file", "appearance", "note", "straight_seconds", "curve_seconds"])
        writer.writeheader()
        writer.writerows(manifest)


if __name__ == "__main__":
    main()
