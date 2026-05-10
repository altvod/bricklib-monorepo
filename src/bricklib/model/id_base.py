import dataclasses


@dataclasses.dataclass(frozen=True)
class IdBase:
    """
    Base class for model IDs.
    """

    value: str
