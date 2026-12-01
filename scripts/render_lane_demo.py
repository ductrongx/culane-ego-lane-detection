"""Render an offline side-by-side comparison at the source frame rate."""

import argparse
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import cv2
import numpy as np

SOURCE_ROOT = Path(__file__).resolve().parents[1] / "src"
sys.path.insert(0, str(SOURCE_ROOT))

from lane_demo.plugins import compare_frame, discover, load  # noqa: E402


def panel(image, size, label):
    frame = image.copy() if image.shape[1::-1] == size else cv2.resize(image, size)
    cv2.rectangle(frame, (0, 0), (frame.shape[1] - 1, 27), (16, 21, 28), -1)
    cv2.putText(frame, label, (9, 19), cv2.FONT_HERSHEY_SIMPLEX, .56, (246, 246, 246), 1, cv2.LINE_AA)
    return frame


def render(source, output, detector, *, tracking=False):
    compare = detector.compare_video if tracking else detector.compare
    if compare is None:
        raise ValueError("This package has no video tracking mode.")
    if not source.is_file():
        raise FileNotFoundError(source)
    if output.suffix.lower() != ".mp4" or source.resolve() == output.resolve():
        raise ValueError("Choose an MP4 output different from the source video.")
    output.parent.mkdir(parents=True, exist_ok=True)
    capture = cv2.VideoCapture(str(source))
    writer = None
    count = 0
    try:
        if not capture.isOpened():
            raise ValueError(f"Cannot decode {source}")
        fps = capture.get(cv2.CAP_PROP_FPS)
        if not np.isfinite(fps) or fps <= 0:
            raise ValueError("Cannot determine the source frame rate.")
        with TemporaryDirectory(prefix="lane-render-", dir=output.parent) as temp:
            rendered = Path(temp) / "comparison.mp4"
            try:
                while (read := capture.read())[0]:
                    result = compare_frame(compare, read[1])
                    if writer is None:
                        width, height = result.baseline.shape[1::-1]
                        size = (width, height + height % 2)
                        writer = cv2.VideoWriter(str(rendered), cv2.VideoWriter_fourcc(*"mp4v"),
                                                 fps, (2 * size[0], size[1]))
                        if not writer.isOpened():
                            raise ValueError(f"Cannot encode {output}")
                    pair = np.hstack((panel(result.baseline, size, "Baseline"),
                                      panel(result.proposed, size, "P video" if tracking else "P")))
                    writer.write(pair)
                    count += 1
                    if count % 50 == 0:
                        print(f"Rendered {count} source frames", flush=True)
                if not count:
                    raise ValueError("The input contains no decodable frames.")
            finally:
                if writer is not None:
                    writer.release()
            rendered.replace(output)
    finally:
        capture.release()
    return count, fps


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("video", type=Path)
    parser.add_argument("--package", choices=discover(SOURCE_ROOT), default="lane_curvature")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--tracking", action="store_true", help="Use the package's optional video tracker")
    args = parser.parse_args()
    cv2.setNumThreads(1)
    detector = load(discover(SOURCE_ROOT)[args.package])
    count, fps = render(args.video, args.output, detector, tracking=args.tracking)
    print(f"{args.output} | {count} frames at {fps:g} FPS | {count / fps:.2f} seconds")


if __name__ == "__main__":
    main()
