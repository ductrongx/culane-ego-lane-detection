# Mẫu bổ sung: bóng che / chạm ổ gà (Task 3)

Bộ DNIT gốc chỉ có **3 ảnh eval có bóng đè lên ổ gà**, quá ít để đánh giá tầng bóng nặng (tier_3).
Thư mục này hiện chứa **50 ảnh bổ sung** từ 3 bộ dữ liệu công khai dưới đây, đã lọc bằng mắt và kiểm tra chống trùng (dHash): mỗi ảnh là mặt đường nhựa khô ban ngày, có bóng cây / nhà / xe / cột điện / người **phủ hoặc chạm** ổ gà.

## Nguồn & giấy phép

| | **Roboflow Dataset_90** (27 ảnh, `EXT_KRM_*`) | **TSUrobotics UAVpotholes** (20 ảnh, `EXT_TSU_*`) | **PavementDamagesG-7** (3 ảnh, `EXT_G7_*`) |
|---|---|---|---|
| Tên đầy đủ | *Pothole Detection – Dataset_90 (v4)* | *UAVpotholes* (Tarleton State Univ., Springer 2023) | *PavementDamagesG-7* (Cali, Colombia, *Results in Engineering* 2026) |
| Nơi tải | [HF mirror keremberke](https://huggingface.co/datasets/keremberke/pothole-segmentation), gốc [Roboflow](https://universe.roboflow.com/imacs-pothole-detection-wo8mu/pothole-detection-irkz9) | [GitHub Release v1.0](https://github.com/TSUrobotics/UAVpotholes/releases/tag/v1.0) | [Mendeley Data `yb65trwbd8.3`](https://doi.org/10.17632/yb65trwbd8.3) |
| Giấy phép | **CC BY 4.0** (ghi nguồn) | Công khai học thuật (GitHub / Springer) | **CC BY 4.0** (ghi nguồn) |
| Ảnh | Điện thoại chụp mặt đường, 640×640 | Mặt đường thực tế (góc rộng & trung), 300×400 – 600×300 | Camera hành trình stereo trên xe, 1920×1080 |
| Nhãn gốc | Polygon COCO, 1 lớp pothole | Polygon YOLO-seg, 1 lớp pothole | Semantic mask pixel-wise (`Pothole`: RGB 42, 125, 209) |
| Loại bóng | Bóng lá lốm đốm, bóng thân cây, bóng người, bóng cột điện | Bóng cây tán dày/thưa, bóng tòa nhà, bóng xe, bóng râm toàn ổ gà | Bóng cây/mái che vắt ngang và phủ một phần ổ gà |

Tên file gốc của từng mẫu ghi ở cột `source_file` trong `data/metadata.csv`.

### Các bộ đã xem xét và loại

| Bộ | Lý do loại |
|---|---|
| PDD2026 (Mendeley `fgtjn9kjkd.2`, CC BY-NC 3.0) | Ảnh 1024×1024 bị ép tỉ lệ ngang, nhiều frame trùng nhau/nhòe chuyển động, nhiều mẫu bóng không che ổ gà hoặc dính bóng giá đỡ/xe máy và lề đất khó tách LANE |
| Pothole Mix (Mendeley kfth5g2xk3), Pothole-600 | Chỉ có ảnh cắt cận cảnh 400×400, không thấy lề đường, không có bóng. Một phần lấy chính từ bộ DNIT của mình |
| Pothole Videos (Mendeley 5bwfg4v4cd, CC BY 4.0) | Quay thẳng từ trên xuống, chỉ ~13/619 video có bóng chạm ổ gà, nhiều vệt ướt dễ nhầm với bóng. Có thể dùng làm dự phòng |
| Roboflow `farzad/pothole_segmentation_yolov8` (780 ảnh) | Chủ yếu ảnh stock có watermark (Getty, Fotolia…) đã qua augmentation. Chỉ ~4 cảnh có bóng |
| `pydeveloperashish/PotHole-Image-Segmentation-Using-Mask-RCNN` | Ảnh gom từ web chứa watermark (Shutterstock, iStock, Alamy) và nhiều vũng nước |
| HF `robiulhasanjisan88/road-pothole-segmentation` | 2.046 ảnh nhưng toàn bộ nhãn `segmentation` rỗng |
| HF `hf-vision/...`, `Jarvis-JR/...`, `Miller-2704/...`, `adhisetiawan/...`, `08freyza/...` | Bản sao của Dataset_90 |
| RTK (`352×288`), UNETI-RoadDamage (167 ảnh `o_ga`) | Ảnh độ phân giải thấp / trời râm hoặc chụp cận thẳng từ trên xuống, hầu như không có bóng đổ rõ rệt lên ổ gà |
| UAPD, MahaRoadNet, BPID, `rupesh002` | Chỉ có bounding box (không có mask phân đoạn ổ gà) |
| FuturePave `PaveSeg` (preview), `Kuerser/road-distress-seg` | Ảnh xám ít ổ gà / không có lớp pothole |
| Pavementscapes | Link Google Drive đã chết (404) |

## Cấu trúc mỗi mẫu

```
<sample_id>/                         vd. EXT_KRM_train_img0045, EXT_TSU_train_potholes145, EXT_G7_152334
  <sample_id>_RAW.jpg|.png  ảnh gốc, giữ nguyên byte
  <sample_id>_POTHOLE.png   mask ổ gà, raster hóa từ nhãn gốc (0/255)
  <sample_id>_LANE.png      mask mặt đường: bản NHÁP tự động (bỏ cỏ/cây theo HSV) → phải kiểm tra & sửa tay
  <sample_id>_SHADOW.png    mask bóng đổ: VẼ TAY bằng công cụ gán nhãn (chưa có cho đến khi vẽ)
```

Trong `metadata.csv`: `split = "extra"`, `state = "EXT"`, `route` ∈ `{"KRM", "TSU", "G7"}`,
`source` ∈ `{"roboflow_pothole_dataset90_ccby4", "tsurobotics_uavpotholes_springer2023", "mendeley_pavement_damages_g7_2026"}`.
Split `extra` tách riêng khỏi `dev`/`eval` vì ảnh khác miền so với DNIT. Nhóm sẽ quyết định có gộp vào
tầng đánh giá hay không. Lấy dữ liệu: `RoadDataset(split="extra")`, lọc theo cột `source` nếu cần.

## Quy trình (tái lập được)

```bash
# 1. Tải ảnh đã chọn, tạo RAW/POTHOLE/LANE nháp, thêm dòng vào metadata.csv
#    Chạy lại không ghi đè LANE/SHADOW đã sửa tay.
python scripts/04_collect_additional_shadow_samples.py
#    Hoặc chạy riêng từng nguồn: --sources keremberke tsu_uav pavement_g7

# 2. Mở công cụ gán nhãn, chọn bộ lọc "Ảnh bổ sung (extra)"
python tools/shadow_annotator/app.py      # http://localhost:8501
#    - Lớp BÓNG (SHADOW): vẽ polygon/brush vùng bóng trên MẶT ĐƯỜNG → Ctrl+S
#    - Phím L → lớp MẶT ĐƯỜNG (LANE): sửa mặt đường (bỏ lề, xe, người...) → Ctrl+S
#    Mask lưu đúng kích thước ảnh gốc vào thư mục của mẫu.

# 3. Tính % bóng, cờ bóng-chạm-ổ-gà, tầng bóng → cập nhật metadata.csv
python scripts/03_calculate_tiers_from_masks.py
```

Lưu ý: chạy lại `02_prepare_metadata.py` sẽ tạo `metadata.csv` mới và **mất các dòng extra**.
Khi đó chạy lại bước 1 và bước 3. Các mask đã vẽ vẫn còn trên đĩa.
Danh sách ảnh đã chọn kèm ghi chú loại bóng nằm ở `KRM_SELECTED`, `TSU_SELECTED`, `G7_SELECTED` trong script bước 1
và ở cột `notes` của metadata.

## Trích dẫn

- Pothole Detection – Dataset_90 v4, Roboflow Universe (imacs-pothole-detection), 2023 (CC BY 4.0).
- TSUrobotics, *UAVpotholes* v1.0, Tarleton State University (Springer, 2023).
- *PavementDamagesG-7*, Mendeley Data `10.17632/yb65trwbd8.3` (*Results in Engineering*, 2026, CC BY 4.0).
