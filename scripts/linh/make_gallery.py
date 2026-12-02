"""Build a browsable HTML gallery for a lane manifest."""

from __future__ import annotations

import argparse
import csv
import html
import json
import os
from pathlib import Path
import shutil

import cv2
import numpy as np

ROWS = np.arange(215, 321, 5)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--title", default="Lane dataset")
    parser.add_argument("--limit", type=int, default=0)
    args = parser.parse_args()

    rows = list(csv.DictReader(args.manifest.open(encoding="utf-8-sig", newline="")))
    if args.limit:
        rows = rows[: args.limit]
    thumb_dir = args.out / "thumbs"
    if thumb_dir.exists():
        shutil.rmtree(thumb_dir)
    thumb_dir.mkdir(parents=True)
    cards = []
    for index, row in enumerate(rows):
        image_path = (args.manifest.parent / row["image"]).resolve()
        image = cv2.imread(str(image_path))
        if image is None:
            continue
        image = cv2.resize(image, (640, 360), interpolation=cv2.INTER_AREA)
        truth = np.asarray(json.loads(row["ego_x_640"]), dtype=np.float64)
        for lane, color in zip(truth, ((0, 255, 0), (0, 0, 255))):
            points = np.rint(np.column_stack((lane, ROWS))).astype(np.int32)
            cv2.polylines(image, [points], False, color, 2, cv2.LINE_AA)
        thumb = cv2.resize(image, (320, 180), interpolation=cv2.INTER_AREA)
        name = f"{index:04d}.jpg"
        cv2.imwrite(str(thumb_dir / name), thumb, [cv2.IMWRITE_JPEG_QUALITY, 85])
        link = Path(os.path.relpath(image_path, args.out.resolve())).as_posix()
        split = row.get("split", "")
        cards.append(f"""
        <a class="card" href="{html.escape(link)}" target="_blank">
          <img src="thumbs/{name}" loading="lazy" alt="{html.escape(row['source_image'])}">
          <div class="meta"><b>{html.escape(row.get('tier', ''))}</b> {html.escape(split)}<br>
          <span>{html.escape(row['source_image'])}</span></div>
        </a>""")

    args.out.mkdir(parents=True, exist_ok=True)
    page = f"""<!doctype html>
<html><head><meta charset="utf-8"><title>{html.escape(args.title)}</title>
<style>
body{{background:#10151e;color:#f4f7fb;font:14px system-ui;margin:24px}}
h1{{font-size:22px}} .count{{color:#a5b4c7;margin-bottom:18px}}
.grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(320px,1fr));gap:14px}}
.card{{background:#182230;border:1px solid #344457;border-radius:8px;overflow:hidden;text-decoration:none;color:#f4f7fb}}
.card img{{display:block;width:100%;height:auto}}
.meta{{padding:8px 10px;font-size:12px;line-height:1.35}} .meta span{{color:#a5b4c7}}
</style></head><body>
<h1>{html.escape(args.title)}</h1>
<div class="count">{len(cards)} frames · click a tile to open the original image</div>
<div class="grid">{''.join(cards)}</div>
</body></html>"""
    (args.out / "gallery.html").write_text(page, encoding="utf-8")
    print(f"wrote {args.out / 'gallery.html'} ({len(cards)} frames)")


if __name__ == "__main__":
    main()
