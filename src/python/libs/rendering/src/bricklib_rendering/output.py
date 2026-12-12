from __future__ import annotations

import abc
import dataclasses
import decimal

from bricklib_core.geometry.primitives.quantity import Distance, DistanceUnit
from bricklib_rendering.errors import InvalidRenderOutputError


@dataclasses.dataclass(frozen=True)
class ImageSize:
    """
    Image dimensions in pixels.
    """

    width_px: int
    height_px: int

    def __post_init__(self) -> None:
        if self.width_px <= 0 or self.height_px <= 0:
            raise InvalidRenderOutputError("Image dimensions must be positive")


@dataclasses.dataclass(frozen=True)
class PhysicalSize:
    """
    Physical output dimensions.
    """

    width: Distance
    height: Distance


@dataclasses.dataclass(frozen=True)
class OutputResolution:
    """
    Pixel density for physical output.
    """

    dpi: int

    def __post_init__(self) -> None:
        if self.dpi <= 0:
            raise InvalidRenderOutputError("Output resolution must be positive")


@dataclasses.dataclass(frozen=True)
class PixelPadding:
    """
    Output padding measured in pixels.
    """

    top_px: int
    right_px: int
    bottom_px: int
    left_px: int

    def __post_init__(self) -> None:
        if min(self.top_px, self.right_px, self.bottom_px, self.left_px) < 0:
            raise InvalidRenderOutputError("Pixel padding cannot be negative")

    @classmethod
    def zero(cls) -> PixelPadding:
        """
        Create zero pixel padding.
        """
        return cls(0, 0, 0, 0)


@dataclasses.dataclass(frozen=True)
class PhysicalPadding:
    """
    Output padding measured in physical units.
    """

    top: Distance
    right: Distance
    bottom: Distance
    left: Distance

    @classmethod
    def zero(cls) -> PhysicalPadding:
        """
        Create zero physical padding.
        """
        zero = Distance(decimal.Decimal("0"), DistanceUnit.MILLIMETERS)
        return cls(zero, zero, zero, zero)


@dataclasses.dataclass(frozen=True)
class ResolvedRenderOutput:
    """
    Pixel and physical output metadata resolved from a render output.
    """

    pixel_size: ImageSize
    pixel_padding: PixelPadding
    physical_size: PhysicalSize | None = None
    resolution: OutputResolution | None = None


class RenderOutput(abc.ABC):
    """
    Base class for render output sizing modes.
    """

    @abc.abstractmethod
    def resolve(self) -> ResolvedRenderOutput:
        """
        Resolve output sizing and padding to concrete pixel metadata.
        """


@dataclasses.dataclass(frozen=True)
class PixelRenderOutput(RenderOutput):
    """
    Render output defined directly in pixels.
    """

    size: ImageSize
    padding: PixelPadding = dataclasses.field(default_factory=PixelPadding.zero)

    def resolve(self) -> ResolvedRenderOutput:
        """
        Resolve pixel output without physical metadata.
        """
        return ResolvedRenderOutput(
            pixel_size=self.size,
            pixel_padding=self.padding,
        )


@dataclasses.dataclass(frozen=True)
class PhysicalRenderOutput(RenderOutput):
    """
    Render output defined by physical size and pixel density.
    """

    size: PhysicalSize
    resolution: OutputResolution
    padding: PhysicalPadding = dataclasses.field(default_factory=PhysicalPadding.zero)

    def resolve(self) -> ResolvedRenderOutput:
        """
        Resolve physical output to pixel dimensions and pixel padding.
        """
        return ResolvedRenderOutput(
            pixel_size=ImageSize(
                width_px=_physical_number_to_pixels(self.size.width, self.resolution),
                height_px=_physical_number_to_pixels(self.size.height, self.resolution),
            ),
            pixel_padding=PixelPadding(
                top_px=_physical_number_to_pixels(self.padding.top, self.resolution),
                right_px=_physical_number_to_pixels(
                    self.padding.right,
                    self.resolution,
                ),
                bottom_px=_physical_number_to_pixels(
                    self.padding.bottom,
                    self.resolution,
                ),
                left_px=_physical_number_to_pixels(self.padding.left, self.resolution),
            ),
            physical_size=self.size,
            resolution=self.resolution,
        )


def _physical_number_to_pixels(value: Distance, resolution: OutputResolution) -> int:
    inches = _physical_number_to_inches(value)
    return int((inches * decimal.Decimal(resolution.dpi)).to_integral_value())


def _physical_number_to_inches(value: Distance) -> decimal.Decimal:
    if value.value < 0:
        raise InvalidRenderOutputError("Physical output values cannot be negative")

    if value.unit == DistanceUnit.MILLIMETERS:
        return value.value / decimal.Decimal("25.4")

    if value.unit == DistanceUnit.METERS:
        return value.value * decimal.Decimal("1000") / decimal.Decimal("25.4")

    raise InvalidRenderOutputError(
        f"Physical output values must use length units, got {value.unit.name}"
    )
