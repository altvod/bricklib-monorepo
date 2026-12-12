from bricklib_manuals.dsl.errors import ManualDslError


class ManualDslInterpretationError(ManualDslError):
    """
    Base class for manual DSL interpretation failures.
    """


class UnknownManualDslVariableError(ManualDslInterpretationError):
    """
    Raised when a manual DSL variable cannot be resolved.
    """


class UnknownManualDslFunctionError(ManualDslInterpretationError):
    """
    Raised when a manual DSL function name cannot be resolved.
    """


class InvalidManualDslValueError(ManualDslInterpretationError):
    """
    Raised when a manual DSL expression produces an invalid value type.
    """


class InvalidManualDslCallError(ManualDslInterpretationError):
    """
    Raised when a manual DSL function call has invalid arguments.
    """
