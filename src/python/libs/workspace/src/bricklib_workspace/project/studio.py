"""Rendering defaults shared by Studio and CLI. IDs are always explicit references."""

from pathlib import Path

import yaml
from marshmallow import Schema, ValidationError, fields, validate

SCENE = "scene_preset_id"
PREVIEW = "preview_renderer_preset_id"
EXPORT = "export_renderer_preset_id"
CAMERA = "camera_preset_id"
LIGHTING = "lighting_preset_id"
FIELDS = {
    SCENE: "scene-preset",
    PREVIEW: "renderer-preset",
    EXPORT: "renderer-preset",
    CAMERA: "camera-preset",
    LIGHTING: "lighting-preset",
}
CONTEXTS = {
    "defaults": tuple(FIELDS),
    **dict.fromkeys(
        (
            "brick_geometry",
            "material",
            "connection_port",
            "camera_preset",
            "lighting_preset",
            "stash",
        ),
        (SCENE, PREVIEW),
    ),
    **dict.fromkeys(
        (
            "materialized_brick",
            "brick_profile",
            "composition",
            "manual",
            "document",
            "video",
            "connection",
            "enactment",
        ),
        (SCENE, PREVIEW, EXPORT),
    ),
    "scene_preset": (PREVIEW,),
    "renderer_preset": (SCENE,),
}


def _section(keys):
    return Schema.from_dict(
        {key: fields.String(validate=validate.Length(min=1)) for key in keys}
    )


StudioConfigSchema = Schema.from_dict(
    {
        "version": fields.Integer(
            strict=True, required=True, validate=validate.OneOf([1, 2])
        ),
        **{group: fields.Nested(_section(keys)) for group, keys in CONTEXTS.items()},
    }
)


def parse_config(source: str, *, cli=False) -> dict:
    try:
        data = yaml.safe_load(source)
        if cli and isinstance(data, dict):
            data.setdefault("version", 1)
            named = data.get("render-presets", {})
            if not isinstance(named, dict):
                raise ValidationError("render-presets must be a mapping")
            for name, preset in named.items():
                if not isinstance(name, str) or not isinstance(preset, dict):
                    raise ValidationError("Expected named render presets")
                for key in ("scene-preset", "camera", "lighting", "renderer-preset"):
                    if (
                        key in preset
                        and preset[key] is not None
                        and (not isinstance(preset[key], str) or not preset[key])
                    ):
                        raise ValidationError(
                            f"render-presets.{name}.{key}: expected a preset ID"
                        )
            shared = dict(data)
            shared.pop("render-presets", None)
            if isinstance(data.get("defaults"), dict):
                shared["defaults"] = {
                    k: v
                    for k, v in data["defaults"].items()
                    if k
                    not in (
                        "render-preset",
                        "document-output-dir",
                        "manual-compilation",
                        "document-export-profiles",
                    )
                }
            StudioConfigSchema().load(shared)
            return data
        return StudioConfigSchema().load(data)
    except (ValidationError, yaml.YAMLError) as exc:
        name = "cli" if cli else "studio"
        raise ValueError(f"Invalid {name}.yaml: {exc}") from exc


def parse_studio(source):
    return parse_config(source)


def studio_source(root: Path) -> str:
    path = root / "studio.yaml"
    return path.read_text(encoding="utf-8") if path.exists() else "version: 1\n"


def studio_references(config):
    for group, keys in CONTEXTS.items():
        values = config.get(group)
        if isinstance(values, dict):
            for key in keys:
                if isinstance(values.get(key), str):
                    yield f"{group}.{key}", FIELDS[key], values[key]


def config_references(config):
    yield from studio_references(config)
    named = config.get("render-presets")
    if not isinstance(named, dict):
        return
    for name, preset in named.items():
        if not isinstance(preset, dict):
            continue
        for key, kind in (
            ("scene-preset", "scene-preset"),
            ("camera", "camera-preset"),
            ("lighting", "lighting-preset"),
            ("renderer-preset", "renderer-preset"),
        ):
            if isinstance(preset.get(key), str):
                yield f"render-presets.{name}.{key}", kind, preset[key]


def validate_studio(project, config, filename="studio.yaml"):
    for path, kind, value in config_references(config):
        presets = getattr(project.asset_library, kind.replace("-", "_") + "s")
        if sum(item.id.value == value for item in presets) != 1:
            raise ValueError(f"{filename} {path}: Unknown {kind} {value!r}")


def settings(project):
    if project.cli_rendering is not None:
        return project.cli_rendering
    if project.studio_error:
        raise ValueError(project.studio_error)
    return project.studio


def selection(config, context, key):
    for group in (context, "defaults"):
        if key in config.get(group, {}):
            return config[group][key], f"{group}.{key}"
    return None, None


def studio_scene(project, feature=None):
    """Use the active application's defaults, then the documented first scene."""
    selected, path = selection(settings(project), feature, SCENE)
    presets = project.asset_library.scene_presets
    if selected is not None:
        for preset in presets:
            if preset.id.value == selected:
                return preset.id
        raise ValueError(f"{path}: Unknown scene-preset {selected!r}")
    return presets[0].id if presets else None


def operation_scene(project, context):
    operation = project.render_operation
    if operation is None:
        return studio_scene(project, context)
    from bricklib_core.ids.asset_library import ScenePresetId

    return ScenePresetId(operation["scene"]) if operation["scene"] is not None else None
