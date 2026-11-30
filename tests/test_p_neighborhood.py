import numpy as np
import pytest

from pothole_shadow.proposed import PROPOSED, p_neighborhood


def _textured_image(seed=0, h=240, w=320):
    """Ảnh xám nhiễu nhẹ + một mảng nhám mạnh (giả ổ gà) để các biến thể P có gì để tô."""
    rng = np.random.default_rng(seed)
    gray = 120 + rng.normal(0, 2, (h, w))
    gray[100:160, 120:200] += rng.normal(0, 40, (60, 80))
    rgb = np.repeat(np.clip(gray, 0, 255).astype(np.uint8)[..., None], 3, axis=2)
    return rgb, np.full((h, w), 255, np.uint8)


def test_and_subset_row_subset_or():
    """Hậu xử lý đơn điệu ⇒ P_and ⊆ P_row ⊆ P_or (VÀ chặt hơn, HOẶC lỏng hơn điều kiện theo hàng)."""
    rgb, lane = _textured_image()
    m_and, m_row, m_or = (PROPOSED[n](rgb, lane) for n in ("P_and", "P_row", "P_or"))
    assert m_or.any()
    assert not (m_and & ~m_row).any()
    assert not (m_row & ~m_or).any()


def test_unknown_neighborhood_raises():
    rgb, lane = _textured_image()
    with pytest.raises(ValueError):
        p_neighborhood(rgb, lane, "diag")
