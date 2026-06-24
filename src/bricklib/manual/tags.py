from __future__ import annotations

import re
from typing import Any

_STEP_TAG_RE = re.compile(r"^[a-z0-9_]+$")


def normalize_step_tags(tags: Any) -> tuple[str, ...]:
    """
    Return validated manual step tags as an immutable tuple.
    """
    tags = tuple(tags or ())
    seen: set[str] = set()
    for tag in tags:
        if not isinstance(tag, str):
            raise ValueError("Manual step tags must be strings")
        if not tag:
            raise ValueError("Manual step tags cannot be empty")
        if _STEP_TAG_RE.fullmatch(tag) is None:
            raise ValueError(
                "Manual step tags may contain only lowercase letters, numbers, "
                "and underscores"
            )
        if tag in seen:
            raise ValueError(f"Duplicate manual step tag {tag!r}")
        seen.add(tag)
    return tags
