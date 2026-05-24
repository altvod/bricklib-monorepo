from __future__ import annotations

import dataclasses

from bricklib.evaluation.geometry_evaluator import GeometryEvaluator
from bricklib.evaluation.parser.base import FormulaParser
from bricklib.evaluation.parser.lark.parser import LarkFormulaParser
from bricklib.ids.registry import CameraPresetId, LightingPresetId, RenderPresetId
from bricklib.project.formula_evaluator import (
    CircularVariableReferenceError,
    DuplicateVariableDefinitionError,
    ProjectFormulaEvaluator,
    UnknownVariableError,
)
from bricklib.project.model.registry import ProjectRegistry
from bricklib.registry.rendering import (
    AmbientLightDefinition,
    CameraPreset,
    DirectionalCameraDefinition,
    DirectionalLightDefinition,
    LightDefinition,
    LightingPreset,
    PointLightDefinition,
    PositionalCameraDefinition,
)
from bricklib.registry.rendering import (
    RenderPreset as ProjectRenderPreset,
)
from bricklib.rendering.camera import Camera, DirectionalCamera, PositionalCamera
from bricklib.rendering.lighting import (
    AmbientLight,
    DirectionalLight,
    Light,
    PointLight,
)
from bricklib.rendering.scene import RenderPreset

__all__ = [
    "CircularVariableReferenceError",
    "DuplicateVariableDefinitionError",
    "ProjectRenderingPresetResolver",
    "RenderingPresetResolutionError",
    "ResolvedRenderingPresets",
    "UnknownCameraPresetError",
    "UnknownLightingPresetError",
    "UnknownRenderPresetError",
    "UnknownVariableError",
]


class RenderingPresetResolutionError(Exception):
    """
    Base class for project rendering preset resolution failures.
    """


class UnknownCameraPresetError(RenderingPresetResolutionError):
    """
    Raised when a requested camera preset is absent from the registry.
    """


class UnknownLightingPresetError(RenderingPresetResolutionError):
    """
    Raised when a requested lighting preset is absent from the registry.
    """


class UnknownRenderPresetError(RenderingPresetResolutionError):
    """
    Raised when a requested render preset is absent from the registry.
    """


@dataclasses.dataclass(frozen=True)
class ResolvedRenderingPresets:
    """
    Renderer-ready camera and lighting presets resolved from a project registry.
    """

    camera: Camera
    lights: tuple[Light, ...]


class ProjectRenderingPresetResolver:
    """
    Resolves user-defined camera and lighting presets from a project registry.
    """

    def __init__(
        self,
        registry: ProjectRegistry,
        formula_parser: FormulaParser | None = None,
    ) -> None:
        formula_evaluator = ProjectFormulaEvaluator(
            registry.variable_definitions,
            formula_parser or LarkFormulaParser(),
        )
        self._camera_presets = _map_items_by_id(registry.camera_presets)
        self._lighting_presets = _map_items_by_id(registry.lighting_presets)
        self._render_presets = _map_items_by_id(registry.render_presets)
        self._formula_evaluator = formula_evaluator
        self._geometry_evaluator = GeometryEvaluator(formula_evaluator)

    def resolve(
        self,
        camera_preset_id: CameraPresetId,
        lighting_preset_id: LightingPresetId,
    ) -> ResolvedRenderingPresets:
        """
        Resolve a camera preset and a lighting preset as one render-ready bundle.
        """
        return ResolvedRenderingPresets(
            camera=self.resolve_camera_preset(camera_preset_id),
            lights=self.resolve_lighting_preset(lighting_preset_id),
        )

    def resolve_camera_preset(self, camera_preset_id: CameraPresetId) -> Camera:
        """
        Resolve and evaluate a camera preset.
        """
        return self._evaluate_camera(self._get_camera_preset(camera_preset_id).camera)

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

    def resolve_render_preset(self, render_preset_id: RenderPresetId) -> RenderPreset:
        """
        Resolve and evaluate a full project render preset.
        """
        preset = self._get_render_preset(render_preset_id)
        resolved = self.resolve(
            camera_preset_id=preset.camera_preset_id,
            lighting_preset_id=preset.lighting_preset_id,
        )
        return RenderPreset(
            name=preset.id.value,
            camera=resolved.camera,
            lights=resolved.lights,
            edge_style=preset.edge_style,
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

    def _get_render_preset(
        self,
        render_preset_id: RenderPresetId,
    ) -> ProjectRenderPreset:
        try:
            return self._render_presets[render_preset_id]
        except KeyError:
            raise UnknownRenderPresetError(
                f"Unknown render preset {render_preset_id.value!r}"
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

        raise RenderingPresetResolutionError(
            f"Unsupported camera type {type(camera).__name__}"
        )

    def _evaluate_light(self, light: LightDefinition) -> Light:
        if isinstance(light, AmbientLightDefinition):
            return AmbientLight(light.color, light.intensity)

        if isinstance(light, DirectionalLightDefinition):
            return DirectionalLight(
                color=light.color,
                intensity=light.intensity,
                direction=self._geometry_evaluator.evaluate_direction_vector(
                    light.direction
                ),
            )

        if isinstance(light, PointLightDefinition):
            return PointLight(
                color=light.color,
                intensity=light.intensity,
                position=self._geometry_evaluator.evaluate_point(light.position),
            )

        raise RenderingPresetResolutionError(
            f"Unsupported light type {type(light).__name__}"
        )


def _map_items_by_id(items):
    return {item.id: item for item in items}
