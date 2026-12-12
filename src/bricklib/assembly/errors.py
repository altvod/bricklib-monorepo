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


class DuplicateSubassemblyError(AssemblyError):
    """
    Raised when a subassembly ID is reused.
    """


class UnknownSubassemblyError(AssemblyError):
    """
    Raised when a subassembly ID is not registered.
    """


class AlreadyPlacedBrickError(AssemblyError):
    """
    Raised when placing a brick that already belongs to a subassembly.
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


class DuplicateEnactmentError(AssemblyError):
    """
    Raised when an active connection enactment ID is reused.
    """


class UnknownEnactmentError(AssemblyError):
    """
    Raised when an active connection enactment ID is unknown.
    """


class MissingConnectionEnactmentError(AssemblyError):
    """
    Raised when an enacted placement cannot resolve a port-pair enactment.
    """


class InvalidConnectionEnactmentMotionError(AssemblyError):
    """
    Raised when a resolved port-pair enactment cannot provide motion steps.
    """


class AmbiguousConnectionEnactmentError(AssemblyError):
    """
    Raised when an enacted placement resolves multiple port-pair enactments.
    """


class IncompatibleConnectionError(AssemblyError):
    """
    Raised when two connection ports cannot be connected.
    """


class InvalidSubassemblyConnectionError(AssemblyError):
    """
    Raised when two subassemblies cannot be connected.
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
