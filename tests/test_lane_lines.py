import numpy as np

from pothole_shadow.core.lane_lines import hough_line_mask


def test_hough_finds_painted_line_and_ignores_blob():
    img = np.full((300, 400, 3), 90, np.uint8)
    img[:, 195:205] = 230                                   # vạch sơn dọc, dài 300 px
    yy, xx = np.ogrid[:300, :400]
    img[(yy - 150) ** 2 + (xx - 80) ** 2 < 30 ** 2] = 40   # "ổ gà" tròn tối
    m = hough_line_mask(img, np.full((300, 400), 255, np.uint8))
    assert m[150, 200]                                      # vạch bị phủ
    assert not m[150, 80]                                   # tâm ổ gà không bị phủ
