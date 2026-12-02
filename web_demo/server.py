"""Serve the browser demo for B0 versus P.

Run from the repository root:

    .venv/bin/python web_demo/server.py

The server uses only the Python standard library plus the project's existing
OpenCV/numpy dependencies. Simulated-video panels are pre-rendered by
``scripts/make_web_demo_assets.py``; real images are processed on demand.
"""

import argparse
import base64
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import mimetypes
from pathlib import Path
import re
import sys
from threading import Lock
from urllib.parse import parse_qs, unquote, urlparse
from uuid import uuid4

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
WEB = Path(__file__).resolve().parent
ASSETS = WEB / "assets"
sys.path.insert(0, str(ROOT / "src"))

from lane_curvature import PConfig, ROWS, b0, observe, proposed  # noqa: E402
from lane_curvature.features import SIZE, resize_image  # noqa: E402
from lane_demo.overlay import draw_lanes_extended  # noqa: E402


BASELINE_COLOR = (74, 175, 255)   # BGR: orange
PROPOSED_COLOR = (162, 231, 77)   # BGR: green
IMAGE_LIMIT = 36
DATA_ROOT = ROOT / "data"
TU_ROOT = DATA_ROOT / "hao_lane_detection" / "tusimple"
IMAGE_ROOT = TU_ROOT / "clips"
LOCKED_PARAMS = ROOT / "result" / "e2" / "selected_params.json"
LIBRARY_FILE = WEB / "library.json"
UPLOAD_DIR = WEB / "uploads"
UPLOAD_INDEX = UPLOAD_DIR / "index.json"
MAX_UPLOAD = 25 * 1024 * 1024
UPLOAD_LOCK = Lock()
UPLOAD_DIR.mkdir(exist_ok=True)


def load_p_config():
    if LOCKED_PARAMS.is_file():
        try:
            payload = json.loads(LOCKED_PARAMS.read_text(encoding="utf-8"))
            return PConfig(**payload["parameters"])
        except (OSError, ValueError, KeyError, TypeError):
            pass
    return PConfig()


P_CONFIG = load_p_config()


def load_library(path, root, key):
    if not path.is_file():
        return []
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
        items = []
        for entry in payload.get("images", []):
            relative = entry.get(key)
            if not relative:
                continue
            image_path = root / relative
            if image_path.is_file():
                items.append({**entry, "path": image_path})
        return items
    except (OSError, ValueError, KeyError, TypeError):
        return []


def sample_images(limit=IMAGE_LIMIT):
    paths = sorted(IMAGE_ROOT.glob("*/*/20.jpg"))
    if not paths:
        return []
    step = max(1, len(paths) // limit)
    selected = paths[::step][:limit]
    return [{"id": f"s{index:02d}",
             "name": path.parent.name,
             "clip": f"{path.parent.parent.name}/{path.parent.name}",
             "source": "tusimple",
             "path": path}
            for index, path in enumerate(selected)]


def load_uploads():
    if not UPLOAD_INDEX.is_file():
        return []
    try:
        entries = json.loads(UPLOAD_INDEX.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    items = []
    for entry in entries if isinstance(entries, list) else []:
        filename = entry.get("filename") if isinstance(entry, dict) else None
        path = (UPLOAD_DIR / filename).resolve() if filename else None
        if path is not None and path.is_file() and UPLOAD_DIR.resolve() in path.parents:
            items.append({**entry, "source": "upload", "path": path})
    return items


def save_uploads():
    entries = [{key: item[key] for key in ("id", "name", "clip", "filename", "added_at", "source")}
               for item in IMAGES if item.get("source") == "upload"]
    temporary = UPLOAD_INDEX.with_suffix(".tmp")
    temporary.write_text(json.dumps(entries, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(UPLOAD_INDEX)


def public_item(item):
    return {key: value for key, value in item.items() if key != "path"}


UPLOADED_IMAGES = load_uploads()
CULANE_IMAGES = load_library(WEB / "culane_library.json", DATA_ROOT, "image")
TU_SIMPLE_IMAGES = load_library(LIBRARY_FILE, TU_ROOT, "rel") or sample_images()
IMAGES = UPLOADED_IMAGES + CULANE_IMAGES + TU_SIMPLE_IMAGES
IMAGE_BY_ID = {item["id"]: item for item in IMAGES}
REPORT_FILE = WEB / "report.json"
REPORT_LOCK = Lock()


def library_default():
    defaults = set()
    for path, images in ((LIBRARY_FILE, TU_SIMPLE_IMAGES),
                         (WEB / "culane_library.json", CULANE_IMAGES)):
        if not path.is_file():
            defaults.update(item["id"] for item in images)
            continue
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
            enabled = payload.get("default_enabled")
        except (OSError, ValueError):
            enabled = None
        if isinstance(enabled, list):
            defaults.update(str(identifier) for identifier in enabled if str(identifier) in IMAGE_BY_ID)
        else:
            defaults.update(item["id"] for item in images)
    return defaults


DEFAULT_ENABLED = {item["id"] for item in UPLOADED_IMAGES} | library_default()


def load_enabled():
    if not REPORT_FILE.is_file():
        return set(DEFAULT_ENABLED)
    try:
        payload = json.loads(REPORT_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return set(DEFAULT_ENABLED)
    enabled = payload.get("enabled") if isinstance(payload, dict) else None
    if not isinstance(enabled, list):
        return set(DEFAULT_ENABLED)
    return {str(identifier) for identifier in enabled if str(identifier) in IMAGE_BY_ID}


def save_report():
    temporary = REPORT_FILE.with_suffix(".tmp")
    temporary.write_text(json.dumps({"enabled": sorted(ENABLED_IDS)}, ensure_ascii=False, indent=2) + "\n",
                         encoding="utf-8")
    temporary.replace(REPORT_FILE)


ENABLED_IDS = load_enabled()
VIDEOS = [
    {"id": "cua_cong_mo_phong",
     "label": "Cua cong mo phong",
     "detail": "Clip 150 khung, do cong thay doi 8 +/- 13 px",
     "baseline": "/assets/cua_cong_mo_phong_b0.mp4",
     "proposed": "/assets/cua_cong_mo_phong_p.mp4"},
]

CACHE = {}
CACHE_LOCK = Lock()
PREVIEW_CACHE = {}
PREVIEW_LOCK = Lock()


def png_data_url(image):
    ok, encoded = cv2.imencode(".png", image)
    if not ok:
        raise ValueError("Cannot encode comparison image")
    return "data:image/png;base64," + base64.b64encode(encoded.tobytes()).decode("ascii")


def prepare_frame(frame, item=None):
    image = resize_image(frame)
    transform = item.get("row_transform") if item else None
    if transform is not None:
        scale, offset = transform
        matrix = np.array([[1.0, 0.0, 0.0], [0.0, float(scale), float(offset)]])
        image = cv2.warpAffine(image, matrix, SIZE, borderMode=cv2.BORDER_REPLICATE)
    return image


def build_payload(frame, item):
    image = prepare_frame(frame, item)
    observed = observe(image)
    baseline = draw_lanes_extended(image, ROWS, b0(observed), BASELINE_COLOR, 1)
    proposal = draw_lanes_extended(image, ROWS, proposed(observed, config=P_CONFIG).x, PROPOSED_COLOR, 2)
    return {"id": item["id"], "name": item["name"], "clip": item["clip"],
            "source": item.get("source", "builtin"),
            "width": baseline.shape[1], "height": baseline.shape[0],
            "baseline": png_data_url(baseline), "proposed": png_data_url(proposal)}


def compare_image(item):
    with CACHE_LOCK:
        cached = CACHE.get(item["id"])
    if cached is not None:
        return cached
    frame = cv2.imread(str(item["path"]))
    if frame is None:
        raise ValueError(f"Cannot read {item['path'].name}")
    payload = build_payload(frame, item)
    with CACHE_LOCK:
        CACHE[item["id"]] = payload
    return payload


def thumbnail(item):
    frame = cv2.imread(str(item["path"]))
    if frame is None:
        raise ValueError(f"Cannot read {item['path'].name}")
    image = cv2.resize(prepare_frame(frame, item), (320, 180), interpolation=cv2.INTER_AREA)
    ok, encoded = cv2.imencode(".jpg", image, [int(cv2.IMWRITE_JPEG_QUALITY), 82])
    if not ok:
        raise ValueError("Cannot encode thumbnail")
    return encoded.tobytes()


def preview_pair(item):
    with PREVIEW_LOCK:
        cached = PREVIEW_CACHE.get(item["id"])
    if cached is not None:
        return cached
    frame = cv2.imread(str(item["path"]))
    if frame is None:
        raise ValueError(f"Cannot read {item['path'].name}")
    image = prepare_frame(frame, item)
    observed = observe(image)
    baseline = draw_lanes_extended(image, ROWS, b0(observed), BASELINE_COLOR, 1)
    proposal = draw_lanes_extended(image, ROWS, proposed(observed, config=P_CONFIG).x, PROPOSED_COLOR, 2)
    baseline = cv2.resize(baseline, (400, 225), interpolation=cv2.INTER_AREA)
    proposal = cv2.resize(proposal, (400, 225), interpolation=cv2.INTER_AREA)
    ok, encoded = cv2.imencode(".jpg", np.hstack((baseline, proposal)),
                               [int(cv2.IMWRITE_JPEG_QUALITY), 82])
    if not ok:
        raise ValueError("Cannot encode comparison preview")
    payload = encoded.tobytes()
    with PREVIEW_LOCK:
        PREVIEW_CACHE[item["id"]] = payload
    return payload


def save_upload(data, filename):
    safe_name = re.sub(r"[^A-Za-z0-9._-]+", "_", Path(filename).name)[:80].strip("._") or "image"
    suffix = Path(safe_name).suffix.lower()
    if suffix not in {".jpg", ".jpeg", ".png", ".webp"}:
        suffix = ".png"
        safe_name = f"{safe_name}.png"
    identifier = f"u{uuid4().hex[:10]}"
    stored = f"{identifier}_{safe_name}"
    path = UPLOAD_DIR / stored
    path.write_bytes(data)
    item = {"id": identifier,
            "name": Path(filename).name[:80] or "Ảnh tải lên",
            "clip": "Tải lên",
            "filename": stored,
            "added_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "source": "upload",
            "path": path}
    with UPLOAD_LOCK:
        IMAGES.insert(0, item)
        IMAGE_BY_ID[identifier] = item
        save_uploads()
    with REPORT_LOCK:
        ENABLED_IDS.add(identifier)
        save_report()
    return item


class Handler(BaseHTTPRequestHandler):
    server_version = "LaneDemo/1.0"

    def _send(self, status, body, content_type):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, payload, status=200):
        self._send(status, json.dumps(payload, ensure_ascii=False).encode("utf-8"),
                   "application/json; charset=utf-8")

    def _file(self, path):
        if not path.is_file():
            self._json({"error": "not found"}, 404)
            return
        content_type = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        self._send(200, path.read_bytes(), content_type)

    def do_GET(self):
        parsed = urlparse(self.path)
        route = parsed.path
        if route in ("/", "/index.html"):
            self._file(WEB / "index.html")
            return
        if route in ("/styles.css", "/app.js"):
            self._file(WEB / route.lstrip("/"))
            return
        if route.startswith("/assets/"):
            candidate = (ASSETS / route.removeprefix("/assets/")).resolve()
            if ASSETS.resolve() not in candidate.parents:
                self._json({"error": "invalid asset"}, 400)
                return
            self._file(candidate)
            return
        if route == "/api/demo":
            self._json({"videos": [dict(video) for video in VIDEOS],
                        "images": [public_item(item) for item in IMAGES if item["id"] in ENABLED_IDS]})
            return
        if route == "/api/report":
            self._json({"images": [{**public_item(item),
                                    "enabled": item["id"] in ENABLED_IDS} for item in IMAGES],
                        "enabled": len(ENABLED_IDS),
                        "total": len(IMAGES)})
            return
        if route == "/api/preview":
            image_id = parse_qs(parsed.query).get("id", [""])[0]
            item = IMAGE_BY_ID.get(image_id)
            if item is None:
                self._json({"error": "unknown image"}, 404)
                return
            try:
                self._send(200, preview_pair(item), "image/jpeg")
            except Exception as error:  # noqa: BLE001
                self._json({"error": str(error)}, 500)
            return
        if route == "/api/thumbnail":
            image_id = parse_qs(parsed.query).get("id", [""])[0]
            item = IMAGE_BY_ID.get(image_id)
            if item is None:
                self._json({"error": "unknown image"}, 404)
                return
            try:
                self._send(200, thumbnail(item), "image/jpeg")
            except Exception as error:  # noqa: BLE001
                self._json({"error": str(error)}, 500)
            return
        if route == "/api/compare":
            image_id = parse_qs(parsed.query).get("id", [""])[0]
            item = IMAGE_BY_ID.get(image_id)
            if item is None:
                self._json({"error": "unknown image"}, 404)
                return
            try:
                self._json(compare_image(item))
            except Exception as error:  # noqa: BLE001 - report a useful message to the page
                self._json({"error": str(error)}, 500)
            return
        if route == "/health":
            self._json({"ok": True, "images": len(IMAGES), "videos": len(VIDEOS)})
            return
        self._json({"error": "not found"}, 404)

    def do_POST(self):
        parsed = urlparse(self.path)
        route = parsed.path
        if route not in ("/api/compare-upload", "/api/keep", "/api/report"):
            self._json({"error": "not found"}, 404)
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            self._json({"error": "invalid content length"}, 400)
            return
        if length <= 0:
            self._json({"error": "empty upload"}, 400)
            return
        if route == "/api/report":
            if length > 1024 * 1024:
                self._json({"error": "report payload is too large"}, 413)
                return
            try:
                payload = json.loads(self.rfile.read(length))
                enabled = payload.get("enabled")
                if not isinstance(enabled, list):
                    raise ValueError("enabled must be a list")
            except (ValueError, json.JSONDecodeError):
                self._json({"error": "invalid report payload"}, 400)
                return
            selected = {str(identifier) for identifier in enabled if str(identifier) in IMAGE_BY_ID}
            with REPORT_LOCK:
                ENABLED_IDS.clear()
                ENABLED_IDS.update(selected)
                save_report()
            self._json({"enabled": len(selected), "total": len(IMAGES)})
            return
        if length > MAX_UPLOAD:
            self._json({"error": "image is larger than 25 MB"}, 413)
            return
        data = self.rfile.read(length)
        frame = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
        if frame is None:
            self._json({"error": "cannot decode image"}, 400)
            return
        filename = unquote(parse_qs(parsed.query).get("name", ["image"])[0])[:160]
        if route == "/api/compare-upload":
            try:
                payload = build_payload(frame, {"id": "pending", "name": Path(filename).name or "Ảnh tải lên",
                                                "clip": "Tải lên", "source": "upload"})
                payload["pending"] = True
                self._json(payload)
            except Exception as error:  # noqa: BLE001 - report a useful message to the page
                self._json({"error": str(error)}, 500)
            return
        try:
            item = save_upload(data, filename)
            self._json({"item": public_item(item)}, 201)
        except Exception as error:  # noqa: BLE001 - report a useful message to the page
            self._json({"error": str(error)}, 500)

    def log_message(self, format, *args):  # noqa: A002
        print(f"{self.address_string()} - {format % args}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    if not IMAGES:
        print(f"warning: no real images under {IMAGE_ROOT}")
    server = ThreadingHTTPServer((args.host, args.port), Handler)
    print(f"Lane demo: http://{args.host}:{args.port}  "
          f"({len(ENABLED_IDS)}/{len(IMAGES)} images enabled)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
