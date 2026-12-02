"""Build a CULane-backed image library for the browser demo.

Joins ``data/manifest.csv`` (EVAL split) with the per-image E1 metrics already
stored in ``result/e1/per_image.csv``. No model re-run is needed: the report
shows the same B0/P scores as the benchmark.
"""

import argparse
import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, default=ROOT / "data" / "manifest.csv")
    parser.add_argument("--metrics", type=Path, default=ROOT / "result" / "e1" / "per_image.csv")
    parser.add_argument("--output", type=Path, default=ROOT / "web_demo" / "culane_library.json")
    parser.add_argument("--limit", type=int, default=80)
    parser.add_argument("--default", type=int, default=18)
    args = parser.parse_args()

    manifest = pd.read_csv(args.manifest)
    metrics = pd.read_csv(args.metrics)
    metrics = metrics[(metrics["split"] == "eval") & metrics["method"].isin(["B0", "P"])]
    accuracy = metrics.pivot_table(index="source", columns="method", values="acc5", aggfunc="first")
    mae = metrics.pivot_table(index="source", columns="method", values="mae_cap50", aggfunc="first")

    records = []
    for row in manifest[manifest["split"] == "eval"].itertuples():
        source = row.source_image
        if source not in accuracy.index:
            continue
        if not (args.manifest.parent / row.image).is_file():
            continue
        base = float(accuracy.loc[source, "B0"])
        proposal = float(accuracy.loc[source, "P"])
        records.append({
            "image": row.image,
            "name": Path(source).stem,
            "clip": row.clip,
            "tier": row.tier,
            "source": "culane",
            "metrics": {
                "acc5_b0": round(base, 4),
                "acc5_p": round(proposal, 4),
                "mae_p": round(float(mae.loc[source, "P"]), 2),
                "delta": round(proposal - base, 4),
            },
        })

    records.sort(key=lambda item: (item["metrics"]["acc5_p"]
                                   + 0.25 * item["metrics"]["delta"],
                                   item["metrics"]["acc5_p"]), reverse=True)
    records = records[:args.limit]
    for index, record in enumerate(records):
        record["id"] = f"l{index:02d}"
    default = [record["id"] for record in records
               if record["metrics"]["acc5_p"] >= record["metrics"]["acc5_b0"]][:args.default]

    payload = {
        "generated_from": f"{args.manifest} + {args.metrics}",
        "default_enabled": default,
        "images": records,
    }
    args.output.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {args.output} | {len(records)} CULane EVAL images | {len(default)} enabled by default")
    for record in records[:10]:
        item = record["metrics"]
        print(f"{record['id']} P {item['acc5_p']:.3f} B0 {item['acc5_b0']:.3f} "
              f"delta {item['delta']:+.3f} {record['image']}")


if __name__ == "__main__":
    main()
