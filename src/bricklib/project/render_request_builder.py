from __future__ import annotations

import dataclasses

from bricklib.project.rendering_preset_resolver import ProjectRenderingPresetResolver
from bricklib.registry.rendering import CameraPresetId, LightingPresetId
from bricklib.rendering.framing import CameraFraming
from bricklib.rendering.output import RenderOutput
from bricklib.rendering.scene import RenderPreset, RenderRequest, RenderScene

__all__ = [
    "ProjectRenderPresetFactory",
    "ProjectRenderPresetSpec",
    "ProjectRenderRequestBuilder",
    "ProjectRenderRequestSpec",
]


@dataclasses.dataclass(frozen=True)
class ProjectRenderPresetSpec:
    """
    Project-level render preset selection plus request-local render settings.
    """

    name: str
    camera_preset_id: CameraPresetId
    lighting_preset_id: LightingPresetId
    output: RenderOutput
    framing: CameraFraming | None


@dataclasses.dataclass(frozen=True)
class ProjectRenderRequestSpec:
    """
    Project-level render request description.
    """

    scene: RenderScene
    preset: ProjectRenderPresetSpec


class ProjectRenderPresetFactory:
    """
    Builds renderer-ready render presets from project preset IDs.
    """

    def __init__(self, resolver: ProjectRenderingPresetResolver) -> None:
        self._resolver = resolver

    def build_preset(self, spec: ProjectRenderPresetSpec) -> RenderPreset:
        """
        Build a renderer-ready preset from a project-level preset specification.
        """
        resolved = self._resolver.resolve(
            camera_preset_id=spec.camera_preset_id,
            lighting_preset_id=spec.lighting_preset_id,
        )
        return RenderPreset(
            name=spec.name,
            output=spec.output,
            camera=resolved.camera,
            framing=spec.framing,
            lights=resolved.lights,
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
        )
