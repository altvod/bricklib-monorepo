from __future__ import annotations

import dataclasses

from bricklib_core.ids.base import ItemId


@dataclasses.dataclass(frozen=True)
class ManualStyleId(ItemId):
    """
    Identifies a reusable manual visual style.
    """


@dataclasses.dataclass(frozen=True)
class TransitionStyleId(ItemId):
    """
    Identifies a reusable transition style.
    """


@dataclasses.dataclass(frozen=True)
class ManualAnimationStyleId(ItemId):
    """
    Identifies a reusable manual animation style.
    """


@dataclasses.dataclass(frozen=True)
class ManualId(ItemId):
    """
    Identifies a BAMS manual script.
    """


@dataclasses.dataclass(frozen=True)
class ProjectId(ItemId):
    """
    Identifies a bricklib project.
    """


@dataclasses.dataclass(frozen=True)
class AssetLibraryReferenceId(ItemId):
    """
    Identifies an asset library reference inside a project.
    """


@dataclasses.dataclass(frozen=True)
class DocumentId(ItemId):
    """
    Identifies a project or set document configuration.
    """


@dataclasses.dataclass(frozen=True)
class PageFormatId(ItemId):
    """
    Identifies a reusable project page format.
    """


@dataclasses.dataclass(frozen=True)
class DocumentExportProfileId(ItemId):
    """
    Identifies a reusable project document export profile.
    """


@dataclasses.dataclass(frozen=True)
class CompositionId(ItemId):
    """
    Identifies a project composition.
    """


@dataclasses.dataclass(frozen=True)
class VideoId(ItemId):
    """
    Identifies a project video composition.
    """


@dataclasses.dataclass(frozen=True)
class VideoExportProfileId(ItemId):
    """
    Identifies a reusable project video export profile.
    """


@dataclasses.dataclass(frozen=True)
class BrickSetId(ItemId):
    """
    Identifies a brick set inside a project.
    """


@dataclasses.dataclass(frozen=True)
class BrickAlias(ItemId):
    """
    Identifies a set-local materialized brick alias.
    """
