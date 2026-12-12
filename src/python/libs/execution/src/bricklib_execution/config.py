from __future__ import annotations

import dataclasses
from collections.abc import Mapping
from pathlib import Path
from types import MappingProxyType

import yaml
from marshmallow import ValidationError

_CONFIG_FILENAME = "orchestration.yaml"


class OrchestrationConfigError(Exception):
    """
    Raised when project-level orchestration configuration cannot be loaded.
    """


@dataclasses.dataclass(frozen=True)
class WorkerPoolConfig:
    """
    Configuration for one local worker pool.
    """

    pool_id: str
    workers: int = 1
    capabilities: tuple[str, ...] = ()
    max_tasks_per_worker: int = 50
    task_timeout_seconds: float | None = None
    opengl_platform: str | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "capabilities", tuple(self.capabilities))
        if self.opengl_platform not in (None, "native", "egl", "osmesa"):
            raise ValueError(
                "Worker pool opengl_platform must be native, egl, or osmesa"
            )


@dataclasses.dataclass(frozen=True)
class OrchestrationConfig:
    """
    Project-level worker orchestration configuration.
    """

    pools: Mapping[str, WorkerPoolConfig] = dataclasses.field(default_factory=dict)
    default_task_timeout_seconds: float | None = None
    default_max_retries: int = 0
    worker_shutdown_grace_seconds: float = 5.0
    video_frame_range_size: int = 300

    def __post_init__(self) -> None:
        object.__setattr__(self, "pools", MappingProxyType(dict(self.pools)))
        if self.video_frame_range_size <= 0:
            raise ValueError("Video frame range size must be positive")

    @classmethod
    def default(cls) -> OrchestrationConfig:
        """
        Return a conservative default local orchestration setup.
        """
        return cls(
            pools={
                "render": WorkerPoolConfig(
                    pool_id="render",
                    workers=4,
                    capabilities=(
                        "project-read",
                        "opengl-render",
                        "document-export",
                        "video-frame-render",
                    ),
                    max_tasks_per_worker=50,
                ),
                "video": WorkerPoolConfig(
                    pool_id="video",
                    workers=1,
                    capabilities=(
                        "project-read",
                        "opengl-render",
                        "external-process",
                        "video-encode",
                    ),
                    max_tasks_per_worker=10,
                ),
            }
        )


class OrchestrationConfigLoader:
    """
    Loads optional project-level orchestration configuration.
    """

    def load(self, project_dir: str | Path) -> OrchestrationConfig:
        """
        Load ``orchestration.yaml`` when present, otherwise return defaults.
        """
        config_path = Path(project_dir) / _CONFIG_FILENAME
        if not config_path.exists():
            return OrchestrationConfig.default()

        try:
            from bricklib_execution.serialization.schemas.orchestration import (
                OrchestrationConfigSchema,
            )

            data = yaml.safe_load(config_path.read_text(encoding="utf-8")) or {}
            return OrchestrationConfigSchema().load(data)
        except (OSError, ValidationError, yaml.YAMLError) as exc:
            raise OrchestrationConfigError(
                f"Could not load orchestration config {config_path}: {exc}"
            ) from exc
