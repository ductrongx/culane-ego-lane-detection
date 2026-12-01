"""Launch the desktop viewer."""

import argparse
from pathlib import Path
import sys
import tkinter as tk

import cv2

from .app import App


def main(default_source_root: Path | None = None):
    parser = argparse.ArgumentParser(description="Compare lane detections on local images and videos.")
    parser.add_argument("--src", type=Path, default=default_source_root or Path.cwd() / "src",
                        help="Directory containing packages with demo_plugin.py")
    media = parser.add_mutually_exclusive_group()
    media.add_argument("--image", type=Path, help="Compare this image immediately")
    media.add_argument("--video", type=Path, help="Play and compare this video immediately")
    parser.add_argument("--tracking", action="store_true", help="Enable temporal tracking for the startup video")
    args = parser.parse_args()
    if args.tracking and not args.video:
        parser.error("--tracking requires --video")
    source_root = args.src.resolve()
    if source_root.is_dir():
        sys.path.insert(0, str(source_root))
    cv2.setNumThreads(1)
    root = tk.Tk()
    app = App(root, source_root)
    if args.image:
        app.start(args.image, "image")
    elif args.video:
        app.video_tracking.set(args.tracking)
        app.start(args.video, "video")
    root.mainloop()


if __name__ == "__main__":
    main()
