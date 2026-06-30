from __future__ import annotations

import abc
import dataclasses


@dataclasses.dataclass(frozen=True)
class VideoProgress:
    """
    Progress update emitted while building or exporting a video.
    """

    stage_id: str
    stage_label: str
    stage_completed: int | None = None
    stage_total: int | None = None
    overall_completed: int | None = None
    overall_total: int | None = None
    message: str | None = None


class VideoProgressReporter(abc.ABC):
    """
    Base class for sinks that receive video progress updates.
    """

    @abc.abstractmethod
    def update(self, progress: VideoProgress) -> None:
        """
        Receive one video progress update.
        """


class NullVideoProgressReporter(VideoProgressReporter):
    """
    Video progress reporter that discards updates.
    """

    def update(self, progress: VideoProgress) -> None:
        """
        Ignore one video progress update.
        """
