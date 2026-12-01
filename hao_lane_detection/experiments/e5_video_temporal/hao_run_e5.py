"""E5 – video cao tốc: v0.2 (λ = 0) vs v0.3 (cộng dồn ridge λ = 0.9), thước đo ổn định không cần nhãn.

Chạy: .venv/bin/python -I hao_lane_detection/experiments/e5_video_temporal/hao_run_e5.py
      [--tag udacity --video project=/đường/dẫn/project_video.mp4 ...]   (mặc định: 3 video comma2k19)
Kết quả: results/<tag>/summary.csv, results/<video>_timeline.png; video so sánh -> to_human/e5/<video>.mp4 (không lên git)
"""
import argparse
import subprocess
import sys
from pathlib import Path

import cv2
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parents[3]
for path in ("src", "experiments/lane_curvature", "hao_lane_detection", "hao_lane_detection/experiments/v0_1_curvature"):
    sys.path.insert(0, str(REPO / path))
from lane_curvature.features import ROWS, SIZE, Observations, observe, ridge_response  # noqa: E402
from lane_curvature.proposed import PConfig  # noqa: E402
from shared import compare  # noqa: E402  (file của Đức, chỉ import)
from hao_pipeline import (BOTTOM_Y, HaoLaneDetectorV01, HaoLaneTrackerV04, accumulate_ridge, fit_boundary,
                          ridge_on_rows, tangent_extension, video_rows)  # noqa: E402
from hao_run_v0_1 import load_v0  # noqa: E402

HERE = Path(__file__).resolve().parent
DATA = REPO / "hao_lane_detection/data/comma2k19_highway"
VIDEOS = {
    "day1": DATA / "2018-07-30--13-03-07_18/video.hevc",
    "day2_overpass": DATA / "2018-08-03--10-35-16_13/video.hevc",
    "night_rain": DATA / "2018-07-27--06-03-57_10_night.hevc",
}
DECAY = 0.9      # λ cộng dồn ridge, chọn trước khi chạy (EXPERIMENTS.md, E5)
MAX_HOLD = 10    # v0.4: giữ đường khung trước tối đa N khung (EXPERIMENTS.md, E6)
FPS, JUMP_PX = 20, 20


def x_at_270(curves, row_y):
    """x của hai biên ở y = 270 (hàng đo ổn định). Lưới dừng trước 270 (nắp xe camera cao hơn)
    -> kéo dài tiếp tuyến từ hai hàng cuối: x(270) = x_n + (x_n − x_{n−1})·(270 − y_n)/(y_n − y_{n−1})."""
    hit = np.flatnonzero(row_y == BOTTOM_Y)
    if hit.size:
        return curves[0, hit[0]], curves[1, hit[0]]
    slope = (curves[:, -1] - curves[:, -2]) / (row_y[-1] - row_y[-2])
    xs = curves[:, -1] + slope * (BOTTOM_Y - row_y[-1])
    return xs[0], xs[1]


def bow(curves, row_y):
    """Độ vồng của đường vẽ: max |x − dây cung| qua hai biên; dây cung nối hai đầu khoảng vẽ. NaN nếu thiếu đường."""
    if not np.isfinite(curves).all():
        return np.nan
    chord = curves[:, [0]] + (curves[:, [-1]] - curves[:, [0]]) * (row_y - row_y[0]) / (row_y[-1] - row_y[0])
    return float(np.max(np.abs(curves - chord)))


def video_fps(path):
    """fps của video: HEVC thô của comma2k19 không ghi fps -> 20; mp4 -> đọc bằng ffprobe."""
    if path.suffix == ".hevc":
        return FPS
    rate = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v", "-show_entries", "stream=r_frame_rate",
                           "-of", "csv=p=0", str(path)], capture_output=True, text=True, check=True).stdout.strip()
    num, den = rate.split("/")
    return float(num) / float(den)


def read_frames(path):
    """Giải mã video bằng ffmpeg -> từng khung BGR 640×360 (cùng cỡ resize_image của Đức)."""
    width, height = SIZE
    source = ["-f", "hevc", "-r", str(FPS)] if path.suffix == ".hevc" else []
    cmd = ["ffmpeg", "-v", "error", *source, "-i", str(path),
           "-vf", f"scale={width}:{height}:flags=area", "-f", "rawvideo", "-pix_fmt", "bgr24", "-"]
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE)
    size = width * height * 3
    while (buf := proc.stdout.read(size)) and len(buf) == size:
        yield np.frombuffer(buf, np.uint8).reshape(height, width, 3).copy()
    proc.wait()


class VideoLaneRunner:
    """Chạy v0.2 / v0.3 theo thứ tự khung; giữ ridge cộng dồn của khung trước (trạng thái)."""
    row_y = ROWS  # lưới hàng của đầu ra (Đức); v0.5 dùng lưới theo camera

    def __init__(self, detector, decay):
        self.detector = detector
        self.decay = decay
        self.previous_ridge = None

    def step(self, image):
        """Một khung: ① ridge (+ cộng dồn) -> ② sợi -> ③ cặp (không có -> Đức) -> ④ P + tiếp tuyến."""
        ridge = accumulate_ridge(self.previous_ridge, ridge_response(image), self.decay)
        self.previous_ridge = ridge
        strands = self.detector.build_strands(ridge)
        pair = self.detector.choose_pair(strands)
        if pair is None:
            obs = observe(image)
        else:
            guides = np.array([np.polyval(s.line(), ROWS) for s in pair])
            obs = Observations(ridge, guides, tuple(s.to_lane_points() for s in pair))
        curves = tangent_extension(compare(obs, PConfig())[0]["P"])
        xl, xr = x_at_270(curves, self.row_y)
        return curves, dict(n_strands=len(strands), fallback=pair is None, xL=xl, xR=xr)


class VideoLaneTracker(VideoLaneRunner):
    """v0.4: như v0.3, thêm kỳ vọng từ cặp khung trước (cổng + phạt trong detector) và giữ đường tối đa MAX_HOLD khung."""

    def __init__(self, detector, decay, max_hold=MAX_HOLD):
        super().__init__(detector, decay)
        self.max_hold = max_hold
        self.held = 0
        self.last_curves = None

    def step(self, image):
        """Có cặp -> cập nhật kỳ vọng; không có cặp -> giữ đường cũ (≤ N khung) rồi bỏ kỳ vọng và rơi về Đức."""
        ridge = accumulate_ridge(self.previous_ridge, ridge_response(image), self.decay)
        self.previous_ridge = ridge
        strands = self.detector.build_strands(ridge)
        pair = self.detector.choose_pair(strands)
        if pair is None and self.last_curves is not None and self.held < self.max_hold:
            self.held += 1
            curves = self.last_curves
            xl, xr = x_at_270(curves, self.row_y)
            return curves, dict(n_strands=len(strands), fallback=False, held=True, xL=xl, xR=xr)
        if pair is None:
            self.detector.previous, self.last_curves, self.held = None, None, 0  # hết giữ -> chọn lại tự do
            curves = tangent_extension(compare(observe(image), PConfig())[0]["P"])
        else:
            guides = np.array([np.polyval(s.line(), ROWS) for s in pair])
            obs = Observations(ridge, guides, tuple(s.to_lane_points() for s in pair))
            curves = tangent_extension(compare(obs, PConfig())[0]["P"])
            self.detector.previous = tuple(float(np.polyval(s.line(), BOTTOM_Y)) for s in pair)
            self.last_curves, self.held = curves, 0
        xl, xr = x_at_270(curves, self.row_y)
        return curves, dict(n_strands=len(strands), fallback=pair is None, held=False, xL=xl, xR=xr)


class VideoModeTracker(VideoLaneTracker):
    """v0.5: như v0.4 nhưng ①② chạy trên lưới hàng theo camera (tới ngay trên nắp xe) và ④ = fit_boundary
    (thẳng / parabol theo kiểm chứng chéo, tiếp tuyến ngoài khoảng sợi phủ) thay cho P của Đức."""

    def __init__(self, detector, decay, row_y, max_hold=MAX_HOLD):
        super().__init__(detector, decay, max_hold)
        self.row_y = row_y

    def step(self, image):
        """Như v0.4; hết giữ thì rơi về Đức (đường của Đức nội suy sang lưới mới, NaN ngoài y 215–320)."""
        ridge = accumulate_ridge(self.previous_ridge, ridge_on_rows(image, self.row_y), self.decay)
        self.previous_ridge = ridge
        strands = self.detector.build_strands(ridge)
        pair = self.detector.choose_pair(strands)
        info = dict(n_strands=len(strands), fallback=False, held=False, curved_L=np.nan, curved_R=np.nan)
        if pair is None and self.last_curves is not None and self.held < self.max_hold:
            self.held += 1
            curves, info["held"] = self.last_curves, True
        elif pair is None:
            self.detector.previous, self.last_curves, self.held = None, None, 0
            duc = tangent_extension(compare(observe(image), PConfig())[0]["P"])
            curves = np.array([np.interp(self.row_y, ROWS, side, left=np.nan, right=np.nan) for side in duc])
            info["fallback"] = True
        else:
            fits = [fit_boundary(self.row_y[s.rows], s.xs, s.weights, self.row_y) for s in pair]
            curves = np.array([x for x, _ in fits])
            info["curved_L"], info["curved_R"] = (float(c) for _, c in fits)
            self.detector.previous = tuple(float(np.polyval(s.line(), BOTTOM_Y)) for s in pair)
            self.last_curves, self.held = curves, 0
        info["xL"], info["xR"] = x_at_270(curves, self.row_y)
        return curves, info


def make_runners(priors, params, names, bottom_y=BOTTOM_Y):
    """Tạo runner mới (detector riêng, trạng thái riêng) cho từng biến thể được chọn."""
    def detector(cls):
        return cls(priors, **params, curve_link=False, term_weights=(1, 1, 0))  # v0.2 đã khoá
    factories = {
        "v0.2": lambda: VideoLaneRunner(detector(HaoLaneDetectorV01), 0.0),
        "v0.3": lambda: VideoLaneRunner(detector(HaoLaneDetectorV01), DECAY),
        "v0.4": lambda: VideoLaneTracker(detector(HaoLaneTrackerV04), DECAY),
        "v0.5": lambda: VideoModeTracker(video_detector(), DECAY, rows),
    }
    rows = video_rows(bottom_y)

    def video_detector():
        """Detector v0.4 trên lưới camera: tìm vạch ở MỌI hàng của lưới."""
        return HaoLaneTrackerV04(priors, **params, curve_link=False, term_weights=(1, 1, 0),
                                 row_y=rows, search_rows=np.ones(rows.size, bool))
    return {name: factories[name]() for name in names}


def stability(df):
    """Thước đo ổn định: % mất đường, số lần hiện↔mất, số lần nhảy > 20 px, % rơi về Đức, số sợi TB."""
    missing = df.xL.isna() | df.xR.isna()
    toggles = int(((missing != missing.shift(1)) & (df.index > 0)).sum())
    jumps = int(((df.xL.diff().abs() > JUMP_PX) | (df.xR.diff().abs() > JUMP_PX)).sum())
    curved = df[["curved_L", "curved_R"]].to_numpy(float) if "curved_L" in df else np.full((len(df), 2), np.nan)
    return {"%mất_đường": round(100 * missing.mean(), 1), "hiện↔mất": toggles, "nhảy>20px": jumps,
            "%rơi_về_Đức": round(100 * df.fallback.mean(), 1), "sợi_TB": round(df.n_strands.mean(), 2),
            "%biên_parabol": round(100 * np.nanmean(curved), 1) if np.isfinite(curved).any() else np.nan,
            "vồng_trung_vị": round(float(np.nanmedian(df.bow)), 1), "vồng_P95": round(float(np.nanpercentile(df.bow, 95)), 1)}


def draw(image, curves, row_y, label, fallback):
    """Vẽ hai biên lên khung; xanh = v0.x tự chọn cặp, đỏ = rơi về Đức."""
    vis = image.copy()
    color = (0, 0, 255) if fallback else (0, 255, 0)
    for side in curves:
        ok = np.isfinite(side)
        if ok.sum() >= 2:
            cv2.polylines(vis, [np.stack([side[ok], row_y[ok]], 1).round().astype(np.int32)], False, color, 2)
    cv2.putText(vis, label + (" FALLBACK" if fallback else ""), (8, 22), cv2.FONT_HERSHEY_SIMPLEX, .6, color, 2)
    return vis


def run_video(name, path, runners, movie_dir):
    """Chạy các biến thể song song trên cùng khung; ghi video ghép ngang và trả bảng từng khung."""
    fps = video_fps(path)
    writer = cv2.VideoWriter(str(movie_dir / f"{name}.mp4"), cv2.VideoWriter_fourcc(*"mp4v"), fps,
                             (SIZE[0] * len(runners), SIZE[1]))
    rows = []
    for k, image in enumerate(read_frames(path)):
        panels = []
        for variant, runner in runners.items():
            curves, info = runner.step(image)
            rows.append({"video": name, "variant": variant, "frame": k, "t": k / fps,
                         "bow": bow(curves, runner.row_y), **info})
            panels.append(draw(image, curves, runner.row_y, f"{variant} {k / fps:5.2f}s", info["fallback"]))
        writer.write(np.hstack(panels))
    writer.release()
    return pd.DataFrame(rows)


def plot_timeline(df, name, out):
    """x ở y = 270 theo thời gian cho từng biến thể; chấm đỏ ở đáy = khung mất đường."""
    variants = list(dict.fromkeys(df.variant))
    fig, axes = plt.subplots(len(variants), 1, figsize=(15, 3.2 * len(variants)), sharex=True, sharey=True)
    for ax, variant in zip(axes, variants):
        part = df[df.variant == variant].reset_index(drop=True)
        t = part.t
        ax.plot(t, part.xL, ".", ms=2, label="x trái (y=270)")
        ax.plot(t, part.xR, ".", ms=2, label="x phải (y=270)")
        missing = part.xL.isna() | part.xR.isna()
        ax.plot(t[missing], np.full(missing.sum(), -40), "|", color="r", ms=8, label="mất đường")
        s = stability(part)
        ax.set_title(f"{name} – {variant}: mất {s['%mất_đường']}%, hiện↔mất {s['hiện↔mất']}, nhảy {s['nhảy>20px']}")
        ax.set_ylabel("x (px)"); ax.legend(loc="upper right", fontsize=8)
    axes[-1].set_xlabel("thời gian (s)")
    plt.tight_layout(); plt.savefig(out, dpi=100); plt.close(fig)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--video", action="append", default=[], help="TÊN=ĐƯỜNG_DẪN, lặp lại được")
    parser.add_argument("--tag", default="", help="thư mục con cho kết quả (để trống = comma2k19)")
    parser.add_argument("--variants", default="v0.2,v0.3", help="các biến thể, cách nhau dấu phẩy")
    parser.add_argument("--bottom-y", type=int, default=BOTTOM_Y, help="v0.5: hàng cuối ngay trên nắp xe của camera")
    args = parser.parse_args()
    videos = dict(v.split("=", 1) for v in args.video) if args.video else VIDEOS
    videos = {name: Path(path) for name, path in videos.items()}
    priors, params = load_v0()
    names = args.variants.split(",")
    results, movies = HERE / "results" / args.tag, REPO / "hao_lane_detection/to_human/e5" / args.tag
    results.mkdir(parents=True, exist_ok=True); movies.mkdir(parents=True, exist_ok=True)
    summary, frames = [], []
    for name, path in videos.items():
        df = run_video(name, path, make_runners(priors, params, names, args.bottom_y), movies)
        frames.append(df)
        plot_timeline(df, name, results / f"{name}_timeline.png")
        for variant in names:
            summary.append({"video": name, "variant": variant, **stability(df[df.variant == variant].reset_index(drop=True))})
        print(name, "xong")
    pd.concat(frames).to_csv(results / "per_frame.csv", index=False)
    table = pd.DataFrame(summary)
    table.to_csv(results / "summary.csv", index=False)
    print(table.to_string(index=False))
