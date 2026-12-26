from __future__ import annotations

import dataclasses

from bricklib_core.ids.asset_library import (
    CameraPresetId,
    LightingPresetId,
    ScenePresetId,
)
from bricklib_rendering.camera import Camera
from bricklib_rendering.framing import CameraFraming
from bricklib_rendering.output import RenderOutput
from bricklib_rendering.scene import (
    EdgeStyle,
    RenderEnvironment,
    RenderRequest,
    RenderScene,
    ScenePreset,
)
from bricklib_workspace.project.scene_preset_resolver import ProjectScenePresetResolver

__all__ = [
    "ProjectScenePresetFactory",
    "ProjectScenePresetSpec",
    "ProjectRenderRequestBuilder",
    "ProjectRenderRequestSpec",
]


@dataclasses.dataclass(frozen=True)
class ProjectScenePresetSpec:
    """
    Project-level scene preset selection plus visual overrides.
    """

    scene_preset_id: ScenePresetId
    name: str | None = None
    camera_preset_id: CameraPresetId | None = None
    lighting_preset_id: LightingPresetId | None = None
    camera_override: Camera | None = None
    edge_style: EdgeStyle | None = None


@dataclasses.dataclass(frozen=True)
class ProjectRenderRequestSpec:
    """
    Project-level render request description.
    """

    scene: RenderScene
    scene_preset: ProjectScenePresetSpec
    output: RenderOutput
    framing: CameraFraming | None = None


class ProjectScenePresetFactory:
    """
    Builds renderer-ready scene presets from project preset IDs.
    """

    def __init__(self, resolver: ProjectScenePresetResolver) -> None:
        self._resolver = resolver

    def build_scene_preset(self, spec: ProjectScenePresetSpec) -> ScenePreset:
        """
        Build a renderer-ready scene preset from a project preset and overrides.
        """
        preset = self._resolver.resolve_scene_preset(spec.scene_preset_id)
        camera = (
            self._resolver.resolve_camera_preset(spec.camera_preset_id)
            if spec.camera_preset_id is not None
            else preset.camera
        )
        if spec.camera_override is not None:
            camera = spec.camera_override
        lights = (
            self._resolver.resolve_lighting_preset(spec.lighting_preset_id)
            if spec.lighting_preset_id is not None
            else preset.lights
        )
        return dataclasses.replace(
            preset,
            name=spec.name if spec.name is not None else preset.name,
            camera=camera,
            lights=lights,
            reflection_environment=(
                self._resolver.resolve_reflection_environment(spec.lighting_preset_id)
                if spec.lighting_preset_id is not None
                else preset.reflection_environment
            ),
            edge_style=(
                spec.edge_style if spec.edge_style is not None else preset.edge_style
            ),
        )

    def build_environment(
        self,
        spec: ProjectScenePresetSpec,
        scene: RenderScene,
    ) -> RenderEnvironment:
        """
        Build a renderer-ready environment from a project scene preset.
        """
        return self._resolver.resolve_environment(
            spec.scene_preset_id,
            scene.background,
        )


class ProjectRenderRequestBuilder:
    """
    Builds renderer-ready render requests from project preset IDs.
    """

    def __init__(self, preset_factory: ProjectScenePresetFactory) -> None:
        self._preset_factory = preset_factory

    def build_request(self, spec: ProjectRenderRequestSpec) -> RenderRequest:
        """
        Build a renderer-ready request from a project-level request specification.
        """
        return RenderRequest(
            scene=spec.scene,
            scene_preset=self._preset_factory.build_scene_preset(spec.scene_preset),
            output=spec.output,
            framing=spec.framing,
            environment=self._preset_factory.build_environment(
                spec.scene_preset,
                spec.scene,
            ),
        )
