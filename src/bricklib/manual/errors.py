class ManualError(Exception):
    """
    Base class for manual instruction-layer errors.
    """


class DuplicateBrickReferenceError(ManualError):
    """
    Raised when a manual brick name is bound more than once.
    """


class UnknownBrickReferenceError(ManualError):
    """
    Raised when a manual brick reference cannot be resolved.
    """


class DuplicateAssemblyPartNameError(ManualError):
    """
    Raised when a manual assembly part name is bound more than once.
    """


class UnknownAssemblyPartNameError(ManualError):
    """
    Raised when a manual assembly part name cannot be resolved.
    """


class InvalidAssemblyPartNameError(ManualError):
    """
    Raised when a manual assembly part name is malformed.
    """


class InvalidBrickReferenceError(ManualError):
    """
    Raised when a manual brick reference is malformed.
    """


class InvalidManualStepError(ManualError):
    """
    Raised when a manual step lifecycle operation is invalid.
    """


class InvalidBufferQuantityError(ManualError):
    """
    Raised when a buffer operation receives an invalid brick count.
    """


class InsufficientBufferedBricksError(ManualError):
    """
    Raised when a buffer cannot provide the requested brick count.
    """


class EmptySlotError(ManualError):
    """
    Raised when reading or consuming an empty manual slot.
    """


class OccupiedSlotError(ManualError):
    """
    Raised when writing to a manual slot that already contains a value.
    """
