from __future__ import annotations

import abc
import dataclasses

from bricklib_manuals.buffer import BufferedBrickItem
from bricklib_manuals.handles import SubassemblyHandle, SubassemblyRepetitionHandle
from bricklib_manuals.output import BufferView
from bricklib_manuals.requests import (
    BufferStepOutputRequest,
    ComplexStepOutputRequest,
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

    # None selects the subassembly resolved by continue_all_enactments at runtime.
    subassembly: SubassemblyHandle | None
    use_default_style: bool = False

    def to_processor_request(self) -> StepOutputRequest:
        """
        Convert this declaration to a subassembly processor request.
        """
        return SubassemblyStepOutputRequest(self.subassembly, self.use_default_style)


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


@dataclasses.dataclass(frozen=True)
class ComplexManualStepOutputSpec(ManualStepOutputSpec):
    """
    Declares output for a step with multiple visible result components.
    """

    connection: SubassemblyManualStepOutputSpec | None = None
    buffer: BufferManualStepOutputSpec | None = None
    repetition: SubassemblyRepetitionManualStepOutputSpec | None = None

    def __post_init__(self) -> None:
        if len(self.components) < 2:
            raise ValueError("Complex manual step output needs at least two outputs")

    @property
    def components(self) -> tuple[ManualStepOutputSpec, ...]:
        """
        Return present component declarations in render priority order.
        """
        return tuple(
            component
            for component in (self.connection, self.buffer, self.repetition)
            if component is not None
        )

    def to_processor_request(self) -> StepOutputRequest:
        """
        Convert this declaration to a complex processor request.
        """
        return ComplexStepOutputRequest(
            connection=self.connection.to_processor_request()
            if self.connection is not None
            else None,
            buffer=(
                self.buffer.to_processor_request() if self.buffer is not None else None
            ),
            repetition=self.repetition.to_processor_request()
            if self.repetition is not None
            else None,
        )
