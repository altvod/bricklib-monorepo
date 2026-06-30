from __future__ import annotations

import abc
import dataclasses


@dataclasses.dataclass(frozen=True)
class ManualProgress:
    """
    Progress update emitted while compiling or rendering a manual.
    """

    stage_id: str
    stage_label: str
    stage_completed: int | None = None
    stage_total: int | None = None
    overall_completed: int | None = None
    overall_total: int | None = None
    message: str | None = None


class ManualProgressReporter(abc.ABC):
    """
    Base class for sinks that receive manual progress updates.
    """

    @abc.abstractmethod
    def update(self, progress: ManualProgress) -> None:
        """
        Receive one manual progress update.
        """


class NullManualProgressReporter(ManualProgressReporter):
    """
    Manual progress reporter that discards updates.
    """

    def update(self, progress: ManualProgress) -> None:
        """
        Ignore one manual progress update.
        """
