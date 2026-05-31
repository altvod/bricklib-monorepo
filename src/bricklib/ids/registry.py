from __future__ import annotations

import dataclasses

from bricklib.ids.base import RegistryItemId


@dataclasses.dataclass(frozen=True)
class MaterialId(RegistryItemId):
    """
    Identifies a material definition.
    """


@dataclasses.dataclass(frozen=True)
class BrickGeometryId(RegistryItemId):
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
class ConnectionPrimitiveId(RegistryItemId):
    """
    Identifies a connection primitive definition.
    """


@dataclasses.dataclass(frozen=True)
class ConnectionPortId(RegistryItemId):
    """
    Identifies a connection port definition.
    """


@dataclasses.dataclass(frozen=True)
class MaterializedBrickId(RegistryItemId):
    """
    Identifies a materialized brick definition.
    """


@dataclasses.dataclass(frozen=True)
class CameraPresetId(RegistryItemId):
    """
    Identifies a reusable user-defined camera preset.
    """


@dataclasses.dataclass(frozen=True)
class LightingPresetId(RegistryItemId):
    """
    Identifies a reusable user-defined lighting preset.
    """


@dataclasses.dataclass(frozen=True)
class ScenePresetId(RegistryItemId):
    """
    Identifies a reusable user-defined scene preset.
    """


@dataclasses.dataclass(frozen=True)
class ManualStyleId(RegistryItemId):
    """
    Identifies a reusable manual visual style.
    """


@dataclasses.dataclass(frozen=True)
class ProjectId(RegistryItemId):
    """
    Identifies a bricklib project.
    """


@dataclasses.dataclass(frozen=True)
class AssetLibraryReferenceId(RegistryItemId):
    """
    Identifies an asset library reference inside a project.
    """


@dataclasses.dataclass(frozen=True)
class ManualId(RegistryItemId):
    """
    Identifies a project or set manual script.
    """


@dataclasses.dataclass(frozen=True)
class BrickSetId(RegistryItemId):
    """
    Identifies a brick set inside a project.
    """


@dataclasses.dataclass(frozen=True)
class BrickAlias(RegistryItemId):
    """
    Identifies a set-local materialized brick alias.
    """


@dataclasses.dataclass(frozen=True)
class VariableDefinitionId(RegistryItemId):
    """
    Identifies a project variable definition.
    """
