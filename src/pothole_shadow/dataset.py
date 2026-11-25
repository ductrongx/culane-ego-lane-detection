from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional, Iterator
import cv2
import numpy as np
import pandas as pd

# Đường dẫn mặc định gốc của project
DEFAULT_METADATA_PATH = Path(__file__).resolve().parent.parent.parent / "data" / "metadata.csv"
DEFAULT_ROOT_DIR = Path(__file__).resolve().parent.parent.parent

@dataclass
class RoadSample:
    """Đại diện cho 1 mẫu dữ liệu ảnh khảo sát mặt đường."""
    sample_id: str
    state: str
    route: str
    split: str
    has_pothole: bool
    has_crack: bool
    shadow_tier: Optional[str]
    shadow_ratio_percent: float
    shadow_overlaps_pothole: bool
    image_bgr: np.ndarray             # Ảnh RGB gốc (H, W, 3)
    lane_mask: np.ndarray             # Mặt nạ làn đường (H, W), uint8: 0 hoặc 255
    pothole_mask: np.ndarray          # Mặt nạ ổ gà ground-truth (H, W), uint8: 0 hoặc 255
    shadow_mask: Optional[np.ndarray] = None  # Mặt nạ bóng (nếu có), uint8: 0 hoặc 255

    @property
    def road_roi(self) -> np.ndarray:
        """
        Trả về ảnh chỉ chứa vùng mặt đường (dựa theo lane_mask).
        Vùng bên ngoài mặt đường (cây cối, lề, trời) được tô đen hoàn toàn.
        """
        roi = np.zeros_like(self.image_bgr)
        valid = (self.lane_mask > 0)
        roi[valid] = self.image_bgr[valid]
        return roi

    @property
    def road_gray(self) -> np.ndarray:
        """Trả về ảnh xám của vùng mặt đường ROI."""
        gray = cv2.cvtColor(self.image_bgr, cv2.COLOR_BGR2GRAY)
        roi_gray = np.zeros_like(gray)
        valid = (self.lane_mask > 0)
        roi_gray[valid] = gray[valid]
        return roi_gray

class RoadDataset:
    """
    Dataset loader phục vụ toàn bộ pipeline nghiên cứu của nhóm.
    
    Ví dụ sử dụng:
        # 1. Load tất cả ảnh có ổ gà thuộc tập DEV để thử nghiệm thuật toán:
        dev_set = RoadDataset(split="dev", only_potholes=True)
        print("Số mẫu DEV:", len(dev_set))
        sample = dev_set[0]
        road_img = sample.road_roi

        # 2. Load ảnh tập EVAL thuộc Tầng 3 (bóng nặng) để đánh giá:
        eval_tier3 = RoadDataset(split="eval", shadow_tier="tier_3", only_potholes=True)
        for sample in eval_tier3:
            ...
    """
    def __init__(
        self,
        split: Optional[str] = None,             # 'dev', 'eval', hoặc None (lấy hết)
        shadow_tier: Optional[str] = None,       # 'tier_1', 'tier_2', 'tier_3', hoặc None
        only_potholes: bool = False,             # Chỉ lấy ảnh có ổ gà
        metadata_path: Optional[Path] = None,
        root_dir: Optional[Path] = None
    ):
        self.root_dir = Path(root_dir) if root_dir else DEFAULT_ROOT_DIR
        self.metadata_path = Path(metadata_path) if metadata_path else DEFAULT_METADATA_PATH

        if not self.metadata_path.exists():
            raise FileNotFoundError(f"Không tìm thấy file metadata tại: {self.metadata_path}")

        df = pd.read_csv(self.metadata_path)

        # Bộ lọc
        if split:
            df = df[df["split"] == split]
        if shadow_tier:
            df = df[df["shadow_tier"] == shadow_tier]
        if only_potholes:
            df = df[df["has_pothole"] == True]

        self.df = df.reset_index(drop=True)

    def __len__(self) -> int:
        return len(self.df)

    def __getitem__(self, idx: int) -> RoadSample:
        row = self.df.iloc[idx]
        sample_id = row["sample_id"]

        # Đường dẫn file
        raw_path = self.root_dir / row["raw_rel_path"]
        lane_path = self.root_dir / row["lane_rel_path"]
        pothole_path = self.root_dir / row["pothole_rel_path"]

        # Đọc ảnh
        image_bgr = cv2.imread(str(raw_path))
        if image_bgr is None:
            raise FileNotFoundError(f"Không thể đọc ảnh: {raw_path}")

        lane_mask = cv2.imread(str(lane_path), cv2.IMREAD_GRAYSCALE)
        pothole_mask = cv2.imread(str(pothole_path), cv2.IMREAD_GRAYSCALE)

        # Đảm bảo mask nhị phân (0 hoặc 255)
        if lane_mask is not None:
            lane_mask = ((lane_mask > 0).astype(np.uint8)) * 255
        else:
            lane_mask = np.zeros(image_bgr.shape[:2], dtype=np.uint8)

        if pothole_mask is not None:
            pothole_mask = ((pothole_mask > 0).astype(np.uint8)) * 255
        else:
            pothole_mask = np.zeros(image_bgr.shape[:2], dtype=np.uint8)

        # Đọc shadow mask nếu có
        shadow_mask = None
        if pd.notna(row.get("shadow_rel_path")) and row.get("shadow_rel_path"):
            sh_path = self.root_dir / row["shadow_rel_path"]
            if sh_path.exists():
                sh_img = cv2.imread(str(sh_path), cv2.IMREAD_GRAYSCALE)
                if sh_img is not None:
                    if sh_img.shape != lane_mask.shape:
                        sh_img = cv2.resize(
                            sh_img,
                            (lane_mask.shape[1], lane_mask.shape[0]),
                            interpolation=cv2.INTER_NEAREST,
                        )
                    shadow_mask = ((sh_img > 0).astype(np.uint8)) * 255

        shadow_tier = str(row["shadow_tier"]) if pd.notna(row.get("shadow_tier")) and row.get("shadow_tier") else None
        shadow_ratio = float(row.get("shadow_ratio_percent", 0.0)) if pd.notna(row.get("shadow_ratio_percent")) else 0.0
        overlaps = bool(row.get("shadow_overlaps_pothole", False)) if pd.notna(row.get("shadow_overlaps_pothole")) else False

        return RoadSample(
            sample_id=sample_id,
            state=str(row["state"]),
            route=str(row["route"]),
            split=str(row["split"]),
            has_pothole=bool(row["has_pothole"]),
            has_crack=bool(row["has_crack"]),
            shadow_tier=shadow_tier,
            shadow_ratio_percent=shadow_ratio,
            shadow_overlaps_pothole=overlaps,
            image_bgr=image_bgr,
            lane_mask=lane_mask,
            pothole_mask=pothole_mask,
            shadow_mask=shadow_mask
        )

    def __iter__(self) -> Iterator[RoadSample]:
        for i in range(len(self)):
            yield self[i]
