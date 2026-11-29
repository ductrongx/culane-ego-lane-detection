# Mẫu bổ sung: bóng che / chạm ổ gà trên ảnh camera gắn trên xe (Task 3)

Bộ DNIT gốc chỉ có **4 ảnh eval có bóng nặng / bóng đè trực tiếp lên ổ gà (`tier_3`)**, khá ít để kiểm định riêng nhóm ổ gà nằm dưới bóng đổ.
Thư mục này chứa **17 ảnh bổ sung (`EXT_IRD_Dash_*`)** tuyển chọn từ nhánh **Dashcam** của bộ dữ liệu công khai **IRD-Dataset** dưới đây — đúng chuẩn miền bài toán trong [`docs/TOPIC.md`](../../docs/TOPIC.md): **ảnh RGB từ camera hành trình gắn trên xe nhìn dọc theo làn đường nhựa khô ban ngày**, đã lọc trực quan từng ảnh và kiểm tra tọa độ GPS (mỗi cặp cách nhau `>= 65 m`, không trùng khung hình liên tiếp), mỗi ảnh đều có bóng đổ thật (lan can cầu, tường chắn, cây ven đường, xe cộ) **phủ trọn hoặc cắt ngang qua ổ gà**.

## Nguồn & giấy phép

| Thuộc tính | **IRD-Dataset — nhánh Dashcam** (17 ảnh, `EXT_IRD_Dash_*`) |
|---|---|
| Tên đầy đủ | *IRD-Dataset: Public Anonymized Multi-Source Iraqi Paved Road Surface Dataset (v1.0.0)* |
| Tác giả | Zainab Jawad Ahmed, Hussein K. Khafaji (UoITC & Uruk University, Baghdad, Iraq, 2026) |
| Nơi tải chính thức | [Zenodo DOI `10.5281/zenodo.21370736`](https://doi.org/10.5281/zenodo.21370736) |
| Giấy phép | **CC BY 4.0** (ghi nguồn tác giả & DOI) |
| Góc máy & độ phân giải | Camera hành trình gắn trên xe nhìn thẳng dọc làn đường phía trước, **3840×2160 (4K UHD)**, đã xóa chữ GPS overlay và ẩn danh biển số |
| Nhãn gốc | Polygon phân đoạn chuẩn YOLO-seg (`labels_polygon/Dash_*.txt`, lớp `3: D40_Pothole`) |
| Loại bóng | Mép bóng sắc cắt đôi ổ gà, bóng dải sọc chéo của lan can cầu, bóng tường/hàng cây ven đường, bóng xe ô tô ngược chiều/đi ngang phủ trọn ổ gà |

Tên file gốc của từng mẫu ghi ở cột `source_file` trong `data/metadata.csv`.

### Các bộ dữ liệu đã rà soát và loại bỏ

| Bộ dữ liệu | Lý do loại (theo giả định miền camera gắn trên xe ở `docs/TOPIC.md` §2.1 & §4) |
|---|---|
| Roboflow `Dataset_90` (`keremberke/pothole-segmentation`, CC BY 4.0) | Ảnh người đi bộ cầm điện thoại chụp cận cảnh mặt đường (`640×640`), nhiều ảnh chụp chúc thẳng từ trên xuống hoặc dính bóng người cầm máy — **sai miền góc nhìn camera gắn trên xe** |
| `TSUrobotics/UAVpotholes` (Springer 2023) | Kết hợp ảnh UAV và ảnh cầm tay chụp dí sát ổ gà (`300×400`–`600×300`), không thấy phối cảnh làn đường phía trước xe |
| `PavementDamagesG-7` (Mendeley `yb65trwbd8.3`) | Camera ZED 2i gắn cản xe nhưng chúc thẳng góc xuống sát mặt nhựa (cận cảnh từ trên xuống, không có đường chân trời/làn đường phía trước như DNIT) |
| `PDD2026` (Mendeley `fgtjn9kjkd.2`, CC BY-NC 3.0) | Ảnh `1024×1024` bị ép tỉ lệ, nhòe chuyển động, nhiều frame trùng và dính giá đỡ/xe máy |
| `Pothole Mix` (`kfth5g2xk3`), `Pothole-600` | Ảnh cắt ROI cận cảnh `400×400`, không có toàn cảnh làn đường; một phần trùng chính bộ DNIT |
| `Pothole Videos` (Mendeley `5bwfg4v4cd`) | Quay thẳng từ trên xuống sát mặt nhựa, nhiều vệt ướt dễ nhầm với bóng |
| `Mapillary Vistas v2.0` (`candylion/mapillary-vistas-v2`) | Yêu cầu tài khoản/cấp quyền truy cập (`gated`), không thể tải tự động không cần khóa |
| `PotCrackSeg / NPO++` | Lưu trữ trên Baidu Pan, không tải tái lập tự động được |
| `RDD2022`, Figshare Dashcam Pothole, `UAPD`, `MahaRoadNet`, `BPID` | Chỉ có nhãn khung chữ nhật (bounding box), không có mặt nạ phân đoạn pixel/polygon |
| Roboflow `farzad/...`, `pydeveloperashish/...` | Ảnh gom từ web chứa watermark (Getty, Shutterstock, iStock) và vũng nước |
| `RTK` (`352×288`), `UNETI-RoadDamage` | Độ phân giải thấp / trời râm hoặc chụp cận thẳng đứng, không có bóng đổ rõ lên ổ gà |

## Cấu trúc mỗi mẫu

```text
<sample_id>/                         vd. EXT_IRD_Dash_0080
  <sample_id>_RAW.jpg       ảnh gốc camera hành trình 3840×2160, giữ nguyên byte
  <sample_id>_POTHOLE.png   mask ổ gà nhị phân (0/255), raster hóa từ polygon lớp D40_Pothole
  <sample_id>_LANE.png      mask mặt đường NHÁP (mô hình hóa cả nhựa nắng & nhựa trong bóng xanh,
                            tự loại bầu trời, cây cối, tường, xe màu) → kiểm tra/tỉa lại trên web
  <sample_id>_SHADOW.png    mask bóng đổ: VẼ TAY bằng công cụ gán nhãn (chưa có cho đến khi vẽ)
```

Trong `data/metadata.csv`: `split = "extra"`, `state = "EXT"`, `route = "IRD"`,
`source = "zenodo_ird_dataset_dashcam_ccby4"`.
Split `extra` tách riêng khỏi `dev`/`eval` để không làm lẫn miền cảm biến với bộ DNIT gốc; lấy dữ liệu qua `RoadDataset(split="extra")`.

## Quy trình tái lập

```bash
# 1. Stream 17 ảnh Dashcam đã chọn từ Zenodo, tạo RAW/POTHOLE/LANE nháp, cập nhật metadata.csv
#    (Cache gọn vào data/raw/external/ird_dataset/; chạy lại không ghi đè LANE/SHADOW đã sửa tay)
python scripts/04_collect_additional_shadow_samples.py

# 2. Mở công cụ gán nhãn, chọn bộ lọc "Ảnh bổ sung (extra)"
python tools/shadow_annotator/app.py      # http://localhost:8501
#    - Lớp BÓNG (SHADOW): vẽ polygon/brush vùng bóng trên MẶT ĐƯỜNG → Ctrl+S
#    - Phím L → lớp MẶT ĐƯỜNG (LANE): tỉa lại mặt đường nếu cần → Ctrl+S
#    Mask tự động lưu đúng kích thước gốc 3840×2160 vào thư mục của mẫu.

# 3. Tính % bóng, cờ bóng-chạm-ổ-gà, tầng bóng → cập nhật metadata.csv
python scripts/03_calculate_tiers_from_masks.py
```

Lưu ý: nếu chạy lại `02_prepare_metadata.py` (tạo mới `metadata.csv` từ đầu), chỉ cần chạy lại bước 1 và bước 3 để nối lại 17 dòng `extra` (các mask đã vẽ trên đĩa vẫn được giữ nguyên).

## Trích dẫn

- Ahmed, Z. J., & Khafaji, H. K. (2026). *IRD-Dataset* (Version 1.0.0) [Data set]. Zenodo. https://doi.org/10.5281/zenodo.21370736 (CC BY 4.0).
