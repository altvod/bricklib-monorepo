from __future__ import annotations

import dataclasses
from pathlib import Path

from bricklib.ids.registry import BrickSetId, ManualStyleId
from bricklib.manual.interpreter.brick_references import ManualBrickReferenceMode
from bricklib.manual.rendering.renderer import StepOutputRenderer
from bricklib.manual.rendering.request import StepOutputRenderRequest
from bricklib.rendering.composition.model import RasterImage


@dataclasses.dataclass(frozen=True)
class ValidateManualSpec:
    """
    Application request for validating a BAMS manual script.
    """

    source_file: Path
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
    syntax_only: bool
    step_count: int
    visible_output_count: int | None = None


@dataclasses.dataclass(frozen=True)
class CompileManualSpec:
    """
    Application request for compiling a BAMS manual into an image bundle.
    """

    source_file: Path
    output_dir: Path
    manual_style_id: ManualStyleId | None = None
    brick_reference_mode: ManualBrickReferenceMode = ManualBrickReferenceMode.GLOBAL
    current_set_id: BrickSetId | None = None


@dataclasses.dataclass(frozen=True)
class ManualCompilationFileResult:
    """
    File-oriented summary of a compiled manual bundle.
    """

    source_file: Path
    output_dir: Path
    manifest_file: Path
    step_count: int
    image_count: int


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
