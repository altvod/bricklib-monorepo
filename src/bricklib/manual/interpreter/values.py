from __future__ import annotations

import abc
import dataclasses
from collections.abc import Mapping
from types import MappingProxyType

from bricklib.assembly.connection_rotation import ConnectionRotation
from bricklib.formula.formula import Formula
from bricklib.geometry.primitives.geometry import Geometry
from bricklib.geometry.primitives.transformation import Transformation
from bricklib.ids.asset_library import ConnectionEnactmentName
from bricklib.manual.dsl.ast import ReferenceExpression
from bricklib.manual.handles import (
    BrickHandle,
    EnactmentHandle,
    PortReference,
    SubassemblyHandle,
)


class ManualDslValue(abc.ABC):
    """
    Base class for runtime values produced while interpreting manual DSL.
    """

    @abc.abstractmethod
    def __init__(self) -> None:
        """
        Initialize a manual DSL runtime value.
        """


@dataclasses.dataclass(frozen=True)
class NoValue(ManualDslValue):
    """
    Runtime placeholder for expressions that intentionally return no value.
    """


@dataclasses.dataclass(frozen=True)
class AssetReferenceValue(ManualDslValue):
    """
    Runtime value wrapping a parsed BAMS asset reference.
    """

    reference: ReferenceExpression


@dataclasses.dataclass(frozen=True)
class FormulaValue(ManualDslValue):
    """
    Runtime value holding raw formula text for later typed resolution.
    """

    formula: Formula


@dataclasses.dataclass(frozen=True)
class StringValue(ManualDslValue):
    """
    Runtime value holding manual DSL string text.
    """

    value: str


@dataclasses.dataclass(frozen=True)
class IntegerValue(ManualDslValue):
    """
    Runtime value holding an integer literal.
    """

    value: int


@dataclasses.dataclass(frozen=True)
class CollectorValue(ManualDslValue):
    """
    Runtime handle for an extendable collector stored in interpreter state.
    """

    id: str

    def __post_init__(self) -> None:
        if not self.id:
            raise ValueError("Manual DSL collector ID cannot be empty")


@dataclasses.dataclass(frozen=True)
class BrickValue(ManualDslValue):
    """
    Runtime value referencing one concrete brick handle.
    """

    brick: BrickHandle


@dataclasses.dataclass(frozen=True)
class BrickSequenceValue(ManualDslValue):
    """
    Runtime value referencing an ordered sequence of concrete brick handles.
    """

    bricks: tuple[BrickHandle, ...]

    def __post_init__(self) -> None:
        object.__setattr__(self, "bricks", tuple(self.bricks))


@dataclasses.dataclass(frozen=True)
class PortValue(ManualDslValue):
    """
    Runtime value referencing one concrete brick connection port.
    """

    port: PortReference


@dataclasses.dataclass(frozen=True)
class ConnectionValue(ManualDslValue):
    """
    Runtime value describing one completed direct connection result.
    """

    base: PortReference
    moving: PortReference
    rotation: ConnectionRotation | None = None


@dataclasses.dataclass(frozen=True)
class SubassemblyValue(ManualDslValue):
    """
    Runtime value referencing one subassembly handle.
    """

    subassembly: SubassemblyHandle


@dataclasses.dataclass(frozen=True)
class EnactmentValue(ManualDslValue):
    """
    Runtime value referencing one connection enactment handle.
    """

    enactment: EnactmentHandle
    base: PortReference
    moving: PortReference
    rotation: ConnectionRotation | None = None
    enactment_name: ConnectionEnactmentName | None = None


@dataclasses.dataclass(frozen=True)
class ConnectionSequenceValue(ManualDslValue):
    """
    Runtime value referencing an ordered sequence of connection results.
    """

    connections: tuple[ConnectionValue, ...]

    def __post_init__(self) -> None:
        object.__setattr__(self, "connections", tuple(self.connections))


@dataclasses.dataclass(frozen=True)
class EnactmentSequenceValue(ManualDslValue):
    """
    Runtime value referencing an ordered sequence of enactment item results.
    """

    enactments: tuple[EnactmentValue, ...]

    def __post_init__(self) -> None:
        object.__setattr__(self, "enactments", tuple(self.enactments))


@dataclasses.dataclass(frozen=True)
class PortSequenceValue(ManualDslValue):
    """
    Runtime value referencing an ordered sequence of port references.
    """

    ports: tuple[PortReference, ...]

    def __post_init__(self) -> None:
        object.__setattr__(self, "ports", tuple(self.ports))


@dataclasses.dataclass(frozen=True)
class RotationSequenceValue(ManualDslValue):
    """
    Runtime value referencing ordered connection rotation choices.
    """

    rotations: tuple[ConnectionRotation | None, ...]

    def __post_init__(self) -> None:
        object.__setattr__(self, "rotations", tuple(self.rotations))


@dataclasses.dataclass(frozen=True)
class BrickIteratorValue(ManualDslValue):
    """
    Runtime cursor over an ordered sequence of concrete brick handles.
    """

    bricks: tuple[BrickHandle, ...]
    next_index: int = 0

    def __post_init__(self) -> None:
        object.__setattr__(self, "bricks", tuple(self.bricks))
        _validate_iterator_cursor(self.next_index, len(self.bricks), "Brick iterator")


@dataclasses.dataclass(frozen=True)
class PortIteratorValue(ManualDslValue):
    """
    Runtime cursor over an ordered sequence of port references.
    """

    ports: tuple[PortReference, ...]
    next_index: int = 0

    def __post_init__(self) -> None:
        object.__setattr__(self, "ports", tuple(self.ports))
        _validate_iterator_cursor(self.next_index, len(self.ports), "Port iterator")


@dataclasses.dataclass(frozen=True)
class ConnectionIteratorValue(ManualDslValue):
    """
    Runtime cursor over an ordered sequence of connection results.
    """

    connections: tuple[ConnectionValue, ...]
    next_index: int = 0

    def __post_init__(self) -> None:
        object.__setattr__(self, "connections", tuple(self.connections))
        _validate_iterator_cursor(
            self.next_index,
            len(self.connections),
            "Connection iterator",
        )


@dataclasses.dataclass(frozen=True)
class EnactmentIteratorValue(ManualDslValue):
    """
    Runtime cursor over an ordered sequence of enactment item results.
    """

    enactments: tuple[EnactmentValue, ...]
    next_index: int = 0

    def __post_init__(self) -> None:
        object.__setattr__(self, "enactments", tuple(self.enactments))
        _validate_iterator_cursor(
            self.next_index,
            len(self.enactments),
            "Enactment iterator",
        )


@dataclasses.dataclass(frozen=True)
class RotationIteratorValue(ManualDslValue):
    """
    Runtime cursor over ordered connection rotation choices.
    """

    rotations: tuple[ConnectionRotation | None, ...]
    next_index: int = 0

    def __post_init__(self) -> None:
        object.__setattr__(self, "rotations", tuple(self.rotations))
        _validate_iterator_cursor(
            self.next_index,
            len(self.rotations),
            "Rotation iterator",
        )


@dataclasses.dataclass(frozen=True)
class MultiConnectionValue(ManualDslValue):
    """
    Runtime value describing a grouped direct connection result.
    """

    items: tuple[ConnectionValue, ...]
    variables: Mapping[str, ConnectionValue]

    def __post_init__(self) -> None:
        object.__setattr__(self, "items", tuple(self.items))
        object.__setattr__(self, "variables", MappingProxyType(dict(self.variables)))


@dataclasses.dataclass(frozen=True)
class MultiEnactmentValue(ManualDslValue):
    """
    Runtime value describing a grouped connection enactment result.
    """

    enactment: EnactmentHandle
    items: tuple[EnactmentValue, ...]
    variables: Mapping[str, EnactmentValue]

    def __post_init__(self) -> None:
        object.__setattr__(self, "items", tuple(self.items))
        object.__setattr__(self, "variables", MappingProxyType(dict(self.variables)))


@dataclasses.dataclass(frozen=True)
class SubassemblySequenceValue(ManualDslValue):
    """
    Runtime value referencing an ordered sequence of subassemblies.
    """

    subassemblies: tuple[SubassemblyHandle, ...]

    def __post_init__(self) -> None:
        object.__setattr__(self, "subassemblies", tuple(self.subassemblies))


@dataclasses.dataclass(frozen=True)
class SubassemblyIteratorValue(ManualDslValue):
    """
    Runtime cursor over an ordered sequence of subassemblies.
    """

    subassemblies: tuple[SubassemblyHandle, ...]
    next_index: int = 0

    def __post_init__(self) -> None:
        object.__setattr__(self, "subassemblies", tuple(self.subassemblies))
        _validate_iterator_cursor(
            self.next_index,
            len(self.subassemblies),
            "Subassembly iterator",
        )


@dataclasses.dataclass(frozen=True)
class StepValue(ManualDslValue):
    """
    Runtime value exposing variables captured at the end of a manual step.
    """

    name: str
    variables: Mapping[str, ManualDslValue]

    def __post_init__(self) -> None:
        if not self.name:
            raise ValueError("Manual DSL step value name cannot be empty")

        object.__setattr__(self, "variables", MappingProxyType(dict(self.variables)))


@dataclasses.dataclass(frozen=True)
class StepSequenceValue(ManualDslValue):
    """
    Runtime value exposing the already interpreted manual steps.
    """

    steps: tuple[StepValue, ...]

    def __post_init__(self) -> None:
        object.__setattr__(self, "steps", tuple(self.steps))


@dataclasses.dataclass(frozen=True)
class StepIteratorValue(ManualDslValue):
    """
    Runtime cursor over already interpreted manual steps.
    """

    steps: tuple[StepValue, ...]
    next_index: int = 0

    def __post_init__(self) -> None:
        object.__setattr__(self, "steps", tuple(self.steps))
        _validate_iterator_cursor(self.next_index, len(self.steps), "Step iterator")


@dataclasses.dataclass(frozen=True)
class GeometryValue(ManualDslValue):
    """
    Runtime value wrapping an evaluated geometry primitive.
    """

    geometry: Geometry


@dataclasses.dataclass(frozen=True)
class TransformationValue(ManualDslValue):
    """
    Runtime value wrapping an evaluated geometry transformation.
    """

    transformation: Transformation


@dataclasses.dataclass(frozen=True)
class ConnectionRotationValue(ManualDslValue):
    """
    Runtime value wrapping a connection rotation choice.
    """

    rotation: ConnectionRotation


def _validate_iterator_cursor(index: int, length: int, label: str) -> None:
    if index < 0:
        raise ValueError(f"{label} cursor cannot be negative")
    if index > length:
        raise ValueError(f"{label} cursor cannot exceed sequence length")
