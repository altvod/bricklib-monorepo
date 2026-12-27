"""Public desktop integration contract. Coordinates and translations are millimeters."""

from abc import ABC, abstractmethod
from collections.abc import Callable
from dataclasses import dataclass
from importlib.metadata import entry_points
from logging import getLogger

import numpy as np


@dataclass(frozen=True)
class Material:
    """Source identity, appearance and optional manufacturer data."""

    name: str
    kind: str
    color: str
    vendor_name: str | None
    vendor_material_id: str | None
    vendor_material_name: str | None


@dataclass(frozen=True)
class Part:
    """Named triangles in local model space with one material."""

    name: str
    triangles: np.ndarray
    material: Material | None


@dataclass(frozen=True)
class Instance:
    """Placement of a reusable model via a homogeneous column-vector transform."""

    name: str
    model: int
    transform: np.ndarray


@dataclass(frozen=True)
class Scene:
    """A plate layout or an assembly whose relative poses must stay fixed."""

    models: tuple[tuple[Part, ...], ...]
    instances: tuple[Instance, ...]
    assembled: bool = False


class ExternalApp(ABC):
    """Trusted, installed desktop target. Return user-facing warnings on success."""

    name: str
    capabilities = (
        "brick-geometry",
        "materialized-brick",
        "brick-layout",
        "composition",
        "composition-bricks",
    )

    @abstractmethod
    def available(self) -> bool: ...

    @abstractmethod
    def open_scene(self, scene: Scene, check_cancelled: Callable[[], None]) -> str: ...


def discover(enabled):
    """Load only explicitly selected implementations."""
    result = {}
    for entry in entry_points(group="bricklib.external_apps"):
        if entry.name not in enabled:
            continue
        try:
            target = entry.load()()
            if isinstance(target, ExternalApp) and target.available():
                result[entry.name] = target
        except Exception:
            getLogger(__name__).exception("External app %s unavailable", entry.name)
    return result


def describe(apps):
    return [
        dict(id=key, name=target.name, capabilities=list(target.capabilities))
        for key, target in apps.items()
    ]
