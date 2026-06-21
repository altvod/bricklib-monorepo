from __future__ import annotations

import dataclasses
from pathlib import Path
from typing import Any

import yaml
from marshmallow import EXCLUDE, Schema, ValidationError, fields, post_load

_CONFIG_FILENAME = "server.yaml"


class BricklibServerConfigError(Exception):
    """
    Raised when a project-level server configuration file cannot be loaded.
    """


@dataclasses.dataclass(frozen=True)
class BricklibServerDefaults:
    """
    Project-level HTTP server defaults loaded from ``server.yaml``.
    """

    render_cache_dir: Path | None = None
    cache_root_dir: Path | None = None

    @classmethod
    def empty(cls) -> BricklibServerDefaults:
        """
        Create an empty server defaults object.
        """
        return cls()


class BricklibServerDefaultsSchema(Schema):
    """
    Marshmallow schema for project-level server defaults.
    """

    class Meta:
        """
        Marshmallow options for server default schemas.
        """

        unknown = EXCLUDE

    render_cache_dir = fields.String(
        data_key="render-cache-dir",
        required=False,
        allow_none=True,
        load_default=None,
    )
    cache_root_dir = fields.String(
        data_key="cache-root-dir",
        required=False,
        allow_none=True,
        load_default=None,
    )

    @post_load
    def make_defaults(self, data: dict[str, Any], **_: Any) -> BricklibServerDefaults:
        """
        Create a server defaults value object.
        """
        return BricklibServerDefaults(
            render_cache_dir=(
                Path(data["render_cache_dir"]).expanduser()
                if data.get("render_cache_dir")
                else None
            ),
            cache_root_dir=(
                Path(data["cache_root_dir"]).expanduser()
                if data.get("cache_root_dir")
                else None
            ),
        )


class BricklibServerDefaultsLoader:
    """
    Load project-level HTTP server defaults from ``server.yaml``.
    """

    def load(self, project_dir: Path) -> BricklibServerDefaults:
        """
        Load server defaults, returning empty defaults when no file exists.
        """
        path = project_dir / _CONFIG_FILENAME
        if not path.exists():
            return BricklibServerDefaults.empty()

        try:
            raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
            return BricklibServerDefaultsSchema().load(raw)
        except (OSError, ValidationError, yaml.YAMLError) as exc:
            raise BricklibServerConfigError(
                f"Failed to load server configuration {path}: {exc}"
            ) from exc
