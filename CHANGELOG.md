# Changelog

## [Unreleased]

### Added
- `lab2/5B-region_growing.py`: Region Growing (4-connectivity, stack/queue) với ngưỡng `T` so với trung bình vùng `mu` được cập nhật liên tục.
- Log giá trị `mu` theo số pixel `N` (`--log-every`, mặc định 200) và xuất mask + overlay của kết quả segmentation.
- Test thuật toán trên ma trận 8x8 (so sánh với `cv2.floodFill` FIXED_RANGE) và trên ảnh `lab2/anh/5B-region_growing/img01-5B.jpg`.
