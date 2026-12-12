from __future__ import annotations

import dataclasses

from bricklib_rendering.output import ImageSize, OutputResolution, PhysicalSize


@dataclasses.dataclass(frozen=True)
class RenderResult:
    """
    Rendered image bytes plus pixel and optional physical metadata.
    """

    image: bytes
    mime_type: str
    pixel_size: ImageSize
    physical_size: PhysicalSize | None = None
    resolution: OutputResolution | None = None
