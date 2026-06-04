from __future__ import annotations

import abc
import dataclasses

from bricklib.manual.buffer import BufferedBrickItem
from bricklib.manual.handles import SubassemblyHandle, SubassemblyRepetitionHandle
from bricklib.manual.output import BufferView
from bricklib.manual.requests import (
    BufferStepOutputRequest,
    NoStepOutputRequest,
    StepOutputRequest,
    SubassemblyRepetitionStepOutputRequest,
    SubassemblyStepOutputRequest,
)


class ManualStepOutputSpec(abc.ABC):
    """
    Base class for manual plan step output declarations.
    """

    @abc.abstractmethod
    def to_processor_request(self) -> StepOutputRequest:
        """
        Convert this output declaration to a processor request.
        """


@dataclasses.dataclass(frozen=True)
class NoManualStepOutputSpec(ManualStepOutputSpec):
    """
    Declares that a manual plan step intentionally produces no visible output.
    """

    def to_processor_request(self) -> StepOutputRequest:
        """
        Convert this declaration to a no-output processor request.
        """
        return NoStepOutputRequest()


@dataclasses.dataclass(frozen=True)
class SubassemblyManualStepOutputSpec(ManualStepOutputSpec):
    """
    Declares output that renders one subassembly.
    """

    subassembly: SubassemblyHandle

    def to_processor_request(self) -> StepOutputRequest:
        """
        Convert this declaration to a subassembly processor request.
        """
        return SubassemblyStepOutputRequest(self.subassembly)


@dataclasses.dataclass(frozen=True)
class SubassemblyRepetitionManualStepOutputSpec(ManualStepOutputSpec):
    """
    Declares output for a subassembly repetition operation.
    """

    repetition: SubassemblyRepetitionHandle

    def to_processor_request(self) -> StepOutputRequest:
        """
        Convert this declaration to a subassembly repetition request.
        """
        return SubassemblyRepetitionStepOutputRequest(self.repetition)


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
