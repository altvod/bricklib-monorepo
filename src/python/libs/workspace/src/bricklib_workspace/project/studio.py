"""Project-owned defaults for Studio. Keep reference paths and validation together."""

from pathlib import Path

import yaml
from marshmallow import Schema, ValidationError, fields, validate


class SceneDefaultsSchema(Schema):
    """Optional scene selection for a Studio feature."""

    scene_preset_id = fields.String(validate=validate.Length(min=1))


class StudioDefaultsSchema(SceneDefaultsSchema):
    """Initial selections for Studio editors."""

    camera_preset_id = fields.String(validate=validate.Length(min=1))
    lighting_preset_id = fields.String(validate=validate.Length(min=1))


class StudioConfigSchema(Schema):
    """Versioned Studio configuration shared by source and visual editing."""

    version = fields.Integer(strict=True, required=True, validate=validate.Equal(1))
    defaults = fields.Nested(StudioDefaultsSchema)
    brick_profile = fields.Nested(SceneDefaultsSchema)
    composition = fields.Nested(SceneDefaultsSchema)


def parse_studio(source: str) -> dict:
    try:
        return StudioConfigSchema().load(yaml.safe_load(source))
    except (ValidationError, yaml.YAMLError) as exc:
        raise ValueError(f"Invalid studio.yaml: {exc}") from exc


def studio_source(root: Path) -> str:
    path = root / "studio.yaml"
    return path.read_text(encoding="utf-8") if path.exists() else "version: 1\n"


def studio_references(config):
    for group, values in config.items():
        if group != "version":
            for key, value in values.items():
                yield f"{group}.{key}", key.removesuffix("_id").replace("_", "-"), value


def validate_studio(project, config):
    for path, kind, value in studio_references(config):
        presets = getattr(project.asset_library, kind.replace("-", "_") + "s")
        if not any(item.id.value == value for item in presets):
            raise ValueError(f"studio.yaml {path}: Unknown {kind} {value!r}")


def studio_scene(project, feature=None):
    """Resolve a Studio scene for a new draft or preview."""
    if project.studio_error:
        raise ValueError(project.studio_error)
    config = project.studio
    selected = config.get(feature, {}).get("scene_preset_id") or config.get(
        "defaults", {}
    ).get("scene_preset_id")
    presets = project.asset_library.scene_presets
    if selected:
        for preset in presets:
            if preset.id.value == selected:
                return preset.id
        raise ValueError(f"studio.yaml: Unknown scene-preset {selected!r}")
    return presets[0].id if presets else None
