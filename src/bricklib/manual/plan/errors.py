from __future__ import annotations


class ManualPlanError(Exception):
    """
    Base class for manual plan errors.
    """


class ManualPlanExecutionError(ManualPlanError):
    """
    Raised when a manual plan step or action fails during execution.
    """

    def __init__(
        self,
        message: str,
        step_name: str,
        action_index: int | None = None,
    ) -> None:
        super().__init__(message)
        self.step_name = step_name
        self.action_index = action_index
