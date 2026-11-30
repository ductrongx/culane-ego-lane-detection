"""Prepare a local CULane DEV/EVAL subset from source archives or the Kaggle mirror."""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict, deque
import csv
from dataclasses import dataclass
import json
from pathlib import Path, PurePosixPath
import random
import shutil
import sys
import tarfile
from urllib.request import Request, urlopen
from zipfile import BadZipFile

import cv2
import numpy as np


ROOT = Path(__file__).resolve().parents[1]
OFFICIAL = "https://xingangpan.github.io/projects/CULane.html"
DRIVE_FOLDER = "https://drive.google.com/drive/folders/1mSLgwVTiaUMAb4AVOWwlCD5JcWdrwpvu"
DRIVE = "https://drive.usercontent.google.com/download"
DEV_DRIVERS = ("driver_161_90frame", "driver_182_30frame", "driver_23_30frame")
EVAL_DRIVERS = ("driver_37_30frame", "driver_100_30frame", "driver_193_90frame")
ARCHIVES = {
    "list.tar.gz": ("18alVEPAMBA9Hpr3RDAAchqSj5IxZNRKd", 1115197),
    "annotations_new.tar.gz": ("1QbB1TOk9Fy6Sk0CoOsR3V8R56_eG6Xnu", 39894810),
    "driver_161_90frame.tar.gz": ("1AQjQZwOAkeBTSG_1I9fYn8KBcxBBbYyk", 5035836913),
    "driver_182_30frame.tar.gz": ("1PH7UdmtZOK3Qi3SBqtYOkWSH2dpbfmkL", 5894986740),
    "driver_23_30frame.tar.gz": ("14Gi1AXbgkqvSysuoLyq1CsjFSypvoLVL", 21948347053),
    "driver_37_30frame.tar.gz": ("1Z6a463FQ3pfP54HMwF3QS5h9p2Ch3An7", 1117216977),
    "driver_100_30frame.tar.gz": ("1LTdUXzUWcnHuEEAiMoG42oAGuJggPQs8", 5099277019),
    "driver_193_90frame.tar.gz": ("1daWl7XVzH06GwcZtF4WD8Xpvci5SZiUV", 4507915856),
}
LISTS = {"normal": "test0_normal.txt", "curve": "test6_curve.txt"}
TIERS = ("near_straight", "mild_curve", "clear_curve")
SIZE = (640, 360)
NATIVE_SIZE = (1640, 590)
Y = np.arange(215, 321, 5)
T = np.linspace(-1, 1, len(Y))


@dataclass
class Example:
    source: PurePosixPath
    annotations: bytes
    gt: np.ndarray
    sagitta: float
    tier: str
    category: str
    paint: tuple[float, float] | None = None
    visibility_status: str = "auto_pass_needs_review"

    @property
    def clip(self) -> str:
        return self.source.parent.as_posix()


def get_archive(cache: Path, name: str, offline: bool) -> Path:
    path = cache / name
    file_id, size = ARCHIVES[name]
    if path.is_file():
        if path.stat().st_size != size:
            raise ValueError(f"Unexpected size for {path}. Use the complete official archive.")
        return path
    if offline:
        raise FileNotFoundError(path)
    cache.mkdir(parents=True, exist_ok=True)
    partial = path.with_suffix(".gz.part")
    start = partial.stat().st_size if partial.exists() else 0
    if start > size:
        raise ValueError(f"Unexpected size for partial archive {partial}")
    if start == size:
        partial.replace(path)
        return path
    headers = {"User-Agent": "CULane academic dataset downloader"}
    if start:
        headers["Range"] = f"bytes={start}-"
    url = f"{DRIVE}?id={file_id}&export=download&confirm=t"
    print(f"Downloading {name} ({size / 10**9:.2f} GB)", flush=True)
    with urlopen(Request(url, headers=headers), timeout=90) as response:
        first = response.read(2)
        if response.status != 206:
            start = 0
        elif not response.headers.get("Content-Range", "").startswith(f"bytes {start}-"):
            raise OSError(f"Unexpected range while downloading {name}")
        if not start and first != b"\x1f\x8b":
            message = first + response.read(8192)
            if b"Quota exceeded" in message or b"Too many users" in message:
                raise OSError(f"Google Drive download quota exceeded for {name}. Official folder: {DRIVE_FOLDER}")
            raise OSError(f"Google Drive returned a non-archive response for {name}. Official folder: {DRIVE_FOLDER}")
        with partial.open("ab" if start else "wb") as target:
            target.write(first)
            shutil.copyfileobj(response, target, 1024 * 1024)
    if partial.stat().st_size != size:
        raise OSError(f"Incomplete archive {name}. Run again to resume.")
    partial.replace(path)
    return path


def source_path(raw: str) -> PurePosixPath | None:
    parts = PurePosixPath(raw.lstrip("/")).parts
    if any(part == ".." or "\\" in part or ":" in part for part in parts):
        return None
    for i, part in enumerate(parts):
        if part in DEV_DRIVERS + EVAL_DRIVERS and len(parts) - i >= 3:
            return PurePosixPath(*parts[i:])
    return None


def tar_members(path: Path):
    with tarfile.open(path, "r|gz") as archive:
        for member in archive:
            if member.isfile():
                yield member, archive


def list_paths():
    return ["train.txt", "val.txt", *(f"test_split/{name}" for name in LISTS.values())]


def read_lists(root: Path | None, listing: Path | None):
    paths = list_paths()
    if root:
        lists = {name: (root / "list" / name).read_bytes() for name in paths}
    else:
        list_members = {f"list/{name}": name for name in paths}
        lists = {}
        for member, archive in tar_members(listing):
            parts = PurePosixPath(member.name).parts
            name = list_members.get("/".join(parts[-2:])) or list_members.get("/".join(parts[-3:]))
            if name is not None:
                lists[name] = archive.extractfile(member).read()
    return parse_lists(lists)


def parse_lists(lists):
    missing = set(list_paths()) - lists.keys()
    if missing:
        raise ValueError(f"Official CULane lists missing: {', '.join(sorted(missing))}")

    def paths(name, drivers):
        for entry in lists[name].decode("utf-8-sig").splitlines():
            if not entry.strip():
                continue
            path = source_path(entry.split()[0])
            if path is not None and path.parts[0] in drivers:
                yield path

    development = {path: name for name in ("train", "val") for path in paths(name + ".txt", DEV_DRIVERS)}
    evaluation = {path: name for name, filename in LISTS.items() for path in paths(f"test_split/{filename}", EVAL_DRIVERS)}
    return development, evaluation


def geometry(annotation: bytes, thresholds: tuple[float, float]):
    lanes = []
    for lane in annotation.splitlines():
        values = np.fromstring(lane.decode("ascii"), sep=" ")
        if len(values) < 4 or len(values) % 2 or not np.isfinite(values).all():
            continue
        points = values.reshape(-1, 2) * (SIZE[0] / NATIVE_SIZE[0], SIZE[1] / NATIVE_SIZE[1])
        # Sort by image row and use one observation for duplicate rows.
        rows, indices = np.unique(points[:, 1], return_index=True)
        if rows[0] > Y[0] or rows[-1] < Y[-1]:
            continue
        lane_x = np.interp(Y, rows, points[indices, 0])
        if np.all((0 <= lane_x) & (lane_x < SIZE[0])):
            lanes.append(lane_x)
    left = [lane for lane in lanes if lane[-1] < SIZE[0] / 2]
    right = [lane for lane in lanes if lane[-1] > SIZE[0] / 2]
    if not left or not right:
        return None
    gt = np.array([max(left, key=lambda lane: lane[-1]), min(right, key=lambda lane: lane[-1])])
    width = gt[1] - gt[0]
    if np.min(width) < 20 or not 65 <= width[-1] <= 520:
        return None
    sagitta = abs(float(np.polyfit(T, gt.mean(axis=0), 2)[0]))
    tier = TIERS[int(np.searchsorted(thresholds, sagitta, side="right"))]
    return gt, sagitta, tier


def label_files(root: Path | None, archives: list[Path], drivers, include=None):
    if root:
        for driver in drivers:
            for label in (root / driver).rglob("*.lines.txt"):
                path = PurePosixPath(label.relative_to(root).as_posix())
                image = path.with_name(path.name.removesuffix(".lines.txt") + ".jpg")
                if include is None or image in include:
                    yield image, label.read_bytes()
        return
    for archive_path in archives:
        print(f"Reading labels from {archive_path.name}", flush=True)
        for member, archive in tar_members(archive_path):
            path = source_path(member.name)
            if path is None or not path.name.endswith(".lines.txt") or path.parts[0] not in drivers:
                continue
            image = path.with_name(path.name.removesuffix(".lines.txt") + ".jpg")
            if include is None or image in include:
                yield image, archive.extractfile(member).read()


def round_robin(items: list[Example], seed: int) -> list[Example]:
    clips = defaultdict(list)
    for item in sorted(items, key=lambda example: example.source):
        clips[item.clip].append(item)
    rng = random.Random(seed)
    keys = sorted(clips)
    rng.shuffle(keys)
    queues = deque()
    for key in keys:
        rng.shuffle(clips[key])
        queues.append(deque(clips[key]))
    order = []
    while queues:
        frames = queues.popleft()
        order.append(frames.popleft())
        if frames:
            queues.append(frames)
    return order


def paint_support(data: bytes, sample: Example) -> tuple[float, float] | None:
    image = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
    if image is None or image.shape[:2] != NATIVE_SIZE[::-1]:
        return None
    scaled = cv2.resize(image, SIZE, interpolation=cv2.INTER_AREA)
    gray = cv2.cvtColor(scaled, cv2.COLOR_BGR2GRAY).astype(np.float32)
    hsv = cv2.cvtColor(scaled, cv2.COLOR_BGR2HSV)
    white = cv2.inRange(hsv, (0, 0, 100), (180, 85, 255)) > 0
    yellow = cv2.inRange(hsv, (12, 65, 90), (45, 255, 255)) > 0
    padded = np.pad(gray, ((0, 0), (6, 6)), mode="edge")
    ridge = gray - np.maximum(padded[:, :-12], padded[:, 12:])
    marked = (white | yellow) & (ridge >= 10)
    support = []
    for lane in sample.gt:
        votes = []
        for row, x in zip(Y, lane):
            col = int(round(x))
            votes.append(marked[row-1:row+2, max(0, col-5):col+6].any())
        if sum(np.any(group) for group in np.array_split(votes, 3)) < 2:
            return None
        support.append(float(np.mean(votes)))
    return tuple(support)


def read_images(root, archives, requested):
    if root:
        for path in requested:
            source = root / Path(*path.parts)
            if source.is_file():
                yield path, source.read_bytes()
        return
    remaining = set(requested)
    for archive_path in archives:
        print(f"Extracting selected images from {archive_path.name}", flush=True)
        for member, archive in tar_members(archive_path):
            path = source_path(member.name)
            if path in remaining:
                remaining.remove(path)
                yield path, archive.extractfile(member).read()
                if not remaining:
                    return


def collect(split, load_images, labels, categories, target, args):
    pools = defaultdict(list)
    seen = set()
    for path, raw_label in labels:
        if path in seen:
            continue
        seen.add(path)
        measured = geometry(raw_label, tuple(args.thresholds))
        if measured is not None:
            gt, sagitta, tier = measured
            pools[tier].append(Example(path, raw_label, gt, sagitta, tier, categories.get(path, "")))
    ranked = {tier: round_robin(pools[tier], args.seed) for tier in TIERS}
    limits = {tier: args.oversample * max(target.values()) for tier in TIERS}
    candidates = {s.source: s for tier, values in ranked.items() for s in values[:limits[tier]]}
    print(split, "geometry candidates:", {t: len(ranked[t]) for t in TIERS}, flush=True)
    staged = args.output / ".candidates" / split
    available = set()
    weak = set()
    review_minimum = max(.13, args.min_paint - .09)
    for path, data in load_images(staged, candidates):
        sample = candidates[path]
        sample.paint = paint_support(data, sample)
        if sample.paint is None:
            continue
        support = min(sample.paint)
        if support >= args.min_paint:
            available.add(path)
        elif split == "eval" and support >= review_minimum:
            sample.visibility_status = "weak_support_needs_review"
            weak.add(path)
        else:
            continue
        dest = staged / Path(*path.parts)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
    eligible = {tier: [s for s in group if s.source in available] for tier, group in ranked.items()}
    counts = {tier: len(group) for tier, group in eligible.items()}
    print(split, "passed automatic visibility filter:", counts, flush=True)
    chosen = [s for tier in TIERS for s in eligible[tier][:target[tier]]]
    if split == "eval":
        for tier in TIERS:
            missing = target[tier] - len(eligible[tier])
            if missing > 0:
                review = [s for s in ranked[tier] if s.source in weak]
                review.sort(key=lambda s: min(s.paint), reverse=True)
                for sample in review:
                    label = staged / Path(*sample.source.with_suffix(".lines.txt").parts)
                    label.write_bytes(sample.annotations)
                chosen += review[:missing]
                print(f"{tier}: selected {min(missing, len(review))} extra images for visual review", flush=True)
    if split == "dev" and len(chosen) < sum(target.values()):
        extra = [s for tier in reversed(TIERS) for s in eligible[tier][target[tier]:]]
        chosen += extra[:sum(target.values()) - len(chosen)]
    if len(chosen) != sum(target.values()):
        raise ValueError(f"{split}: selected {len(chosen)}/{sum(target.values())}; eligible by tier {counts}; targets {target}")
    return chosen


def write_output(output: Path, splits):
    rows = []
    for split, samples in splits.items():
        for sample in samples:
            source = Path(*sample.source.parts)
            image = Path(split) / "images" / source
            label = Path(split) / "labels" / source.with_suffix(".lines.txt")
            for path in (image, label):
                (output / path).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(output / ".candidates" / split / source, output / image)
            (output / label).write_bytes(sample.annotations)
            rows.append(dict(split=split, tier=sample.tier, image=image.as_posix(), label=label.as_posix(),
                             source_image=sample.source.as_posix(), clip=sample.clip,
                             source_category=sample.category, sagitta_px=round(sample.sagitta, 5),
                             left_paint=round(sample.paint[0], 5), right_paint=round(sample.paint[1], 5),
                             visibility_status=sample.visibility_status,
                             ego_x_640=json.dumps(sample.gt.round(3).tolist(), separators=(",", ":"))))
    clips = {name: {item.clip for item in samples} for name, samples in splits.items()}
    if clips["dev"] & clips["eval"]:
        raise ValueError("DEV and EVAL overlap by video clip")
    manifest = output / "manifest.csv"
    tmp = manifest.with_suffix(".csv.part")
    with tmp.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    tmp.replace(manifest)
    print("Saved", len(rows), "pairs:", dict(Counter((r["split"], r["tier"]) for r in rows)), flush=True)


def main(args):
    root = args.source_root
    if not (root or args.offline or args.archive_dir) and args.source == "kaggle":
        prepare_kaggle(args)
        return
    cache = args.archive_dir or (args.output / ".archives")
    if root and not root.is_dir():
        raise FileNotFoundError(root)
    listing = None if root else get_archive(cache, "list.tar.gz", args.offline)
    development, categories = read_lists(root, listing)
    print("Official EVAL lists:", dict(Counter(categories.values())), flush=True)
    dev_drivers = DEV_DRIVERS if args.all_dev_drivers or root else DEV_DRIVERS[:2]
    development = {path: name for path, name in development.items() if path.parts[0] in dev_drivers}
    print("Official DEV lists:", dict(Counter(development.values())), flush=True)
    dev_archives, eval_archives, corrected = [], [], []
    if not root:
        corrected = [get_archive(cache, "annotations_new.tar.gz", args.offline)]
        dev_archives = [get_archive(cache, d + ".tar.gz", args.offline) for d in dev_drivers]
        eval_drivers = tuple(d for d in EVAL_DRIVERS if any(p.parts[0] == d for p in categories))
        eval_archives = [get_archive(cache, d + ".tar.gz", args.offline) for d in eval_drivers]
    dev_labels = label_files(root, corrected + dev_archives, dev_drivers, development)
    eval_labels = label_files(root, corrected + eval_archives, EVAL_DRIVERS, categories)
    run_selection(args, {
        "dev": (lambda staged, items: read_images(root, dev_archives, items), dev_labels, development),
        "eval": (lambda staged, items: read_images(root, eval_archives, items), eval_labels, categories),
    })


def run_selection(args, sources):
    eval_target = dict(zip(TIERS, ((args.eval + 2) // 3, (args.eval + 1) // 3, args.eval // 3)))
    dev_target = dict(zip(TIERS, (args.dev // 4, args.dev // 3, args.dev - args.dev // 4 - args.dev // 3)))
    args.output.mkdir(parents=True, exist_ok=True)
    targets = {"dev": dev_target, "eval": eval_target}
    splits = {split: collect(split, *source, targets[split], args) for split, source in sources.items()}
    write_output(args.output, splits)


def prepare_kaggle(args):
    from culane_kaggle import KaggleZip

    print("Opening the public CULane ZIP on Kaggle", flush=True)
    dataset = KaggleZip()
    paths = {"CULane/list/list/" + name: name for name in list_paths()}
    lists = {paths[member.filename]: member for member in dataset.members if member.filename in paths}
    development, categories = parse_lists(dict(dataset.read_many(lists, "split lists")))
    images, corrected, baseline = {}, {}, {}
    for member in dataset.members:
        filepath = PurePosixPath(member.filename)
        if filepath.suffix == ".jpg" or filepath.name.endswith(".lines.txt"):
            # Some mirror folders repeat the driver name around the original path.
            path = source_path("/".join(filepath.parts[-3:]))
            if path is None:
                continue
            if path.suffix == ".jpg":
                images[path] = member
            else:
                image = path.with_name(path.name.removesuffix(".lines.txt") + ".jpg")
                index = corrected if "annotations_new" in filepath.parts else baseline
                index[image] = member

    def load_images(staged, items):
        missing = {}
        for path in items:
            cached = staged / Path(*path.parts)
            if cached.is_file():
                yield path, cached.read_bytes()
            elif path in images:
                missing[path] = images[path]
        yield from dataset.read_many(missing, "candidate images")

    def load_labels(items, split):
        labels = {path: corrected.get(path, baseline.get(path)) for path in items if path in images}
        return dataset.read_many({path: member for path, member in labels.items() if member is not None}, split + " labels")

    print("Official DEV lists:", dict(Counter(development.values())), flush=True)
    print("Official EVAL lists:", dict(Counter(categories.values())), flush=True)
    run_selection(args, {
        "dev": (load_images, load_labels(development, "DEV"), development),
        "eval": (load_images, load_labels(categories, "EVAL"), categories),
    })


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "data_2")
    parser.add_argument("--source", choices=("kaggle", "drive"), default="kaggle", help="Online source (default: Kaggle ZIP byte ranges)")
    parser.add_argument("--archive-dir", type=Path, help="Reuse complete official tar.gz files")
    parser.add_argument("--source-root", type=Path, help="Reuse an extracted CULane root with list/test_split")
    parser.add_argument("--offline", action="store_true", help="Only use local archives or extracted data")
    parser.add_argument("--all-dev-drivers", action="store_true", help="Also use the 22 GB driver_23 train/val archive")
    parser.add_argument("--dev", type=int, default=600)
    parser.add_argument("--eval", type=int, default=400)
    parser.add_argument("--seed", type=int, default=813)
    parser.add_argument("--oversample", type=int, default=5)
    parser.add_argument("--thresholds", type=float, nargs=2, default=(1.5, 3.5), metavar=("MILD", "CLEAR"))
    parser.add_argument("--min-paint", type=float, default=.22, help="Automatic visibility cutoff before EVAL review")
    args = parser.parse_args()
    if min(args.dev, args.eval, args.oversample) < 1 or not 0 <= args.min_paint <= 1:
        parser.error("Counts and oversampling must be positive; --min-paint must be in [0, 1].")
    if not 0 < args.thresholds[0] < args.thresholds[1]:
        parser.error("Curvature thresholds must increase and be positive.")
    try:
        main(args)
    except (OSError, ValueError, tarfile.TarError, BadZipFile) as error:
        sys.exit(str(error))
