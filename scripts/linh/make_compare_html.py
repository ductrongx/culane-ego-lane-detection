"""Render an interactive B0-vs-Linh HTML grid with configurable columns/rows."""

from __future__ import annotations

import argparse
import json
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

TIER_ORDER = {"near_straight": 0, "mild_curve": 1, "clear_curve": 2}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", type=Path, default=Path("datasets_2.1/culane_clean/manifest.csv"))
    parser.add_argument("--split", default="eval")
    parser.add_argument("--out", type=Path, default=Path("datasets_2.1/culane_clean"))
    parser.add_argument("--width", type=int, default=480)
    args = parser.parse_args()

    samples = load_samples(args.manifest, args.split)
    samples.sort(key=lambda sample: (TIER_ORDER.get(sample.tier, 99), sample.clip, sample.source))
    image_dir = args.out / "compare"
    if image_dir.exists():
        shutil.rmtree(image_dir)
    image_dir.mkdir(parents=True)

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
        cv2.putText(base_image, f"B0  acc5={base_acc:.3f}", (10, 26), cv2.FONT_HERSHEY_SIMPLEX,
                    .7, (255, 255, 255), 2, cv2.LINE_AA)
        cv2.putText(selected_image, f"Linh  acc5={selected_acc:.3f}", (10, 26), cv2.FONT_HERSHEY_SIMPLEX,
                    .7, (255, 255, 255), 2, cv2.LINE_AA)
        stacked = np.vstack((base_image, selected_image))
        height = round(stacked.shape[0] * args.width / stacked.shape[1])
        thumb = cv2.resize(stacked, (args.width, height), interpolation=cv2.INTER_AREA)
        name = f"{index:04d}.jpg"
        cv2.imwrite(str(image_dir / name), thumb, [cv2.IMWRITE_JPEG_QUALITY, 86])
        cards.append({
            "src": f"compare/{name}",
            "tier": sample.tier,
            "source": sample.source,
            "acc_b": round(float(base_acc), 4),
            "acc_l": round(float(selected_acc), 4),
        })
        if (index + 1) % 50 == 0:
            print(f"{index + 1}/{len(samples)}", flush=True)

    data = json.dumps(cards, ensure_ascii=False)
    page = f"""<!doctype html>
<html lang="vi"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>B0 vs Linh · {len(cards)} frames</title>
<style>
:root{{--cols:4;--gap:10px;--bg:#0d1219;--card:#182230;--border:#344457;--text:#f4f7fb;--muted:#a5b4c7;--accent:#70e2a9}}
*{{box-sizing:border-box}}
body{{margin:0;background:var(--bg);color:var(--text);font:14px system-ui,-apple-system,Segoe UI,sans-serif}}
header{{position:sticky;top:0;z-index:10;background:rgba(13,18,25,.96);border-bottom:1px solid var(--border);padding:14px 18px}}
h1{{font-size:20px;margin:0 0 10px}} .sub{{color:var(--muted);font-size:13px}}
.controls{{display:flex;flex-wrap:wrap;gap:12px;align-items:end;margin-top:10px}}
label{{display:flex;flex-direction:column;gap:4px;font-size:12px;color:var(--muted)}}
input,select,button{{background:#101822;color:var(--text);border:1px solid var(--border);border-radius:6px;padding:7px 9px;font:inherit}}
input[type=number]{{width:76px}} button{{cursor:pointer}} button:hover{{border-color:var(--accent)}}
button:disabled{{opacity:.4;cursor:default}}
main{{padding:16px 18px 40px}}
#grid{{display:grid;grid-template-columns:repeat(var(--cols),minmax(0,1fr));gap:var(--gap)}}
.card{{background:var(--card);border:1px solid var(--border);border-radius:8px;overflow:hidden;cursor:zoom-in}}
.card img{{display:block;width:100%;height:auto}}
.meta{{padding:7px 9px;font-size:11px;line-height:1.35;color:var(--muted);word-break:break-all}}
.meta b{{color:var(--text)}}
dialog{{border:0;padding:0;background:#0b1119;max-width:96vw;max-height:96vh}}
dialog img{{display:block;max-width:96vw;max-height:92vh}}
dialog::backdrop{{background:rgba(0,0,0,.8)}}
</style></head><body>
<header>
  <h1>B0 vs Linh selector · {len(cards)} frame EVAL clean</h1>
  <div class="sub">Trên mỗi tile: B0 ở trên, Linh ở dưới. Click để xem lớn.</div>
  <div class="controls">
    <label>Ngang (cột)<input id="cols" type="number" min="1" max="12" value="4"></label>
    <label>Dọc (hàng)<input id="rows" type="number" min="1" max="20" value="3"></label>
    <label>Tầng<select id="tier"><option value="all">Tất cả</option><option>near_straight</option><option>mild_curve</option><option>clear_curve</option></select></label>
    <button id="prev">← Trang trước</button>
    <button id="next">Trang sau →</button>
    <span id="status" class="sub"></span>
  </div>
</header>
<main><div id="grid"></div></main>
<dialog id="lightbox"><img id="lightbox-img" alt=""></dialog>
<script>
const DATA = {data};
const grid = document.getElementById('grid');
const colsInput = document.getElementById('cols');
const rowsInput = document.getElementById('rows');
const tierSelect = document.getElementById('tier');
const status = document.getElementById('status');
const prev = document.getElementById('prev');
const next = document.getElementById('next');
const lightbox = document.getElementById('lightbox');
const lightboxImg = document.getElementById('lightbox-img');
let pageNum = 0;

function clamp(value, lo, hi) {{ return Math.min(hi, Math.max(lo, Number(value) || lo)); }}
function filtered() {{ return tierSelect.value === 'all' ? DATA : DATA.filter(item => item.tier === tierSelect.value); }}
function render() {{
  const cols = clamp(colsInput.value, 1, 12);
  const rows = clamp(rowsInput.value, 1, 20);
  colsInput.value = cols; rowsInput.value = rows;
  const perPage = cols * rows;
  const items = filtered();
  const pages = Math.max(1, Math.ceil(items.length / perPage));
  pageNum = Math.min(pageNum, pages - 1);
  grid.style.setProperty('--cols', cols);
  const slice = items.slice(pageNum * perPage, (pageNum + 1) * perPage);
  grid.innerHTML = slice.map(item => `
    <div class="card" data-src="${{item.src}}">
      <img src="${{item.src}}" loading="lazy" alt="${{item.source}}">
      <div class="meta"><b>${{item.tier}}</b><br>${{item.source}}<br>
      B0 ${{item.acc_b.toFixed(3)}} · Linh ${{item.acc_l.toFixed(3)}}</div>
    </div>`).join('');
  status.textContent = `${{items.length}} frame · trang ${{pageNum + 1}}/${{pages}} · ${{cols}} ngang × ${{rows}} dọc`;
  prev.disabled = pageNum === 0;
  next.disabled = pageNum >= pages - 1;
}}
for (const el of [colsInput, rowsInput, tierSelect]) {{
  el.addEventListener('input', () => {{ pageNum = 0; render(); }});
  el.addEventListener('change', () => {{ pageNum = 0; render(); }});
}}
prev.addEventListener('click', () => {{ pageNum--; render(); }});
next.addEventListener('click', () => {{ pageNum++; render(); }});
grid.addEventListener('click', event => {{
  const card = event.target.closest('.card');
  if (!card) return;
  lightboxImg.src = card.dataset.src;
  lightbox.showModal();
}});
lightbox.addEventListener('click', () => lightbox.close());
render();
</script>
</body></html>"""
    (args.out / "compare.html").write_text(page, encoding="utf-8")
    print(f"wrote {args.out / 'compare.html'} ({len(cards)} frames)")


if __name__ == "__main__":
    main()
