"""Render separate B0 and P panels for the browser demo.

The web page plays the two outputs side by side, so each panel is encoded as
its own MP4 at the source frame rate. Labels are rendered by the page, not
burned into the video.
"""

import argparse
from pathlib import Path
import shutil
import subprocess
import sys

import cv2

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from lane_demo.plugins import compare_frame, load  # noqa: E402


def transcode_for_browser(path: Path):
    """Re-encode OpenCV's mp4v output because Chromium cannot decode it."""
    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg is None:
        print(f"warning: ffmpeg not found; {path.name} may not play in Chromium")
        return
    temporary = path.with_name(f"{path.stem}.web{path.suffix}")
    try:
        subprocess.run([ffmpeg, "-y", "-loglevel", "error", "-i", str(path),
                        "-c:v", "libx264", "-preset", "medium", "-crf", "18",
                        "-pix_fmt", "yuv420p", "-movflags", "+faststart",
                        str(temporary)], check=True)
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def render(source: Path, output_dir: Path, stem: str, *, force: bool = False):
    baseline_path = output_dir / f"{stem}_b0.mp4"
    proposed_path = output_dir / f"{stem}_p.mp4"
    if not force and baseline_path.is_file() and proposed_path.is_file():
        print(f"reuse {baseline_path.name}, {proposed_path.name}")
        return baseline_path, proposed_path

    capture = cv2.VideoCapture(str(source))
    if not capture.isOpened():
        raise ValueError(f"Cannot decode {source}")
    fps = capture.get(cv2.CAP_PROP_FPS)
    if not fps or fps <= 0:
        capture.release()
        raise ValueError(f"Cannot determine frame rate of {source}")

    detector = load("lane_curvature.demo_plugin")
    output_dir.mkdir(parents=True, exist_ok=True)
    baseline_writer = None
    proposed_writer = None
    count = 0
    try:
        while (read := capture.read())[0]:
            result = compare_frame(detector.compare, read[1])
            if baseline_writer is None:
                height, width = result.baseline.shape[:2]
                fourcc = cv2.VideoWriter_fourcc(*"mp4v")
                baseline_writer = cv2.VideoWriter(str(baseline_path), fourcc, fps, (width, height))
                proposed_writer = cv2.VideoWriter(str(proposed_path), fourcc, fps, (width, height))
                if not baseline_writer.isOpened() or not proposed_writer.isOpened():
                    raise ValueError(f"Cannot encode into {output_dir}")
            baseline_writer.write(result.baseline)
            proposed_writer.write(result.proposed)
            count += 1
            if count % 50 == 0:
                print(f"Rendered {count} frames", flush=True)
        if not count:
            raise ValueError(f"{source} contains no decodable frames")
    finally:
        capture.release()
        if baseline_writer is not None:
            baseline_writer.release()
        if proposed_writer is not None:
            proposed_writer.release()
    transcode_for_browser(baseline_path)
    transcode_for_browser(proposed_path)
    print(f"{baseline_path} and {proposed_path} | {count} frames at {fps:g} FPS")
    return baseline_path, proposed_path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path,
                        default=ROOT / "output" / "lane_submission" / "samples" / "cua_cong_mo_phong.mp4")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "web_demo" / "assets")
    parser.add_argument("--stem", default="cua_cong_mo_phong")
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    render(args.source, args.output_dir, args.stem, force=args.force)


if __name__ == "__main__":
    main()
