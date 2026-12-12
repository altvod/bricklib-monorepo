from __future__ import annotations

import abc
import dataclasses

from bricklib_core.models.reference import ModelReference


class ModelInspectionError(Exception):
    """
    Raised when model inspection cannot load or interpret a model.
    """


@dataclasses.dataclass(frozen=True)
class ModelPart:
    """
    One inspectable constituent part in a loaded model.
    """

    id: str
    source: str | None = None


@dataclasses.dataclass(frozen=True)
class ModelInspection:
    """
    Result of inspecting one model reference.
    """

    model: ModelReference
    parts: tuple[ModelPart, ...]


class ModelInspector(abc.ABC):
    """
    Interface for extracting structural information from 3D model files.
    """

    @abc.abstractmethod
    def inspect(self, model: ModelReference) -> ModelInspection:
        """
        Inspect one model reference without rendering it.
        """
