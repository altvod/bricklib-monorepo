from __future__ import annotations

import abc
import dataclasses

from bricklib_manuals.compilation.model import (
    CompiledManualBuildInfo,
    CompiledManualManifest,
    CompiledManualStep,
    CompiledStepImageRef,
    StepOutputKind,
)
from bricklib_manuals.tags import normalize_step_tags
from bricklib_rendering.composition.model import RasterImage


@dataclasses.dataclass(frozen=True)
class BeginCompiledManualWriteRequest:
    """
    Request to start writing a compiled manual bundle.
    """

    build_info: CompiledManualBuildInfo = dataclasses.field(
        default_factory=CompiledManualBuildInfo
    )


@dataclasses.dataclass(frozen=True)
class WriteCompiledManualStepRequest:
    """
    Request to write one compiled manual step and its optional image.
    """

    index: int
    step_name: str
    output_kind: StepOutputKind
    visible: bool
    image: RasterImage | None = None
    tags: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if self.index <= 0:
            raise ValueError("Compiled manual step index must be positive")
        if not self.step_name:
            raise ValueError("Compiled manual step name cannot be empty")
        if self.output_kind == StepOutputKind.NO_OUTPUT and self.image is not None:
            raise ValueError("No-output compiled manual steps cannot write images")
        object.__setattr__(self, "tags", normalize_step_tags(self.tags))


@dataclasses.dataclass(frozen=True)
class LoadCompiledManualManifestRequest:
    """
    Request to load the manifest for a compiled manual bundle.
    """


@dataclasses.dataclass(frozen=True)
class LoadCompiledStepImageRequest:
    """
    Request to load one compiled manual step image.
    """

    image: CompiledStepImageRef


class CompiledManualWriteSession(abc.ABC):
    """
    Base class for streaming writes of compiled manual steps.
    """

    @abc.abstractmethod
    def write_step(
        self,
        request: WriteCompiledManualStepRequest,
    ) -> CompiledManualStep:
        """
        Persist one compiled manual step and return its manifest entry.
        """

    @abc.abstractmethod
    def finish(self) -> CompiledManualManifest:
        """
        Finish the write session and return the completed manifest.
        """

    @abc.abstractmethod
    def abort(self) -> None:
        """
        Abort the write session and discard incomplete output where possible.
        """


class CompiledManualStore(abc.ABC):
    """
    Base class for reading and writing compiled manual bundles.
    """

    @abc.abstractmethod
    def begin_write(
        self,
        request: BeginCompiledManualWriteRequest,
    ) -> CompiledManualWriteSession:
        """
        Start writing a compiled manual bundle.
        """

    @abc.abstractmethod
    def load_manifest(
        self,
        request: LoadCompiledManualManifestRequest,
    ) -> CompiledManualManifest:
        """
        Load the compiled manual manifest without loading step image bytes.
        """

    @abc.abstractmethod
    def load_step_image(self, request: LoadCompiledStepImageRequest) -> RasterImage:
        """
        Load one compiled manual step image from its manifest reference.
        """
