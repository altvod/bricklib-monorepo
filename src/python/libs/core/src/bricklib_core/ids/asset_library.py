from __future__ import annotations

import dataclasses

from bricklib_core.ids.base import ItemId


@dataclasses.dataclass(frozen=True)
class MaterialId(ItemId):
    """
    Identifies a material definition.
    """


@dataclasses.dataclass(frozen=True)
class BrickGeometryId(ItemId):
    """
    Identifies a brick geometry definition.
    """


@dataclasses.dataclass(frozen=True)
class BrickConnectionName:
    """
    Names one connection location on a brick geometry.
    """

    name: str


@dataclasses.dataclass(frozen=True)
class ConnectionPrimitiveId(ItemId):
    """
    Identifies a connection primitive definition.
    """


@dataclasses.dataclass(frozen=True)
class ConnectionPortId(ItemId):
    """
    Identifies a connection port definition.
    """


@dataclasses.dataclass(frozen=True)
class ConnectionEnactmentName(ItemId):
    """
    Names a selectable connection enactment on a connection port.
    """


@dataclasses.dataclass(frozen=True)
class MaterializedBrickId(ItemId):
    """
    Identifies a materialized brick definition.
    """


@dataclasses.dataclass(frozen=True)
class TransformTemplateId(ItemId):
    """
    Identifies a reusable transform template.
    """


@dataclasses.dataclass(frozen=True)
class CameraPresetId(ItemId):
    """
    Identifies a reusable user-defined camera preset.
    """


@dataclasses.dataclass(frozen=True)
class LightingPresetId(ItemId):
    """
    Identifies a reusable user-defined lighting preset.
    """


@dataclasses.dataclass(frozen=True)
class RendererPresetId(ItemId):
    """
    Identifies a reusable user-defined renderer preset.
    """


@dataclasses.dataclass(frozen=True)
class ScenePresetId(ItemId):
    """
    Identifies a reusable user-defined scene preset.
    """


@dataclasses.dataclass(frozen=True)
class VariableDefinitionId(ItemId):
    """
    Identifies an asset-library variable definition.
    """
