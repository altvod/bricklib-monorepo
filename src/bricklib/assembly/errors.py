class AssemblyError(Exception):
    """
    Base class for assembly-domain errors.
    """


class DuplicateBrickInstanceError(AssemblyError):
    """
    Raised when a brick instance ID is reused.
    """


class UnknownBrickInstanceError(AssemblyError):
    """
    Raised when a brick instance ID is not registered.
    """


class DuplicateAssemblyPartError(AssemblyError):
    """
    Raised when an assembly part ID is reused.
    """


class UnknownAssemblyPartError(AssemblyError):
    """
    Raised when an assembly part ID is not registered.
    """


class AlreadyPlacedBrickError(AssemblyError):
    """
    Raised when placing a brick that already belongs to an assembly part.
    """


class UnplacedBrickError(AssemblyError):
    """
    Raised when an operation requires a brick to already be placed.
    """


class UnknownConnectionError(AssemblyError):
    """
    Raised when a named brick connection cannot be found.
    """


class OccupiedConnectionError(AssemblyError):
    """
    Raised when a connection is already occupied.
    """


class IncompatibleConnectionError(AssemblyError):
    """
    Raised when two connection ports cannot be connected.
    """


class InvalidConnectionRotationError(AssemblyError):
    """
    Raised when a connection rotation does not match the port symmetry.
    """


class UnevaluatedGeometryError(AssemblyError):
    """
    Raised when assembly placement receives symbolic, unevaluated geometry.
    """


class UnsupportedPlacementError(AssemblyError):
    """
    Raised when a placement type is recognized but not yet supported.
    """
