from __future__ import annotations

import abc
import dataclasses

from bricklib.manual.assembly_parts import AssemblyPartName
from bricklib.manual.buffer import BufferedBrickItem
from bricklib.manual.output import BufferView
from bricklib.manual.requests import (
    AssemblyPartMultiplicationStepOutputRequest,
    AssemblyPartStepOutputRequest,
    BufferStepOutputRequest,
    NoStepOutputRequest,
    StepOutputRequest,
)


class ManualStepOutputSpec(abc.ABC):
    """
    Base class for script-level manual step output declarations.
    """

    @abc.abstractmethod
    def to_processor_request(self) -> StepOutputRequest:
        """
        Convert this script output declaration to a processor request.
        """


@dataclasses.dataclass(frozen=True)
class NoManualStepOutputSpec(ManualStepOutputSpec):
    """
    Declares that a script step intentionally produces no visible output.
    """

    def to_processor_request(self) -> StepOutputRequest:
        """
        Convert this declaration to a no-output processor request.
        """
        return NoStepOutputRequest()


@dataclasses.dataclass(frozen=True)
class AssemblyPartManualStepOutputSpec(ManualStepOutputSpec):
    """
    Declares output that renders one named assembly part.
    """

    assembly_part_name: AssemblyPartName

    def to_processor_request(self) -> StepOutputRequest:
        """
        Convert this declaration to an assembly-part processor request.
        """
        return AssemblyPartStepOutputRequest(self.assembly_part_name)


@dataclasses.dataclass(frozen=True)
class AssemblyPartMultiplicationManualStepOutputSpec(ManualStepOutputSpec):
    """
    Declares output for the active assembly-part multiplication slot.
    """

    def to_processor_request(self) -> StepOutputRequest:
        """
        Convert this declaration to an assembly-part multiplication request.
        """
        return AssemblyPartMultiplicationStepOutputRequest()


@dataclasses.dataclass(frozen=True)
class BufferManualStepOutputSpec(ManualStepOutputSpec):
    """
    Declares output that renders the current manual brick buffer.
    """

    view: BufferView
    items_override: tuple[BufferedBrickItem, ...] | None = None

    def __post_init__(self) -> None:
        if self.items_override is not None:
            object.__setattr__(
                self,
                "items_override",
                tuple(self.items_override),
            )

    def to_processor_request(self) -> StepOutputRequest:
        """
        Convert this declaration to a buffer output processor request.
        """
        return BufferStepOutputRequest(
            view=self.view,
            items_override=self.items_override,
        )
