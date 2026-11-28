"""
Tạo trang HTML xem kết quả phân đoạn của P trên MỌI ảnh của một split.

Màu chồng lên ảnh:  xanh lá = TP (tô đúng) · đỏ = FP (tô nhầm) · xanh dương = FN (bỏ sót)
                    vàng = viền mặt nạ bóng vẽ tay (nếu có).
Ảnh sắp xếp F1 tăng dần (tệ nhất lên đầu).

Chạy:  .venv/bin/python to_human/make_gallery.py --split dev
       → mở to_human/gallery/dev/index.html
"""
import argparse
import html
from pathlib import Path

import cv2
import numpy as np

from pothole_shadow import RoadDataset
from pothole_shadow.evaluation.metrics import pixel_metrics
from pothole_shadow.proposed import texture_segment

ROOT = Path(__file__).resolve().parents[1]
THUMB_W = 480


def make_overlay(rgb: np.ndarray, pred: np.ndarray, gt: np.ndarray, lane: np.ndarray, shadow) -> np.ndarray:
    """Tô TP/FP/FN lên ảnh (pha 50%), vẽ viền mặt đường (trắng) và viền bóng (vàng)."""
    out = rgb.copy()
    colors = {(True, True): (0, 200, 0), (True, False): (230, 30, 30), (False, True): (30, 90, 255)}
    for (p, g), c in colors.items():
        m = (pred == p) & (gt == g) & lane
        out[m] = (0.5 * out[m] + 0.5 * np.array(c)).astype(np.uint8)
    for mask, c in [(lane, (255, 255, 255)), (shadow, (255, 220, 0))]:
        if mask is not None and mask.any():
            cnts, _ = cv2.findContours(mask.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            cv2.drawContours(out, cnts, -1, c, 2)
    return out


def main() -> None:
    """Chạy P trên cả split, lưu ảnh chồng màu + index.html."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", default="dev", help="dev | eval | extra")
    ap.add_argument("--illum", default="log", help="none | log | homomorphic")
    args = ap.parse_args()

    out_dir = ROOT / "to_human" / "gallery" / args.split
    out_dir.mkdir(parents=True, exist_ok=True)
    ds = RoadDataset(split=args.split, only_potholes=True, metadata_path=ROOT / "data/metadata_full.csv")
    tiles = []
    for i, s in enumerate(ds):
        rgb = cv2.cvtColor(s.image_bgr, cv2.COLOR_BGR2RGB)
        lane, gt = s.lane_mask > 0, s.pothole_mask > 0
        shadow = (s.shadow_mask > 0) if s.shadow_mask is not None else None
        pred = texture_segment(rgb, s.lane_mask, illum=args.illum, win=31)
        m = pixel_metrics(pred, s.pothole_mask, s.lane_mask)
        ov = make_overlay(rgb, pred, gt, lane, shadow)
        h = int(ov.shape[0] * THUMB_W / ov.shape[1])
        cv2.imwrite(str(out_dir / f"{s.sample_id}.jpg"), cv2.cvtColor(cv2.resize(ov, (THUMB_W, h)), cv2.COLOR_RGB2BGR),
                    [cv2.IMWRITE_JPEG_QUALITY, 80])
        tiles.append((m["f1"], m["precision"], m["recall"], s.shadow_tier or "tier_1", s.sample_id))
        if i % 50 == 0:
            print(f"{i}/{len(ds)}", flush=True)

    tiles.sort(key=lambda t: (np.nan_to_num(t[0], nan=-1.0)))
    cards = "\n".join(
        f'<figure data-tier="{tier}"><a href="{html.escape(sid)}.jpg"><img loading="lazy" src="{html.escape(sid)}.jpg" alt="{html.escape(sid)}"></a>'
        f"<figcaption><b>F1 {f1:.2f}</b> · P {p:.2f} · R {r:.2f} · {tier}<br><small>{html.escape(sid)}</small></figcaption></figure>"
        for f1, p, r, tier, sid in tiles)
    f1s = np.array([t[0] for t in tiles], float)
    page = f"""<!doctype html><html lang="vi"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Gallery P_{args.illum} — {args.split}</title><style>
body{{font:14px system-ui,sans-serif;margin:1rem;background:#111;color:#eee}}
.grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(320px,1fr));gap:10px}}
figure{{margin:0;background:#1d1d1d;padding:6px;border-radius:6px}}img{{width:100%;display:block}}
small{{color:#999}}.k span{{padding:1px 6px;border-radius:3px;margin-right:6px}}button{{margin-right:4px}}
</style></head><body>
<h1>P_{args.illum} (w=31) trên split <code>{args.split}</code>: {len(tiles)} ảnh có ổ gà</h1>
<p>F1 trung vị theo ảnh: <b>{np.nanmedian(f1s):.2f}</b> · ảnh có F1 &lt; 0.1: <b>{int(np.sum(np.nan_to_num(f1s) < 0.1))}</b>.
Sắp xếp F1 tăng dần (tệ nhất ở đầu). Bấm vào ảnh để xem lớn.</p>
<p class="k"><span style="background:#00c800">TP tô đúng</span><span style="background:#e61e1e">FP tô nhầm</span>
<span style="background:#1e5aff">FN bỏ sót</span><span style="border:2px solid #fff">viền mặt đường</span>
<span style="border:2px solid #ffdc00">viền bóng (vẽ tay)</span></p>
<p>Lọc theo tầng bóng: <button onclick="f('')">tất cả</button><button onclick="f('tier_1')">tier_1</button>
<button onclick="f('tier_2')">tier_2</button><button onclick="f('tier_3')">tier_3</button></p>
<div class="grid">{cards}</div>
<script>function f(t){{document.querySelectorAll('figure').forEach(e=>e.style.display=(!t||e.dataset.tier===t)?'':'none')}}</script>
</body></html>"""
    (out_dir / "index.html").write_text(page, encoding="utf-8")
    print("→", out_dir / "index.html")


if __name__ == "__main__":
    main()
