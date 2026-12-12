"""Load native and remote scheduler policy."""

from pathlib import Path

import yaml
from marshmallow import ValidationError

from bricklib_execution.config import OrchestrationConfig, OrchestrationConfigError
from bricklib_execution.serialization.schemas.orchestration import (
    OrchestrationConfigSchema,
)

_CONFIG_FILENAME = "orchestration.yaml"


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
            data = yaml.safe_load(config_path.read_text(encoding="utf-8")) or {}
            return OrchestrationConfigSchema().load(data)
        except (OSError, ValidationError, yaml.YAMLError) as exc:
            raise OrchestrationConfigError(
                f"Could not load orchestration config {config_path}: {exc}"
            ) from exc
