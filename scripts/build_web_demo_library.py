"""Rank real CULane EVAL frames by B0/P quality for the browser demo.

Scores frames from ``data/manifest.csv`` (``eval`` split) using the locked DEV
configuration in ``result/e2/selected_params.json``, keeps the strongest
candidates, and writes ``web_demo/library.json``. The web server enables only
the best curved subset by default; the Report page can enable the rest.
"""

import json
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
DATA_ROOT = ROOT / "data"
MANIFEST = DATA_ROOT / "manifest.csv"
LOCKED_PARAMS = ROOT / "result" / "e2" / "selected_params.json"
OUTPUT = ROOT / "web_demo" / "library.json"
sys.path.insert(0, str(ROOT / "src"))

from lane_curvature import PConfig, ROWS, b0, observe, proposed  # noqa: E402
from lane_curvature.data import load_samples  # noqa: E402
from lane_curvature.metrics import lane_metrics  # noqa: E402

DISPLAY_ROWS = np.arange(160, 356, 5)
LIBRARY_SIZE = 60
DEFAULT_SIZE = 18
MIN_P_ACC = 0.40
MIN_DEFAULT_ACC = 0.50


def load_p_config():
    if LOCKED_PARAMS.is_file():
        payload = json.loads(LOCKED_PARAMS.read_text(encoding="utf-8"))
        return PConfig(**payload["parameters"])
    return PConfig()


def extended_divergence(baseline, proposal):
    """Largest B0/P x-difference over the longer display range."""
    largest = 0.0
    for left, right in zip(baseline, proposal):
        fits = []
        for lane, degree in ((left, 1), (right, 2)):
            valid = np.isfinite(lane)
            if valid.sum() < degree + 1:
                return 0.0
            fits.append(np.polyfit(ROWS[valid], lane[valid], degree))
        difference = np.abs(np.polyval(fits[1], DISPLAY_ROWS) - np.polyval(fits[0], DISPLAY_ROWS))
        largest = max(largest, float(np.nanmax(difference)))
    return largest


def evaluate(samples, config):
    records = []
    for sample in samples:
        image = sample.read_image()
        observed = observe(image)
        baseline = b0(observed)
        proposal = proposed(observed, config=config).x
        if not np.isfinite(proposal).all():
            continue
        width = proposal[1] - proposal[0]
        if not (np.percentile(width, 10) > 60 and np.percentile(width, 90) < 600):
            continue
        if not (proposal[1] > proposal[0]).all():
            continue
        base_metrics = lane_metrics(sample.truth, baseline)
        prop_metrics = lane_metrics(sample.truth, proposal)
        if prop_metrics["acc5"] < MIN_P_ACC:
            continue
        rel = sample.image.relative_to(DATA_ROOT).as_posix()
        records.append({
            "rel": rel,
            "name": sample.image.stem,
            "clip": f"{sample.tier} · {sample.clip}",
            "tier": sample.tier,
            "sagitta_px": round(sample.sagitta, 2),
            "row_transform": list(sample.row_transform) if sample.row_transform is not None else None,
            "source": "culane",
            "metrics": {
                "acc5_b0": round(base_metrics["acc5"], 4),
                "acc5_p": round(prop_metrics["acc5"], 4),
                "mae_p": round(prop_metrics["mae_cap50"], 2),
                "delta": round(prop_metrics["acc5"] - base_metrics["acc5"], 4),
                "curvature_px": round(extended_divergence(baseline, proposal), 1),
            },
        })
    return records


def rank(records):
    def score(record):
        metrics = record["metrics"]
        tier_bonus = 0.08 if record["tier"] == "clear_curve" else 0.03 if record["tier"] == "mild_curve" else 0.0
        total = (metrics["acc5_p"]
                 + 0.20 * (metrics["acc5_p"] - metrics["acc5_b0"])
                 + tier_bonus
                 + 0.002 * min(metrics["curvature_px"], 120.0))
        return (total, metrics["acc5_p"], metrics["acc5_p"] >= metrics["acc5_b0"])

    return sorted(records, key=score, reverse=True)


def main():
    if not MANIFEST.is_file():
        raise FileNotFoundError(f"Missing CULane manifest: {MANIFEST}")
    config = load_p_config()
    samples = load_samples(MANIFEST, "eval")
    records = rank(evaluate(samples, config))[:LIBRARY_SIZE]
    for index, record in enumerate(records):
        record["id"] = f"c{index:02d}"
    curved = [record["id"] for record in records
              if record["tier"] in ("clear_curve", "mild_curve")
              and record["metrics"]["acc5_p"] >= record["metrics"]["acc5_b0"]
              and record["metrics"]["acc5_p"] >= MIN_DEFAULT_ACC
              and record["metrics"]["curvature_px"] >= 12.0]
    default = curved[:DEFAULT_SIZE]
    for record in records:
        if len(default) >= DEFAULT_SIZE:
            break
        metrics = record["metrics"]
        if (record["id"] not in default
                and metrics["acc5_p"] >= metrics["acc5_b0"]
                and metrics["acc5_p"] >= MIN_DEFAULT_ACC):
            default.append(record["id"])
    payload = {
        "generated_from": "CULane EVAL (data/manifest.csv) mapped to rows 215-320 with locked DEV PConfig",
        "default_enabled": default,
        "images": records,
    }
    OUTPUT.parent.mkdir(exist_ok=True)
    OUTPUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {OUTPUT} | {len(records)} images | {len(default)} enabled by default")
    for record in records[:10]:
        metrics = record["metrics"]
        print(f"{record['id']} [{record['tier']}] P {metrics['acc5_p']:.3f} B {metrics['acc5_b0']:.3f} "
              f"delta {metrics['delta']:+.3f} {record['rel']}")


if __name__ == "__main__":
    main()
