from __future__ import annotations

import dataclasses
from pathlib import Path
from typing import Any

from bricklib.assets.references import AssetRef


@dataclasses.dataclass(frozen=True)
class AssetEditReference:
    """
    Identifies one editable asset by kind and content ID.
    """

    kind: str
    id: str


@dataclasses.dataclass(frozen=True)
class AssetEditDiagnostic:
    """
    One editor validation diagnostic.
    """

    severity: str
    message: str
    field_path: str | None = None


@dataclasses.dataclass(frozen=True)
class ParsedEditableAsset:
    """
    Parsed source content for one editable asset.
    """

    ref: AssetRef
    asset_id: str
    value: Any


@dataclasses.dataclass(frozen=True)
class AssetSettingsCopySection:
    """
    One top-level source section available for draft settings copy.
    """

    key: str
    label: str
    selected: bool = True


@dataclasses.dataclass(frozen=True)
class AssetEditCapabilities:
    """
    Editable metadata capabilities for one asset.
    """

    source_path_rename: bool
    asset_id_rename: bool
    tags: bool


@dataclasses.dataclass(frozen=True)
class AssetStorageLocation:
    """
    Editable source storage location for one asset.
    """

    path_kind: str
    path: Path

    @property
    def source_name(self) -> str:
        """
        Return the single path segment edited by the metadata UI.
        """
        return self.path.name


@dataclasses.dataclass(frozen=True)
class AssetEditResult:
    """
    Result returned by both check and save operations.
    """

    reference: AssetEditReference
    source_file: Path | None
    original_id: str | None
    updated_id: str | None
    id_changed: bool
    updated_content: str
    updated_asset: object | None
    diagnostics: tuple[AssetEditDiagnostic, ...]

    @property
    def can_save(self) -> bool:
        """
        Return whether no error diagnostics were produced.
        """
        return not any(
            diagnostic.severity == "error" for diagnostic in self.diagnostics
        )


@dataclasses.dataclass(frozen=True)
class AssetFileUpdate:
    """
    One source file update planned or performed by an asset edit.
    """

    path: Path
    content: str
    reason: str
    node: AssetRef | None = None


@dataclasses.dataclass(frozen=True)
class AffectedAsset:
    """
    One asset affected by an explicit asset ID change.
    """

    ref: AssetRef
    reason: str
    direct: bool = True
