from __future__ import annotations

import dataclasses

from bricklib.project.rendering_preset_resolver import ProjectRenderingPresetResolver
from bricklib.registry.rendering import CameraPresetId, LightingPresetId, RenderPresetId
from bricklib.rendering.framing import CameraFraming
from bricklib.rendering.output import RenderOutput
from bricklib.rendering.scene import EdgeStyle, RenderPreset, RenderRequest, RenderScene

__all__ = [
    "ProjectRenderPresetFactory",
    "ProjectRenderPresetSpec",
    "ProjectRenderRequestBuilder",
    "ProjectRenderRequestSpec",
]


@dataclasses.dataclass(frozen=True)
class ProjectRenderPresetSpec:
    """
    Project-level render preset selection plus visual overrides.
    """

    render_preset_id: RenderPresetId
    name: str | None = None
    camera_preset_id: CameraPresetId | None = None
    lighting_preset_id: LightingPresetId | None = None
    edge_style: EdgeStyle | None = None


@dataclasses.dataclass(frozen=True)
class ProjectRenderRequestSpec:
    """
    Project-level render request description.
    """

    scene: RenderScene
    preset: ProjectRenderPresetSpec
    output: RenderOutput
    framing: CameraFraming | None = None


class ProjectRenderPresetFactory:
    """
    Builds renderer-ready render presets from project preset IDs.
    """

    def __init__(self, resolver: ProjectRenderingPresetResolver) -> None:
        self._resolver = resolver

    def build_preset(self, spec: ProjectRenderPresetSpec) -> RenderPreset:
        """
        Build a renderer-ready preset from a project preset and request overrides.
        """
        preset = self._resolver.resolve_render_preset(spec.render_preset_id)
        camera = (
            self._resolver.resolve_camera_preset(spec.camera_preset_id)
            if spec.camera_preset_id is not None
            else preset.camera
        )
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
            edge_style=(
                spec.edge_style if spec.edge_style is not None else preset.edge_style
            ),
        )


class ProjectRenderRequestBuilder:
    """
    Builds renderer-ready render requests from project preset IDs.
    """

    def __init__(self, preset_factory: ProjectRenderPresetFactory) -> None:
        self._preset_factory = preset_factory

    def build_request(self, spec: ProjectRenderRequestSpec) -> RenderRequest:
        """
        Build a renderer-ready request from a project-level request specification.
        """
        return RenderRequest(
            scene=spec.scene,
            preset=self._preset_factory.build_preset(spec.preset),
            output=spec.output,
            framing=spec.framing,
        )
