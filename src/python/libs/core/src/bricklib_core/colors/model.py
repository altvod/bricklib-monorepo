from __future__ import annotations

import dataclasses


@dataclasses.dataclass(frozen=True)
class RgbColor:
    """
    RGB color with float channels in the 0..1 range.
    """

    red: float
    green: float
    blue: float


@dataclasses.dataclass(frozen=True)
class RgbaColor:
    """
    RGBA color with float channels in the 0..1 range.
    """

    red: float
    green: float
    blue: float
    alpha: float = 1.0


def rgb_with_alpha(color: RgbColor, alpha: float) -> RgbaColor:
    """
    Return an RGBA color using the RGB channels from ``color``.
    """
    return RgbaColor(color.red, color.green, color.blue, alpha)
