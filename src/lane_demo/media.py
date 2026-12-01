"""Decode and compare media on a worker, keeping the most recent frame pair."""

from dataclasses import dataclass
from pathlib import Path
from threading import Condition, Lock, Thread
from time import monotonic

import cv2
import numpy as np

from .plugins import Comparison, Detector, load


@dataclass(frozen=True)
class Preview:
    comparison: Comparison
    labels: tuple[str, str]
    frame_number: int = 0
    total_frames: int = 0
    time_seconds: float = 0.0
    processing_ms: float = 0.0
    supports_tracking: bool = False
    tracking_enabled: bool = False


class MediaJob:
    def __init__(self, path: Path, mode: str, module: str, worker_lock: Lock, *, tracking=False):
        self.path, self.mode, self.module = path, mode, module
        self.worker_lock = worker_lock
        self.tracking = tracking
        self.condition = Condition()
        self.paused_at = None
        self.started_at = 0.0
        self.cancelled = False
        self.preview = None
        self.finished = False
        self.error = ""

    def start(self):
        Thread(target=self._run, daemon=True, name="lane-demo-media").start()

    def cancel(self):
        with self.condition:
            self.cancelled = True
            self.condition.notify_all()

    def pause(self, paused: bool):
        with self.condition:
            if paused and self.paused_at is None:
                self.paused_at = monotonic()
            elif not paused and self.paused_at is not None:
                self.started_at += monotonic() - self.paused_at
                self.paused_at = None
            self.condition.notify_all()

    def update(self):
        with self.condition:
            preview = self.preview
            self.preview = None
            return preview, self.finished, self.error

    def _run(self):
        error = ""
        try:
            # A switch of media or package waits for any in-flight compare.
            with self.worker_lock:
                if self.cancelled:
                    return
                detector = load(self.module)
                if self.mode == "video":
                    self._video(detector)
                else:
                    contents = np.fromfile(self.path, dtype=np.uint8)
                    image = cv2.imdecode(contents, cv2.IMREAD_COLOR) if contents.size else None
                    if image is None:
                        raise ValueError("Không đọc được ảnh. Hãy kiểm tra tệp hoặc chọn ảnh khác.")
                    self._publish(detector, image)
        except Exception as exc:
            error = str(exc) or type(exc).__name__
        finally:
            with self.condition:
                self.finished = True
                self.error = error

    def _publish(self, detector: Detector, frame, number=0, total=0, at=0.0):
        started = monotonic()
        supports_tracking = self.mode == "video" and detector.compare_video is not None
        tracking_enabled = supports_tracking and self.tracking
        compare = detector.compare_video if tracking_enabled else detector.compare
        result = compare(frame)
        if not isinstance(result, Comparison):
            raise TypeError("compare(frame) phải trả về một Comparison.")
        for output in (result.baseline, result.proposed):
            if (not isinstance(output, np.ndarray) or output.dtype != np.uint8
                    or output.ndim != 3 or output.shape[2] != 3 or not output.size):
                raise ValueError("Ảnh kết quả của package phải là mảng BGR uint8 có 3 kênh.")
        label = (detector.video_proposed_label if tracking_enabled else None) or detector.proposed_label
        preview = Preview(result, (detector.baseline_label, label), number,
                          total, at, (monotonic() - started) * 1000, supports_tracking, tracking_enabled)
        with self.condition:
            if not self.cancelled:
                self.preview = preview

    def _wait_for_frame(self, position):
        with self.condition:
            while not self.cancelled:
                if self.paused_at is not None:
                    self.condition.wait()
                    continue
                elapsed = monotonic() - self.started_at
                if elapsed >= position:
                    return elapsed
                self.condition.wait(position - elapsed)
        return None

    def _video(self, detector):
        capture = cv2.VideoCapture(str(self.path))
        try:
            if not capture.isOpened():
                raise ValueError("Không mở được video. Hãy thử tệp MP4, AVI, MOV hoặc MKV dùng codec được hỗ trợ.")
            fps = capture.get(cv2.CAP_PROP_FPS)
            if not np.isfinite(fps) or fps <= 0:
                fps = 25.0
            reported_count = capture.get(cv2.CAP_PROP_FRAME_COUNT)
            total = max(0, int(reported_count)) if np.isfinite(reported_count) else 0
            limit = detector.video_fps_limit
            interval = 1 / limit if limit is not None and limit < fps else 0.
            self.started_at = monotonic()
            index = 0
            position = 0.
            while (elapsed := self._wait_for_frame(position)) is not None:
                # A capped package samples the current source frame at each
                # display interval. Other packages only skip when behind.
                skip = 0
                if index:
                    behind = int(elapsed * fps) - index
                    skip = max(0, behind) if interval else min(8, max(0, behind - 1))
                if total:
                    skip = min(skip, max(0, total - index - 1))
                for _ in range(skip):
                    if self.cancelled or not capture.grab():
                        return
                    index += 1
                ok, frame = capture.read()
                if not ok:
                    if not index:
                        raise ValueError("Video không có khung hình giải mã được.")
                    break
                self._publish(detector, frame, index + 1, total, index / fps)
                index += 1
                position = index / fps
                if interval:
                    position = max(position, monotonic() - self.started_at + interval)
        finally:
            capture.release()
