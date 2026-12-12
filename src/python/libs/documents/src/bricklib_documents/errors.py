class DocumentError(Exception):
    """
    Base class for document generation errors.
    """


class DocumentSourceError(DocumentError):
    """
    Raised when a document content source cannot be resolved.
    """


class DocumentLayoutError(DocumentError):
    """
    Raised when a document cannot be paginated or laid out.
    """


class DocumentExportError(DocumentError):
    """
    Raised when a paged document cannot be exported.
    """
