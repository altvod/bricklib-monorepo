from __future__ import annotations

import dataclasses
from pathlib import Path

from bricklib_core.ids.project import BrickSetId, ManualId, ManualStyleId
from bricklib_manuals.progress import (
    ManualProgressReporter,
    NullManualProgressReporter,
)
from bricklib_manuals.rendering.renderer import StepOutputRenderer
from bricklib_manuals.rendering.request import StepOutputRenderRequest
from bricklib_rendering.composition.model import RasterImage
from bricklib_rendering.output import ImageSize
from bricklib_workspace.manual.interpreter.brick_references import (
    ManualBrickReferenceMode,
)


@dataclasses.dataclass(frozen=True)
class ValidateManualSpec:
    """
    Application request for validating a BAMS manual script.
    """

    manual_id: ManualId
    syntax_only: bool = False
    manual_style_id: ManualStyleId | None = None
    brick_reference_mode: ManualBrickReferenceMode = ManualBrickReferenceMode.GLOBAL
    current_set_id: BrickSetId | None = None


@dataclasses.dataclass(frozen=True)
class ManualValidationResult:
    """
    Summary of a successfully validated BAMS manual script.
    """

    source_file: Path
    manual_id: ManualId
    syntax_only: bool
    step_count: int
    visible_output_count: int | None = None


@dataclasses.dataclass(frozen=True)
class CompileManualSpec:
    """
    Application request for compiling a BAMS manual into an image bundle.
    """

    manual_id: ManualId
    output_dir: Path
    manual_style_id: ManualStyleId | None = None
    brick_reference_mode: ManualBrickReferenceMode = ManualBrickReferenceMode.GLOBAL
    current_set_id: BrickSetId | None = None
    progress_reporter: ManualProgressReporter = dataclasses.field(
        default_factory=NullManualProgressReporter
    )
    content: str | None = None


@dataclasses.dataclass(frozen=True)
class ManualCompilationFileResult:
    """
    File-oriented summary of a compiled manual bundle.
    """

    source_file: Path
    manual_id: ManualId
    output_dir: Path
    manifest_file: Path
    step_count: int
    image_count: int


@dataclasses.dataclass(frozen=True)
class ManualStepPreviewOutputSpec:
    """
    Output target for one BAMS manual step preview.
    """

    step_index: int
    output_file: Path


@dataclasses.dataclass(frozen=True)
class RenderManualStepPreviewsSpec:
    """
    Application request for rendering multiple unsaved BAMS step previews.
    """

    content: str
    outputs: tuple[ManualStepPreviewOutputSpec, ...]
    output_size: ImageSize | None = None
    manual_style_id: ManualStyleId | None = None
    brick_reference_mode: ManualBrickReferenceMode = ManualBrickReferenceMode.GLOBAL
    current_set_id: BrickSetId | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "outputs", tuple(self.outputs))
        if not self.outputs:
            raise ValueError("Manual step preview rendering needs at least one output")


@dataclasses.dataclass(frozen=True)
class ManualStepPreviewRenderResult:
    """
    File-oriented summary of rendering one BAMS step preview in a batch.
    """

    step_index: int
    step_name: str
    output_file: Path
    mime_type: str
    pixel_size: ImageSize


@dataclasses.dataclass(frozen=True)
class ManualStepPreviewsRenderResult:
    """
    Summary of rendering BAMS step previews in one manual playback.
    """

    steps: tuple[ManualStepPreviewRenderResult, ...]

    def __post_init__(self) -> None:
        object.__setattr__(self, "steps", tuple(self.steps))


class ValidationStepOutputRenderer(StepOutputRenderer):
    """
    Step output renderer that exercises manual execution without rendering images.
    """

    def render(self, request: StepOutputRenderRequest) -> RasterImage | None:
        """
        Accept one step output and intentionally produce no image.
        """
        del request
        return None


def compile_bundle(
    app, directory, *, manual_id, content, manual_style_id, current_set_id
):
    """Package one draft in the operation's isolated output directory."""
    from shutil import make_archive

    folder = Path(directory) / "bundle"
    app.compile_manual(
        CompileManualSpec(
            manual_id=ManualId(manual_id),
            output_dir=folder,
            manual_style_id=ManualStyleId(manual_style_id) if manual_style_id else None,
            current_set_id=BrickSetId(current_set_id) if current_set_id else None,
            content=content,
        )
    )
    archive = make_archive(str(folder), "zip", folder)
    return dict(filename="manual.zip", mime_type="application/zip", path=archive)
