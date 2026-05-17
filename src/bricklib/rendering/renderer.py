from __future__ import annotations

import abc

from bricklib.rendering.result import RenderResult
from bricklib.rendering.scene import RenderRequest


class Renderer(abc.ABC):
    """
    Abstract base class for rendering backends.
    """

    @abc.abstractmethod
    def render(self, request: RenderRequest) -> RenderResult:
        """
        Render a scene according to the given request.
        """
