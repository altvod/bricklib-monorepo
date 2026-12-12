from __future__ import annotations

import dataclasses
import re
from types import MappingProxyType
from typing import Any

from bricklib_core.ids.base import ItemId

_TAG_RE = re.compile(r"^[a-z0-9_]+$")


@dataclasses.dataclass(frozen=True)
class AssetTagIndexEntry:
    """
    One asset reference included in a library tag index.
    """

    kind: str
    id: ItemId


def normalize_tags(tags: Any) -> tuple[str, ...]:
    """
    Return validated tags as an immutable tuple.
    """
    tags = tuple(tags or ())
    seen: set[str] = set()
    for tag in tags:
        if not isinstance(tag, str):
            raise ValueError("Asset tags must be strings")
        if not tag:
            raise ValueError("Asset tags cannot be empty")
        if _TAG_RE.fullmatch(tag) is None:
            raise ValueError(
                "Asset tags may contain only lowercase letters, numbers, and "
                "underscores"
            )
        if tag in seen:
            raise ValueError(f"Duplicate asset tag {tag!r}")
        seen.add(tag)
    return tags


def build_asset_tag_index(
    entries: list[tuple[str, ItemId, tuple[str, ...]]],
) -> MappingProxyType[str, tuple[AssetTagIndexEntry, ...]]:
    """
    Build an immutable tag-to-asset index from asset tag entries.
    """
    index: dict[str, list[AssetTagIndexEntry]] = {}
    for kind, item_id, tags in entries:
        for tag in tags:
            index.setdefault(tag, []).append(AssetTagIndexEntry(kind, item_id))
    return MappingProxyType(
        {
            tag: tuple(items)
            for tag, items in sorted(index.items(), key=lambda item: item[0])
        }
    )
