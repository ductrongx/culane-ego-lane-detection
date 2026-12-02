"""Render B0 and Linh-selector results for every sample in a manifest."""

from __future__ import annotations

import argparse
import html
import os
from pathlib import Path
import shutil

import cv2
import numpy as np

from lane_curvature.baselines import b0
from lane_curvature.data import load_samples
from lane_curvature.features import ROWS, observe
from lane_curvature.metrics import lane_metrics
from lane_demo.overlay import draw_lanes
from linh_.method import select


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--split", default="eval")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--title", default="Lane results")
    args = parser.parse_args()

    samples = load_samples(args.manifest, args.split)
    thumb_dir = args.out / "results"
    if thumb_dir.exists():
        shutil.rmtree(thumb_dir)
    thumb_dir.mkdir(parents=True)
    cards = []
    for index, sample in enumerate(samples):
        image = sample.read_image()
        observations = observe(image)
        baseline = b0(observations)
        prediction, _, _, _ = select(observations, image)
        base_image = draw_lanes(image, ROWS, baseline, (74, 175, 255))
        selected_image = draw_lanes(image, ROWS, prediction, (162, 231, 77))
        base_acc = lane_metrics(sample.truth, baseline)["acc5"]
        selected_acc = lane_metrics(sample.truth, prediction)["acc5"]
        cv2.putText(base_image, f"B0 {base_acc:.3f}", (10, 24), cv2.FONT_HERSHEY_SIMPLEX,
                    .7, (255, 255, 255), 2, cv2.LINE_AA)
        cv2.putText(selected_image, f"Linh {selected_acc:.3f}", (10, 24), cv2.FONT_HERSHEY_SIMPLEX,
                    .7, (255, 255, 255), 2, cv2.LINE_AA)
        stacked = np.vstack((base_image, selected_image))
        thumb = cv2.resize(stacked, (320, 360), interpolation=cv2.INTER_AREA)
        name = f"{index:04d}.jpg"
        cv2.imwrite(str(thumb_dir / name), thumb, [cv2.IMWRITE_JPEG_QUALITY, 85])
        cards.append(f"""
        <a class="card" href="{html.escape(Path(os.path.relpath(sample.image.resolve(), args.out.resolve())).as_posix())}" target="_blank">
          <img src="results/{name}" loading="lazy" alt="{html.escape(sample.source)}">
          <div class="meta"><b>{html.escape(sample.tier)}</b><br>
          <span>{html.escape(sample.source)}</span></div>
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
<div class="count">{len(cards)} frames · top: B0, bottom: Linh selector</div>
<div class="grid">{''.join(cards)}</div>
</body></html>"""
    (args.out / "gallery_results.html").write_text(page, encoding="utf-8")
    print(f"wrote {args.out / 'gallery_results.html'} ({len(cards)} frames)")


if __name__ == "__main__":
    main()
