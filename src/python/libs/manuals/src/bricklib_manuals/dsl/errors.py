class ManualDslError(Exception):
    """
    Base class for manual DSL errors.
    """


class ManualDslParseError(ManualDslError):
    """
    Raised when manual DSL source cannot be parsed into syntax nodes.
    """
