"""Prepare a daylight, low-traffic CULane subset for two-lane curve experiments."""

import argparse
from collections import Counter, defaultdict, deque
from concurrent.futures import ThreadPoolExecutor
import csv
from dataclasses import dataclass
import json
from pathlib import Path, PurePosixPath
import random
import shutil
from threading import local
from urllib.request import urlretrieve
from zipfile import ZIP_DEFLATED, ZipFile

import cv2
import numpy as np

from kaggle_zip import KaggleZip
from lane_dataset_quality import TIERS, paint_support


ROOT = Path(__file__).resolve().parents[1]
OFFICIAL = "https://xingangpan.github.io/projects/CULane.html"
SOURCE = "https://www.kaggle.com/api/v1/datasets/download/manideep1108/culane?datasetVersionNumber=1"
MODEL_URL = "https://github.com/Megvii-BaseDetection/YOLOX/releases/download/0.1.1rc0/yolox_nano.onnx"
LISTS = {"train": "train.txt", "val": "val.txt",
         "normal": "test_split/test0_normal.txt", "curve": "test_split/test6_curve.txt"}
DEV = {"driver_161_90frame", "driver_182_30frame", "driver_23_30frame"}
EVAL = {"driver_37_30frame", "driver_100_30frame", "driver_193_90frame"}
SIZE = (640, 360)
NATIVE = (1640, 590)
ROWS = np.arange(200, 301, 5)
ROW_AXIS = np.linspace(-1, 1, len(ROWS))
CURVE_DESIGN = np.column_stack((ROW_AXIS**2, ROW_AXIS, np.ones(len(ROWS))))
CURVE_FIT = np.linalg.pinv(CURVE_DESIGN)
SCALE = np.array(SIZE) / NATIVE
MIN_PAINT = .32
NET_SIZE = 416
TRAFFIC_CLASSES = [0, 1, 2, 3, 5, 6, 7]
NMS_THRESHOLD = .45
CURVE_SOURCES = ROOT / "configs" / "culane_curve_sources.csv"
CLEAR_TIER = TIERS[-1]


@dataclass(frozen=True)
class Frame:
    path: PurePosixPath
    category: str
    truth: np.ndarray
    bend: float
    tier: str

    @property
    def clip(self):
        return self.path.parent.as_posix()


def clip_order(items, rng):
    by_clip = defaultdict(list)
    for path in sorted(items):
        by_clip[path.parent].append(path)
    groups = list(by_clip.values())
    rng.shuffle(groups)
    for group in groups:
        rng.shuffle(group)
    available = deque(groups)
    while available:
        group = available.popleft()
        yield group.pop()
        if group:
            available.append(group)


def source_lists(archive):
    members = {category: archive.archive.getinfo("CULane/list/list/" + name)
               for category, name in LISTS.items()}
    paths = {"dev": {}, "eval": {}}
    for category, raw in archive.read_many(members, "CULane official lists"):
        dev = category in {"train", "val"}
        for line in raw.decode("utf-8-sig").splitlines():
            if not line.strip():
                continue
            path = PurePosixPath(line.split()[0].lstrip("/"))
            if len(path.parts) == 3 and path.parts[0] in (DEV if dev else EVAL):
                paths["dev" if dev else "eval"][path] = category
    return paths


def index_source(archive, categories):
    wanted = set(categories["dev"]) | set(categories["eval"])
    labels, images, corrected = {}, {}, {}
    for member in archive.members:
        path = PurePosixPath(member.filename)
        if len(path.parts) < 3:
            continue
        rel = PurePosixPath(*path.parts[-3:])
        if path.suffix == ".jpg" and rel in wanted:
            images[rel] = member
        elif path.name.endswith(".lines.txt"):
            image = rel.with_name(rel.name.removesuffix(".lines.txt") + ".jpg")
            if image in wanted:
                table = corrected if "annotations_new" in path.parts else labels
                table[image] = member
    labels.update(corrected)
    return labels, images


def cached_labels(archive, index, cache):
    filename = cache / "annotations.zip"
    if not filename.is_file():
        pending = filename.with_suffix(".part")
        with ZipFile(pending, "w", ZIP_DEFLATED) as output:
            for path, raw in archive.read_many(index, "CULane lane labels"):
                output.writestr(path.as_posix(), raw)
        pending.replace(filename)
    return filename


def geometry(path, label, category):
    lanes = []
    for text in label.decode("ascii").splitlines():
        values = np.fromstring(text, sep=" ")
        if len(values) < 4 or len(values) % 2 or not np.isfinite(values).all():
            continue
        xy = values.reshape(-1, 2) * SCALE
        rows, indices = np.unique(xy[:, 1], return_index=True)
        if rows[0] <= ROWS[-1] <= rows[-1]:
            lanes.append((np.interp(ROWS[-1], rows, xy[indices, 0]), rows, xy[indices, 0]))
    left = max((lane for lane in lanes if lane[0] < SIZE[0] / 2), key=lambda lane: lane[0], default=None)
    right = min((lane for lane in lanes if lane[0] > SIZE[0] / 2), key=lambda lane: lane[0], default=None)
    if left is None or right is None or max(left[1][0], right[1][0]) > ROWS[0]:
        return None
    truth = np.stack([np.interp(ROWS, rows, x) for _, rows, x in (left, right)])
    width = truth[1] - truth[0]
    if truth.min() < 6 or truth.max() >= SIZE[0] - 6 or width.min() < 22 or not 75 <= width[-1] <= 455:
        return None
    coefficients = CURVE_FIT @ truth.T
    bends = coefficients[0]
    bend = float(abs(bends.mean()))
    if bend >= 3.5 and (bends[0] * bends[1] <= 0 or min(abs(bends)) < 2.5):
        return None
    curve = CURVE_DESIGN @ coefficients
    if np.sqrt(np.mean((curve.T - truth)**2, axis=1)).max() > 3.5:
        return None
    return Frame(path, category, truth, bend, TIERS[int(np.searchsorted((1.5, 3.5), bend, side="right"))])


def collect_frames(labels, categories, image_index):
    pools = {(split, tier): {} for split in categories for tier in TIERS}
    with ZipFile(labels) as archive:
        present = set(archive.namelist())
        for split, paths in categories.items():
            for path, category in paths.items():
                if path not in image_index or path.as_posix() not in present:
                    continue
                frame = geometry(path, archive.read(path.as_posix()), category)
                if frame:
                    pools[split, frame.tier][path] = frame
    return pools


def vehicle_grid():
    grids, strides = [], []
    for stride in (8, 16, 32):
        span = np.arange(NET_SIZE // stride)
        grids.append(np.stack(np.meshgrid(span, span), axis=-1).reshape(-1, 2))
        strides.append(np.full((len(span)**2, 1), stride))
    return np.concatenate(grids), np.concatenate(strides)


class TrafficScreen:
    def __init__(self, model):
        self.model = model
        self.thread = local()
        self.grid, self.strides = vehicle_grid()

    def blocks_lane(self, image, truth):
        if not hasattr(self.thread, "net"):
            self.thread.net = cv2.dnn.readNetFromONNX(str(self.model))
        ratio = NET_SIZE / SIZE[0]
        padded = np.full((NET_SIZE, NET_SIZE, 3), 114, dtype=np.uint8)
        height = int(SIZE[1] * ratio)
        padded[:height] = cv2.resize(image, (NET_SIZE, height), interpolation=cv2.INTER_LINEAR)
        self.thread.net.setInput(cv2.dnn.blobFromImage(padded))
        outputs = self.thread.net.forward()[0]
        confidence = outputs[:, 4] * outputs[:, np.array(TRAFFIC_CLASSES) + 5].max(axis=1)
        idx = confidence >= .28
        values = outputs[idx]
        centers = (values[:, :2] + self.grid[idx]) * self.strides[idx] / ratio
        sizes = np.exp(values[:, 2:4]) * self.strides[idx] / ratio
        starts = centers - sizes / 2
        boxes = np.column_stack((starts, sizes))
        if not len(boxes):
            return False
        keep = cv2.dnn.NMSBoxes(boxes.tolist(), confidence[idx].tolist(), .28, NMS_THRESHOLD)
        for pick in np.asarray(keep).reshape(-1):
            x, y, width, height = boxes[pick]
            bottom = y + height
            if height < 15 or bottom < ROWS[0] - 4 or y > ROWS[-1]:
                continue
            affected = (ROWS >= y + .5 * height) & (ROWS <= bottom + 3)
            if not affected.any():
                continue
            left, right = truth[:, affected]
            intrusion = np.minimum(right, x + width) - np.maximum(left, x)
            boundary = ((left >= x - 2) & (left <= x + width + 2)) | ((right >= x - 2) & (right <= x + width + 2))
            if np.any(intrusion >= .20 * (right - left)) or np.count_nonzero(boundary) >= 2:
                return True
        return False


def brightness(image, truth):
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    fractions = np.linspace(.20, .80, 11)
    columns = np.rint(truth[0, :, None] + (truth[1] - truth[0])[:, None] * fractions).astype(int)
    road = gray[ROWS[:, None], columns]
    low, med = np.percentile(road, (20, 50))
    dark_fraction = np.mean(road < max(48, med * .58))
    passed = med >= 82 and low >= 58 and dark_fraction <= .12 and np.percentile(gray[:180], 75) >= 85
    return passed, (round(float(med), 1), round(float(low), 1))


def assess_frame(frame, path):
    image = cv2.imdecode(np.fromfile(path, dtype=np.uint8), cv2.IMREAD_COLOR)
    if image is None or image.shape[1::-1] != NATIVE:
        return None
    image = cv2.resize(image, SIZE, interpolation=cv2.INTER_AREA)
    lit, light = brightness(image, frame.truth)
    support = paint_support(image, ROWS, frame.truth)
    painted = support is not None and min(support) >= MIN_PAINT
    scores = (*(support or (0., 0.)), *light)
    return lit, painted, scores, image


def screen_one(frame, path, screen):
    assessment = assess_frame(frame, path)
    if assessment is None:
        return "invalid_image", None
    lit, painted, scores, image = assessment
    if not lit:
        return "lighting", None
    if not painted:
        return "paint", None
    if screen.blocks_lane(image, frame.truth):
        return "traffic", None
    return "passed", scores


def candidate_images(archive, index, cache, batch):
    requested = {path: index[path] for path in batch if not (cache / path).is_file()}
    for path, raw in archive.read_many(requested, "CULane source images"):
        dest = cache / path
        dest.parent.mkdir(parents=True, exist_ok=True)
        pending = dest.with_suffix(".part")
        pending.write_bytes(raw)
        pending.replace(dest)


def select(archive, pool, image_index, cache, traffic, count, seed):
    # Fill curve tiers first, then use the same attainable tier distribution in both splits.
    ordered = {key: deque(clip_order(frames, random.Random(seed))) for key, frames in pool.items()}
    passed = defaultdict(list)
    audit = defaultdict(Counter)
    img_cache = cache / "images"
    target = (count + 2) // 3
    with ThreadPoolExecutor(max_workers=6) as executor:
        def fill(key, quota):
            pending = ordered[key]
            while len(passed[key]) < quota and pending:
                needed = quota - len(passed[key])
                batch_size = min(len(pending), max(64, min(700, needed * 4)))
                batch = [pending.popleft() for _ in range(batch_size)]
                candidate_images(archive, image_index, img_cache, batch)
                frames = [pool[key][path] for path in batch]
                results = executor.map(screen_one, frames, (img_cache / path for path in batch),
                                       [traffic] * len(batch))
                for frame, (reason, scores) in zip(frames, results):
                    audit[key][reason] += 1
                    if scores is not None:
                        passed[key].append((frame, scores))
                print(key, dict(audit[key]), "goal", quota, flush=True)

        quotas = {}
        for tier in reversed(TIERS):
            for split in ("eval", "dev"):
                desired = target if tier != TIERS[0] else count - sum(quotas.values())
                if split == "dev":
                    desired = min(desired, len(passed["eval", tier]))
                fill((split, tier), desired)
            quotas[tier] = min(desired, len(passed["dev", tier]), len(passed["eval", tier]))
        if sum(quotas.values()) < count:
            raise ValueError(f"Only {sum(quotas.values())} per split passed, with tier counts {quotas}.")
    samples = {split: [item for tier in TIERS for item in passed[split, tier][:quotas[tier]]]
               for split in ("dev", "eval")}
    return samples, {"/".join(key): dict(values) for key, values in audit.items()}


def materialize(output, cache, labels, selections):
    with ZipFile(labels) as raw:
        for split, frame, (left, right, med, low), metadata in selections:
            base = Path(split, frame.tier)
            image = base / "images" / frame.path
            label = base / "labels" / frame.path.with_suffix(".lines.txt")
            source_label = base / "raw_labels" / frame.path.with_suffix(".lines.txt")
            for path in (image, label, source_label):
                (output / path).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(cache / "images" / frame.path, output / image)
            (output / source_label).write_bytes(raw.read(frame.path.as_posix()))
            lines = [" ".join(f"{x:.4f} {y}" for x, y in zip(lane, ROWS)) for lane in frame.truth]
            (output / label).write_text("\n".join(lines) + "\n", encoding="utf-8")
            yield dict(split=split, tier=frame.tier, image=image.as_posix(), label=label.as_posix(),
                                source_image=frame.path.as_posix(), source_label=source_label.as_posix(),
                                recording_session=frame.clip, clip=frame.clip,
                                source_category=frame.category, sagitta_px=round(frame.bend, 5),
                                left_paint=round(left, 5), right_paint=round(right, 5),
                                median_road_luma=med, p20_road_luma=low,
                                **metadata)


def write_dataset(output, records, summary):
    summary["splits"] = {}
    clips = {}
    for split in ("dev", "eval"):
        rows = [row for row in records if row["split"] == split]
        clips[split] = {row["clip"] for row in rows}
        summary["splits"][split] = dict(images=len(rows), clips=len(clips[split]),
                                       tiers=dict(sorted(Counter(row["tier"] for row in rows).items())))
    if clips["dev"] & clips["eval"]:
        raise ValueError("DEV and EVAL share a source clip")
    if len({row["source_image"] for row in records}) != len(records):
        raise ValueError("The same source image appears more than once")
    manifest = output / "manifest.csv"
    pending = manifest.with_suffix(".csv.part")
    with pending.open("w", encoding="utf-8", newline="") as handle:
        fields = list(dict.fromkeys(key for row in records for key in row))
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(records)
    target = output / "summary.json"
    pending_summary = target.with_suffix(".json.part")
    pending_summary.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    pending_summary.replace(target)
    pending.replace(manifest)
    print(json.dumps(summary["splits"], indent=2), flush=True)


def export(output, cache, labels, splits, audit, seed, reviewed):
    selections = ((split, frame, scores,
                   dict(visibility_status="auto_pass_needs_review",
                        manual_review="visible_pair" if frame.path in reviewed else "",
                        origin="original"))
                  for split, selected in splits.items() for frame, scores in selected)
    summary = dict(source=OFFICIAL, image_archive=SOURCE, traffic_screen=MODEL_URL, seed=seed,
                   rows_640=ROWS.tolist(), size_wh=SIZE, min_paint=MIN_PAINT,
                   clear_curve_manual_review=bool(reviewed), screening=audit)
    write_dataset(output, list(materialize(output, cache, labels, selections)), summary)


def clear_deficits(output, target):
    with (output / "manifest.csv").open(encoding="utf-8-sig", newline="") as handle:
        records = list(csv.DictReader(handle))
    counts = Counter(row["split"] for row in records if row["tier"] == CLEAR_TIER)
    return records, {split: max(0, target - counts[split]) for split in ("dev", "eval")}


def supplement_curves(output, cache, archive, labels, image_index, pools, traffic, target, seed, manifest):
    records, deficits = clear_deficits(output, target)
    if not any(deficits.values()):
        print(f"Both splits already have at least {target} clear-curve images.", flush=True)
        return
    summary = json.loads((output / "summary.json").read_text(encoding="utf-8"))
    if summary["rows_640"] != ROWS.tolist() or summary["size_wh"] != list(SIZE):
        raise ValueError("The existing dataset uses a different lane coordinate grid.")
    with manifest.open(encoding="utf-8-sig", newline="") as handle:
        curated = {PurePosixPath(row["source_image"]): row["split"] for row in csv.DictReader(handle)}
    seen = {PurePosixPath(row["source_image"]) for row in records}
    clips = {split: {row["clip"] for row in records if row["split"] == split} for split in deficits}
    selections = []
    for split, needed in deficits.items():
        if not needed:
            continue
        other = "eval" if split == "dev" else "dev"
        pool = pools[split, CLEAR_TIER]
        available = [path for path, frame in pool.items() if path not in seen and frame.clip not in clips[other]]
        ordered = list(clip_order(available, random.Random(seed)))
        preferred = [path for path in ordered if curated.get(path) == split]
        remaining = [path for path in ordered if curated.get(path) != split]
        print(f"{split}: need {needed} additional clear curves, {len(preferred)} curated "
              f"and {len(remaining)} further CULane candidates.", flush=True)

        candidates = []
        with ThreadPoolExecutor(max_workers=6) as executor:
            for paths, origin in ((preferred, "culane_curated"), (remaining, "culane_supplement")):
                if not paths:
                    continue
                candidate_images(archive, image_index, cache / "images", paths)

                def evaluate(path):
                    frame = pool[path]
                    result = assess_frame(frame, cache / "images" / path)
                    if result is None:
                        return None
                    lit, painted, scores, image = result
                    blocked = traffic.blocks_lane(image, frame.truth)
                    flags = [name for name, passed in (("lighting", lit), ("paint", painted),
                                                       ("traffic", not blocked)) if not passed]
                    status = "auto_pass_needs_review" if not flags else "supplement_needs_review"
                    metadata = dict(origin=origin, visibility_status=status, manual_review="",
                                    screening_flags=",".join(flags))
                    rank = (blocked, len(flags), not lit, not painted)
                    return rank, frame, scores, metadata

                candidates.extend(item for item in executor.map(evaluate, paths) if item is not None)
                # Stop when the candidates include enough well-lit, unobstructed frames.
                usable = sum(not blocked and not poor_light
                             for (blocked, _issues, poor_light, _poor_paint), *_ in candidates)
                if usable >= needed:
                    break
        candidates.sort(key=lambda item: (item[0], item[3]["origin"] != "culane_curated"))
        if len(candidates) < needed:
            raise ValueError(f"Only {len(candidates)} additional {split} clear curves found for {needed} slots.")
        for _, frame, scores, metadata in candidates[:needed]:
            selections.append((split, frame, scores, metadata))
            clips[split].add(frame.clip)

    for record in records:
        record["origin"] = record.get("origin") or "original"
    records.extend(materialize(output, cache, labels, selections))
    summary["clear_curve_manual_review"] = all(
        row["manual_review"] == "visible_pair" for row in records if row["tier"] == CLEAR_TIER
    )
    summary["clear_curve_supplement"] = {
        "target_per_split": target,
        "candidate_manifest": manifest.relative_to(ROOT).as_posix() if manifest.is_relative_to(ROOT) else manifest.name,
        "splits": {
            split: dict(sorted(Counter(row["origin"] for row in records
                                       if row["split"] == split and row["tier"] == CLEAR_TIER).items()))
            for split in deficits
        },
    }
    write_dataset(output, records, summary)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "data")
    parser.add_argument("--cache-dir", type=Path, help="Reuse the source archives and candidate images")
    parser.add_argument("--count", type=int, default=400, help="Number of images per split before supplementation")
    parser.add_argument("--seed", type=int, default=813)
    parser.add_argument("--clear-target", type=int, default=110, help="Minimum clear-curve images per split")
    parser.add_argument("--curve-sources", type=Path, default=CURVE_SOURCES,
                        help="CSV listing preferred CULane source frames for supplementation")
    parser.add_argument("--reviewed-curves", type=Path, default=ROOT / "configs" / "culane_reviewed_curves.txt",
                        help="Text file listing visually approved clear-curve source paths")
    args = parser.parse_args()
    if args.count < 3:
        parser.error("--count must be at least 3.")
    if args.clear_target < 0:
        parser.error("--clear-target must be nonnegative.")
    existing = (args.output / "manifest.csv").exists()
    if existing and not any(clear_deficits(args.output, args.clear_target)[1].values()):
        print(f"Both splits already have at least {args.clear_target} clear-curve images.", flush=True)
        return
    if args.clear_target and not args.curve_sources.is_file():
        parser.error(f"Curve candidate manifest does not exist: {args.curve_sources}")
    cv2.setNumThreads(1)
    cache = args.cache_dir or args.output / ".source"
    cache.mkdir(parents=True, exist_ok=True)
    model = cache / "yolox_nano.onnx"
    if not model.is_file():
        pending = model.with_suffix(".part")
        urlretrieve(MODEL_URL, pending)
        pending.replace(model)
    archive = KaggleZip(SOURCE)
    categories = source_lists(archive)
    label_index, image_index = index_source(archive, categories)
    labels = cached_labels(archive, {path: member for path, member in label_index.items() if path in image_index}, cache)
    pools = collect_frames(labels, categories, image_index)
    traffic = TrafficScreen(model)
    if not existing:
        prepare_base(args, archive, cache, labels, image_index, pools, traffic, parser)
    if args.clear_target:
        supplement_curves(args.output, cache, archive, labels, image_index, pools, traffic,
                          args.clear_target, args.seed, args.curve_sources)


def prepare_base(args, archive, cache, labels, image_index, pools, traffic, parser):
    pools = pools.copy()
    reviewed = set()
    if args.reviewed_curves is not None:
        approved = args.reviewed_curves.read_text(encoding="utf-8-sig").splitlines()
        reviewed = {PurePosixPath(line.strip()) for line in approved if line.strip()}
        if not reviewed:
            parser.error("--reviewed-curves must contain at least one source path.")
        for split in ("dev", "eval"):
            key = (split, "clear_curve")
            pools[key] = {path: frame for path, frame in pools[key].items() if path in reviewed}
            if not pools[key]:
                parser.error(f"No reviewed clear-curve paths matched the {split} split and geometry.")
    print("Geometry candidates", {"/".join(key): len(items) for key, items in pools.items()}, flush=True)
    splits, audit = select(archive, pools, image_index, cache, traffic, args.count, args.seed)
    export(args.output, cache, labels, splits, audit, args.seed, reviewed)


if __name__ == "__main__":
    main()
