from __future__ import annotations

import dataclasses

from bricklib_assets.asset_library.model import AssetLibrary
from bricklib_assets.asset_library.rendering import (
    AmbientLightDefinition,
    CameraPreset,
    DirectionalCameraDefinition,
    DirectionalLightDefinition,
    LightDefinition,
    LightingPreset,
    PointLightDefinition,
    PositionalCameraDefinition,
)
from bricklib_assets.asset_library.rendering import (
    ScenePreset as ProjectScenePreset,
)
from bricklib_assets.evaluation.geometry_evaluator import GeometryEvaluator
from bricklib_core.colors.model import RgbaColor, RgbColor
from bricklib_core.ids.asset_library import (
    CameraPresetId,
    LightingPresetId,
    ScenePresetId,
)
from bricklib_expressions.evaluation.parser.base import FormulaParser
from bricklib_expressions.evaluation.parser.lark.parser import LarkFormulaParser
from bricklib_rendering.camera import Camera, DirectionalCamera, PositionalCamera
from bricklib_rendering.engines import configure
from bricklib_rendering.lighting import (
    AmbientLight,
    DirectionalLight,
    Light,
    PointLight,
    ReflectionEnvironment,
)
from bricklib_rendering.scene import (
    FloorSettings,
    RenderEnvironment,
    ScenePreset,
    ShadowSettings,
)
from bricklib_workspace.project.formula_evaluator import (
    CircularVariableReferenceError,
    DuplicateVariableDefinitionError,
    ProjectFormulaEvaluator,
    UnknownVariableError,
)

__all__ = [
    "CircularVariableReferenceError",
    "DuplicateVariableDefinitionError",
    "ProjectScenePresetResolver",
    "ScenePresetResolutionError",
    "ResolvedScenePresets",
    "UnknownCameraPresetError",
    "UnknownLightingPresetError",
    "UnknownScenePresetError",
    "UnknownVariableError",
]


class ScenePresetResolutionError(Exception):
    """
    Base class for project scene preset resolution failures.
    """


class UnknownCameraPresetError(ScenePresetResolutionError):
    """
    Raised when a requested camera preset is absent from the asset library.
    """


class UnknownLightingPresetError(ScenePresetResolutionError):
    """
    Raised when a requested lighting preset is absent from the asset library.
    """


class UnknownScenePresetError(ScenePresetResolutionError):
    """
    Raised when a requested scene preset is absent from the asset library.
    """


@dataclasses.dataclass(frozen=True)
class ResolvedScenePresets:
    """
    Renderer-ready camera and lighting presets resolved from an asset library.
    """

    camera: Camera
    lights: tuple[Light, ...]
    reflection_environment: ReflectionEnvironment | None = None


class ProjectScenePresetResolver:
    """
    Resolves user-defined camera and lighting presets from an asset library.
    """

    def __init__(
        self,
        asset_library: AssetLibrary,
        formula_parser: FormulaParser | None = None,
    ) -> None:
        formula_evaluator = ProjectFormulaEvaluator(
            asset_library.variable_definitions,
            formula_parser or LarkFormulaParser(),
        )
        self._camera_presets = _map_items_by_id(asset_library.camera_presets)
        self._lighting_presets = _map_items_by_id(asset_library.lighting_presets)
        self._renderer_presets = _map_items_by_id(asset_library.renderer_presets)
        self._scene_presets = _map_items_by_id(asset_library.scene_presets)
        self._formula_evaluator = formula_evaluator
        self._geometry_evaluator = GeometryEvaluator(formula_evaluator)

    def resolve(
        self,
        camera_preset_id: CameraPresetId,
        lighting_preset_id: LightingPresetId,
    ) -> ResolvedScenePresets:
        """
        Resolve a camera preset and a lighting preset as one render-ready bundle.
        """
        return ResolvedScenePresets(
            camera=self.resolve_camera_preset(camera_preset_id),
            lights=self.resolve_lighting_preset(lighting_preset_id),
            reflection_environment=self.resolve_reflection_environment(
                lighting_preset_id
            ),
        )

    def resolve_camera_preset(self, camera_preset_id: CameraPresetId) -> Camera:
        """
        Resolve and evaluate a camera preset.
        """
        return self._evaluate_camera(self._get_camera_preset(camera_preset_id).camera)

    def resolve_reflection_environment(
        self, lighting_preset_id: LightingPresetId
    ) -> ReflectionEnvironment | None:
        return self._get_lighting_preset(lighting_preset_id).reflection_environment

    def resolve_lighting_preset(
        self,
        lighting_preset_id: LightingPresetId,
    ) -> tuple[Light, ...]:
        """
        Resolve and evaluate a lighting preset.
        """
        return tuple(
            self._evaluate_light(light)
            for light in self._get_lighting_preset(lighting_preset_id).lights
        )

    def resolve_scene_preset(self, scene_preset_id: ScenePresetId) -> ScenePreset:
        """
        Resolve and evaluate a full project scene preset.
        """
        preset = self._get_scene_preset(scene_preset_id)

        def renderer(ref):
            if ref is None:
                return None
            if ref not in self._renderer_presets:
                raise ScenePresetResolutionError(
                    f"Unknown renderer preset {ref.value!r}"
                )
            item = self._renderer_presets[ref]
            return configure(item.engine, item.settings)

        preview = renderer(preset.preview_renderer_preset_id)
        resolved = self.resolve(
            camera_preset_id=preset.camera_preset_id,
            lighting_preset_id=preset.lighting_preset_id,
        )
        return ScenePreset(
            name=preset.id.value,
            preview_renderer=preview,
            export_renderer=renderer(preset.export_renderer_preset_id) or preview,
            camera=resolved.camera,
            lights=resolved.lights,
            reflection_environment=resolved.reflection_environment,
            edge_style=preset.edge_style,
        )

    def resolve_environment(
        self,
        scene_preset_id: ScenePresetId,
        background: RgbaColor,
        floor_color_override: RgbColor | None = None,
    ) -> RenderEnvironment:
        """
        Resolve a scene preset environment against a render background color.
        """
        preset = self._get_scene_preset(scene_preset_id)
        definition = preset.environment
        floor_color = floor_color_override or _rgb_from_rgba(background)
        return RenderEnvironment(
            shadows=ShadowSettings(enabled=definition.shadows.enabled),
            floor=FloorSettings(
                enabled=definition.floor.enabled,
                color=floor_color,
                offset_z=definition.floor.offset_z,
                padding=definition.floor.padding,
            ),
        )

    def _get_camera_preset(self, camera_preset_id: CameraPresetId) -> CameraPreset:
        try:
            return self._camera_presets[camera_preset_id]
        except KeyError:
            raise UnknownCameraPresetError(
                f"Unknown camera preset {camera_preset_id.value!r}"
            ) from None

    def _get_lighting_preset(
        self,
        lighting_preset_id: LightingPresetId,
    ) -> LightingPreset:
        try:
            return self._lighting_presets[lighting_preset_id]
        except KeyError:
            raise UnknownLightingPresetError(
                f"Unknown lighting preset {lighting_preset_id.value!r}"
            ) from None

    def _get_scene_preset(
        self,
        scene_preset_id: ScenePresetId,
    ) -> ProjectScenePreset:
        try:
            return self._scene_presets[scene_preset_id]
        except KeyError:
            raise UnknownScenePresetError(
                f"Unknown scene preset {scene_preset_id.value!r}"
            ) from None

    def _evaluate_camera(self, camera) -> Camera:
        if isinstance(camera, DirectionalCameraDefinition):
            return DirectionalCamera(
                direction=self._geometry_evaluator.evaluate_direction_vector(
                    camera.direction
                ),
                up=self._geometry_evaluator.evaluate_direction_vector(camera.up),
            )

        if isinstance(camera, PositionalCameraDefinition):
            field_of_view = camera.field_of_view
            if field_of_view is not None:
                field_of_view = (
                    self._geometry_evaluator.quantity_resolver.resolve_angle(
                        self._formula_evaluator.evaluate(field_of_view)
                    )
                )

            return PositionalCamera(
                position=self._geometry_evaluator.evaluate_point(camera.position),
                target=self._geometry_evaluator.evaluate_point(camera.target),
                up=self._geometry_evaluator.evaluate_direction_vector(camera.up),
                field_of_view=field_of_view,
            )

        raise ScenePresetResolutionError(
            f"Unsupported camera type {type(camera).__name__}"
        )

    def _evaluate_light(self, light: LightDefinition) -> Light:
        if isinstance(light, AmbientLightDefinition):
            return AmbientLight(
                light.color,
                light.intensity,
                hemisphere_strength=light.hemisphere_strength,
                occlusion_strength=light.occlusion_strength,
                reflection_strength=light.reflection_strength,
            )

        if isinstance(light, DirectionalLightDefinition):
            return DirectionalLight(
                color=light.color,
                intensity=light.intensity,
                casts_shadows=light.casts_shadows,
                angular_size_degrees=light.angular_size_degrees,
                direction=self._geometry_evaluator.evaluate_direction_vector(
                    light.direction
                ),
            )

        if isinstance(light, PointLightDefinition):
            return PointLight(
                color=light.color,
                intensity=light.intensity,
                position=self._geometry_evaluator.evaluate_point(light.position),
                casts_shadows=light.casts_shadows,
            )

        raise ScenePresetResolutionError(
            f"Unsupported light type {type(light).__name__}"
        )


def _map_items_by_id(items):
    return {item.id: item for item in items}


def _rgb_from_rgba(color: RgbaColor) -> RgbColor:
    return RgbColor(color.red, color.green, color.blue)
