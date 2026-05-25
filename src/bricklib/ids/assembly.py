from __future__ import annotations

import dataclasses


@dataclasses.dataclass(frozen=True)
class BrickInstanceId:
    """
    Identifies one concrete brick occurrence in an assembly.
    """

    value: str


@dataclasses.dataclass(frozen=True)
class AssemblyPartId:
    """
    Identifies a named group of placed brick instances.
    """

    value: str


@dataclasses.dataclass(frozen=True)
class AssemblyEnactmentId:
    """
    Identifies one active connection enactment in an assembly run.
    """

    value: str
