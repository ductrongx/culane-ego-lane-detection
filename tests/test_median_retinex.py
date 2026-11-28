import numpy as np

from pothole_shadow.proposed import local_std, median_retinex


def test_median_retinex_kills_shadow_step_but_keeps_texture():
    rng = np.random.default_rng(0)
    img = np.full((200, 200), 150, np.uint8)
    img[:, 100:] = 60                                                   # viền bóng sắc (k = 0.4)
    img[150:180, 20:50] = rng.integers(60, 200, (30, 30)).astype(np.uint8)  # "ổ gà" nhám, ngoài nắng
    valid = np.ones_like(img, bool)
    sw = local_std(median_retinex(img, 31), valid, 31)
    assert sw[50, 100] < 0.05          # ngay trên viền bóng: gần như không còn "nhám"
    assert sw[165, 35] > 0.2           # ổ gà vẫn nhám
