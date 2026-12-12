from __future__ import annotations

import abc
import dataclasses


@dataclasses.dataclass(frozen=True)
class DocumentProgress:
    """
    Progress update emitted while building or exporting a document.
    """

    stage_id: str
    stage_label: str
    stage_completed: int | None = None
    stage_total: int | None = None
    overall_completed: int | None = None
    overall_total: int | None = None
    message: str | None = None


class DocumentProgressReporter(abc.ABC):
    """
    Base class for sinks that receive document progress updates.
    """

    @abc.abstractmethod
    def update(self, progress: DocumentProgress) -> None:
        """
        Receive one document progress update.
        """


class NullDocumentProgressReporter(DocumentProgressReporter):
    """
    Document progress reporter that discards updates.
    """

    def update(self, progress: DocumentProgress) -> None:
        """
        Ignore one document progress update.
        """
