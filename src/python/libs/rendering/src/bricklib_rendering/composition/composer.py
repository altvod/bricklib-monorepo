from __future__ import annotations

import abc

from bricklib_rendering.composition.model import (
    ImageCollageRequest,
    ImageCompositionRequest,
    ImageCompositionResult,
)


class ImageComposer(abc.ABC):
    """
    Base class for 2D raster image composition.
    """

    @abc.abstractmethod
    def compose(
        self,
        request: ImageCompositionRequest,
    ) -> ImageCompositionResult:
        """
        Compose image layers and annotations on a canvas.
        """

    @abc.abstractmethod
    def compose_collage(
        self,
        request: ImageCollageRequest,
    ) -> ImageCompositionResult:
        """
        Compose image tiles into a collage.
        """
