import numpy as np

from pothole_shadow.proposed import row_relative


def test_row_relative_removes_vertical_gradient_and_keeps_outlier():
    sw = np.tile(np.linspace(0.02, 0.06, 200, dtype=np.float32)[:, None], (1, 100))  # nhám tăng dần xuống dưới
    sw[150, 50] = 0.5                                                                 # một điểm nhám bất thường
    r = row_relative(sw, np.ones_like(sw, bool), smooth=1.0)
    assert abs(r[10, 10] - 1) < 0.05 and abs(r[190, 10] - 1) < 0.05                  # mặt đường lành ≈ 1 ở mọi khoảng cách
    assert r[150, 50] > 5
