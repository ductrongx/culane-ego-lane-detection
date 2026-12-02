"""Build short test clips from the CULane example frame sequence.

The public CULane Kaggle mirror ships one long, unlabeled example ride
(``CULane/video_example/05081544_0305``, 5400 JPEG frames at 30 fps). This
script streams a contiguous run of those frames over HTTP ranges and encodes
it to MP4, without downloading the 45 GB archive.

Usage (from the repository root)::

    .venv/bin/python scripts/fetch_lane_videos.py
"""

from __future__ import annotations

import argparse
import ssl
import subprocess
import sys
import time
from pathlib import Path

try:  # python.org builds on macOS ship without a CA bundle
    import certifi
except ImportError:
    certifi = None
else:
    ssl._create_default_https_context = lambda: ssl.create_default_context(cafile=certifi.where())

sys.path.insert(0, str(Path(__file__).resolve().parent))

from kaggle_zip import KaggleZip  # noqa: E402
from prepare_culane import SOURCE as CULANE_ARCHIVE  # noqa: E402


SOURCE = "CULane/video_example/05081544_0305/05081544_0305-{index:06d}.jpg"
DEFAULT_FPS = 30.0


def parse_clips(specs: list[str]) -> list[tuple[str, int, int]]:
    """Parse ``NAME:START:LENGTH`` where LENGTH is seconds (``90``/``90s``) or frames (``90f``)."""
    clips = []
    for spec in specs:
        name, start, length = spec.split(":")
        if length.endswith("f"):
            count = int(length[:-1])
        else:
            count = round(float(length.rstrip("s")) * DEFAULT_FPS)
        clips.append((name, int(start), count))
    return clips


def encode(zip_file: KaggleZip, name: str, start: int, count: int, output: Path, crf: int) -> None:
    wanted = {}
    for index in range(start, start + count):
        path = SOURCE.format(index=index)
        member = zip_file.by_name.get(path)
        if member is None:
            raise SystemExit(f"Frame not found in archive: {path}")
        wanted[path] = member

    command = [
        "ffmpeg", "-nostdin", "-y", "-loglevel", "error",
        "-f", "image2pipe", "-vcodec", "mjpeg", "-framerate", str(int(DEFAULT_FPS)), "-i", "-",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", str(crf),
        "-pix_fmt", "yuv420p", "-r", str(int(DEFAULT_FPS)),
        str(output),
    ]
    output.parent.mkdir(parents=True, exist_ok=True)
    started = time.perf_counter()
    written = 0
    with subprocess.Popen(command, stdin=subprocess.PIPE) as encoder:
        for path, data in zip_file.read_many(wanted, output.stem):
            if path != SOURCE.format(index=start + written):
                raise SystemExit(f"Frames arrived out of order: {path}")
            encoder.stdin.write(data)
            written += 1
            if written % 300 == 0:
                rate = written / (time.perf_counter() - started)
                print(f"{output.name}: {written}/{count} frames ({rate:.0f} fps)", flush=True)
        encoder.stdin.close()
        if encoder.wait() != 0:
            raise SystemExit(f"ffmpeg failed for {output}")
    elapsed = time.perf_counter() - started
    print(f"{output.name}: {count} frames, {elapsed:.1f} s, {output.stat().st_size / 1e6:.1f} MB", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=Path("data/videos"))
    parser.add_argument("--clip", action="append", metavar="NAME:START:LENGTH",
                        help="Clip to build; LENGTH in seconds (90) or frames (90f); "
                             "repeatable (default: 60 and 90 frames from frame 1)")
    parser.add_argument("--crf", type=int, default=20)
    args = parser.parse_args()

    specs = args.clip or ["thang_60f:1:60f", "thang_90f:1:90f"]
    clips = parse_clips(specs)
    zip_file = KaggleZip(CULANE_ARCHIVE)
    zip_file.by_name = {member.filename: member for member in zip_file.members}
    for name, start, count in clips:
        encode(zip_file, name, start, count, args.output_dir / f"culane_{name}.mp4", args.crf)


if __name__ == "__main__":
    main()
