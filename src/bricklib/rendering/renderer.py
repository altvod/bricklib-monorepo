from __future__ import annotations

import abc

from bricklib.rendering.framing import ResolvedOrthographicCameraFrame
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

    def resolve_camera_frame(
        self,
        request: RenderRequest,
    ) -> ResolvedOrthographicCameraFrame:
        """
        Resolve the request's fit camera framing without rendering pixels.
        """
        raise NotImplementedError(
            f"{type(self).__name__} does not support camera frame resolution"
        )
