import numpy as np

from pothole_shadow.proposed.region_filter import keep_regions, region_features


def test_region_features_separate_blob_from_strip():
    road = np.ones((200, 200), bool)
    cand = np.zeros_like(road)
    yy, xx = np.ogrid[:200, :200]
    cand[(yy - 60) ** 2 + (xx - 60) ** 2 < 25 ** 2] = True     # "ổ gà" tròn
    cand[150:156, 20:190] = True                                # dải mảnh (vạch / viền bóng)
    sw = np.where(cand, 0.2, 0.04).astype(np.float32)
    lg = np.where(cand, 4.0, 5.0).astype(np.float32)            # vùng ứng viên tối hơn
    labels, df = region_features(cand, sw, lg, road)
    blob = df.sort_values("elongation").iloc[0]
    strip = df.sort_values("elongation").iloc[-1]
    assert blob.elongation < 1.3 and blob.solidity > 0.9
    assert strip.elongation > 10
    assert (df.rough_contrast > 4).all() and (df.darkness < -0.9).all()
    assert keep_regions(labels, [int(strip.region)]).sum() == 6 * 170
