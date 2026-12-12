class RenderingError(Exception):
    """
    Base class for rendering errors.
    """


class InvalidRenderOutputError(RenderingError):
    """
    Raised when render output sizing or padding is invalid.
    """


class UnknownRenderObjectError(RenderingError):
    """
    Raised when a requested render object ID is not present in the scene.
    """


class MissingRenderDependencyError(RenderingError):
    """
    Raised when a concrete rendering backend dependency is not installed.
    """


class ModelLoadError(RenderingError):
    """
    Raised when a renderer cannot load a referenced model.
    """


class RenderBackendError(RenderingError):
    """
    Raised when a concrete rendering backend fails while rendering.
    """


class UnevaluatedRenderGeometryError(RenderingError):
    """
    Raised when renderer input contains unevaluated geometry expressions.
    """


class UnsupportedRenderGeometryError(RenderingError):
    """
    Raised when a renderer cannot interpret a geometry primitive.
    """


class UnsupportedRenderMaterialError(RenderingError):
    """
    Raised when a renderer cannot interpret a material or materialization.
    """


class UnsupportedRenderFramingError(RenderingError):
    """
    Raised when a renderer cannot apply the requested camera framing.
    """
