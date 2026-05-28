from __future__ import annotations


class ManualScriptError(Exception):
    """
    Base class for manual script errors.
    """


class ManualScriptExecutionError(ManualScriptError):
    """
    Raised when a manual script step or action fails during interpretation.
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
