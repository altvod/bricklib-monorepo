from __future__ import annotations

import dataclasses

from bricklib_manuals.compilation.model import (
    CompiledManualCompilerInfo,
    CompiledManualDependencyInfo,
    CompiledManualSourceInfo,
)


@dataclasses.dataclass(frozen=True)
class DocumentManualCacheKey:
    """
    Flat cache key data for checking compiled manual freshness.
    """

    source: CompiledManualSourceInfo
    dependencies: tuple[CompiledManualDependencyInfo, ...] = dataclasses.field(
        default_factory=tuple
    )
    compiler: CompiledManualCompilerInfo | None = None

    def __post_init__(self) -> None:
        object.__setattr__(
            self,
            "dependencies",
            tuple(
                sorted(
                    self.dependencies,
                    key=lambda dependency: (dependency.type, dependency.id),
                )
            ),
        )
