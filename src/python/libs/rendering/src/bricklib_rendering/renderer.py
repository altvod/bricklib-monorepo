from __future__ import annotations

import abc

from bricklib_rendering.framing import ResolvedOrthographicCameraFrame
from bricklib_rendering.incremental import RenderSceneDelta
from bricklib_rendering.result import RenderResult
from bricklib_rendering.scene import RenderRequest


class RendererSession(abc.ABC):
    """
    Stateful renderer session that can be advanced with scene deltas.
    """

    @abc.abstractmethod
    def apply(self, delta: RenderSceneDelta) -> None:
        """
        Advance the session to the delta's request state.
        """

    @abc.abstractmethod
    def render(self) -> RenderResult:
        """
        Render the current session state.
        """

    def close(self) -> None:
        """
        Release session resources.
        """
        return None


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

    def begin_session(self, request: RenderRequest) -> RendererSession:
        """
        Begin a stateful rendering session.
        """
        return StatelessRendererSession(self, request)


class StatelessRendererSession(RendererSession):
    """
    Compatibility session that renders each full request independently.
    """

    def __init__(self, renderer: Renderer, request: RenderRequest) -> None:
        self._renderer = renderer
        self._request = request

    def apply(self, delta: RenderSceneDelta) -> None:
        """
        Store the latest full request for stateless rendering.
        """
        self._request = delta.request

    def render(self) -> RenderResult:
        """
        Render the latest full request through the wrapped renderer.
        """
        return self._renderer.render(self._request)
