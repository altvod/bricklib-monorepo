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
