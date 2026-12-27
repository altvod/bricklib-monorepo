from __future__ import annotations

import dataclasses
from collections.abc import Mapping
from pathlib import Path
from types import MappingProxyType
from typing import Any

import yaml
from marshmallow import (
    EXCLUDE,
    Schema,
    ValidationError,
    fields,
    post_load,
    pre_load,
    validate,
)

from bricklib_assets.serialization.schemas.rendering import (
    CameraFramingSchema,
    RenderOutputSchema,
)
from bricklib_core.colors.model import RgbaColor
from bricklib_core.ids.asset_library import (
    CameraPresetId,
    LightingPresetId,
    ScenePresetId,
)
from bricklib_core.ids.project import DocumentExportProfileId
from bricklib_core.serialization.schemas.color import RgbaColorSchema
from bricklib_core.serialization.schemas.ids import (
    CameraPresetIdSchema,
    DocumentExportProfileIdSchema,
    LightingPresetIdSchema,
    ScenePresetIdSchema,
)
from bricklib_documents.sources import ManualCompilationMode
from bricklib_rendering.framing import CameraFraming
from bricklib_rendering.output import RenderOutput
from bricklib_rendering_pyrender.dependencies import OpenGlPlatform

_CONFIG_FILENAME = "cli.yaml"


class BricklibCliConfigError(Exception):
    """
    Raised when a project-level CLI configuration file cannot be loaded.
    """


@dataclasses.dataclass(frozen=True)
class CliRenderPreset:
    """
    Project-level CLI render preset with reusable render request defaults.
    """

    scene_preset_id: ScenePresetId | None = None
    camera_preset_id: CameraPresetId | None = None
    lighting_preset_id: LightingPresetId | None = None
    output: RenderOutput | None = None
    framing: CameraFraming | None = None
    background: RgbaColor | None = None
    opengl_platform: OpenGlPlatform | None = None
    renderer_preset: str | None = None


@dataclasses.dataclass(frozen=True)
class BricklibCliConfig:
    """
    Project-level CLI configuration loaded from ``cli.yaml``.
    """

    rendering: dict = dataclasses.field(default_factory=dict)
    default_render_preset_name: str | None = None
    default_document_output_dir: Path | None = None
    default_manual_compilation_mode: ManualCompilationMode = (
        ManualCompilationMode.COMPILE_IF_STALE
    )
    default_document_export_profiles: Mapping[str, DocumentExportProfileId] = (
        dataclasses.field(default_factory=dict)
    )
    render_presets: Mapping[str, CliRenderPreset] = dataclasses.field(
        default_factory=dict
    )

    def __post_init__(self) -> None:
        object.__setattr__(
            self,
            "render_presets",
            MappingProxyType(dict(self.render_presets)),
        )
        object.__setattr__(
            self,
            "default_document_export_profiles",
            MappingProxyType(dict(self.default_document_export_profiles)),
        )

    @classmethod
    def empty(cls) -> BricklibCliConfig:
        """
        Create an empty CLI configuration.
        """
        return cls()

    def get_render_preset(
        self, name: str | None, context: str | None = None
    ) -> CliRenderPreset:
        """
        Return a named render preset, or an empty preset when no name is selected.
        """
        selected_name = name or self.default_render_preset_name
        if selected_name is None:
            return CliRenderPreset()

        try:
            preset = self.render_presets[selected_name]
        except KeyError:
            raise BricklibCliConfigError(
                f"Unknown CLI render preset {selected_name!r}"
            ) from None
        if name is None and context:
            from bricklib_workspace.project.studio import EXPORT, SCENE, selection

            # An implicit named preset supplies only missing rendering defaults.
            scene, _ = selection(self.rendering, context, SCENE)
            renderer, _ = selection(self.rendering, context, EXPORT)
            return dataclasses.replace(
                preset,
                scene_preset_id=ScenePresetId(scene)
                if scene
                else preset.scene_preset_id,
                renderer_preset=None if renderer else preset.renderer_preset,
            )
        return preset


class CliRenderPresetSchema(Schema):
    """
    Marshmallow schema for one project-level CLI render preset.
    """

    class Meta:
        """
        Marshmallow options for CLI render preset schemas.
        """

        unknown = EXCLUDE

    @pre_load
    def validate_renderer(self, data, **kwargs):
        if isinstance(data, dict) and "render-profile" in data:
            raise ValidationError("render-profile was removed. Use renderer-preset.")
        return data

    scene_preset_id = ScenePresetIdSchema(
        data_key="scene-preset",
        required=False,
        allow_none=True,
        load_default=None,
    )
    camera_preset_id = CameraPresetIdSchema(
        data_key="camera",
        required=False,
        allow_none=True,
        load_default=None,
    )
    lighting_preset_id = LightingPresetIdSchema(
        data_key="lighting",
        required=False,
        allow_none=True,
        load_default=None,
    )
    output = RenderOutputSchema(required=False, allow_none=True, load_default=None)
    framing = CameraFramingSchema(required=False, allow_none=True, load_default=None)
    background = RgbaColorSchema(
        required=False,
        allow_none=True,
        load_default=None,
    )
    renderer_preset = fields.String(data_key="renderer-preset", load_default=None)
    opengl_platform = fields.Enum(
        OpenGlPlatform,
        by_value=True,
        data_key="opengl-platform",
        required=False,
        allow_none=True,
        load_default=None,
    )

    @post_load
    def make_preset(self, data: dict[str, Any], **_: Any) -> CliRenderPreset:
        """
        Create a CLI render preset value object.
        """
        return CliRenderPreset(**data)


class CliDefaultsSchema(Schema):
    """
    Marshmallow schema for project-level CLI defaults.
    """

    class Meta:
        """
        Marshmallow options for CLI defaults.
        """

        unknown = EXCLUDE

    default_render_preset_name = fields.String(
        data_key="render-preset",
        required=False,
        allow_none=True,
        load_default=None,
    )
    default_document_output_dir = fields.String(
        data_key="document-output-dir",
        required=False,
        allow_none=True,
        load_default=None,
    )
    default_manual_compilation_mode = fields.Enum(
        ManualCompilationMode,
        by_value=True,
        data_key="manual-compilation",
        required=False,
        load_default=ManualCompilationMode.COMPILE_IF_STALE,
    )
    default_document_export_profiles = fields.Dict(
        keys=fields.String(),
        values=DocumentExportProfileIdSchema(),
        data_key="document-export-profiles",
        required=False,
        load_default=dict,
    )


class BricklibCliConfigSchema(Schema):
    """
    Marshmallow schema for a complete project-level CLI configuration.
    """

    class Meta:
        """
        Marshmallow options for CLI configs.
        """

        unknown = EXCLUDE

    version = fields.Integer(
        required=False,
        load_default=1,
        validate=validate.OneOf([1, 2]),
    )
    defaults = fields.Nested(
        CliDefaultsSchema,
        required=False,
        load_default=dict,
    )
    render_presets = fields.Dict(
        keys=fields.String(),
        values=fields.Nested(CliRenderPresetSchema),
        data_key="render-presets",
        required=False,
        load_default=dict,
    )

    @post_load
    def make_config(self, data: dict[str, Any], **_: Any) -> BricklibCliConfig:
        """
        Create a project-level CLI configuration value object.
        """
        defaults = data.get("defaults", {})
        return BricklibCliConfig(
            default_render_preset_name=defaults.get("default_render_preset_name"),
            default_document_output_dir=(
                Path(defaults["default_document_output_dir"])
                if defaults.get("default_document_output_dir")
                else None
            ),
            default_manual_compilation_mode=defaults.get(
                "default_manual_compilation_mode",
                ManualCompilationMode.COMPILE_IF_STALE,
            ),
            default_document_export_profiles=defaults.get(
                "default_document_export_profiles",
                {},
            ),
            render_presets=data.get("render_presets", {}),
        )


class BricklibCliConfigLoader:
    """
    Loads optional project-level CLI configuration from ``cli.yaml``.
    """

    def load(self, project_dir: str | Path) -> BricklibCliConfig:
        """
        Load project-level CLI configuration when present.
        """
        config_path = Path(project_dir) / _CONFIG_FILENAME
        if not config_path.exists():
            return BricklibCliConfig.empty()

        try:
            from bricklib_workspace.project.studio import parse_config

            source = config_path.read_text()
            rendering = parse_config(source, cli=True) if source.strip() else {}
            return dataclasses.replace(
                BricklibCliConfigSchema().load(rendering), rendering=rendering
            )
        except (ValueError, OSError, ValidationError, yaml.YAMLError) as exc:
            raise BricklibCliConfigError(
                f"Could not load CLI config {config_path}: {exc}"
            ) from exc
