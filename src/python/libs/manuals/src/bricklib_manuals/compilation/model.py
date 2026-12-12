from __future__ import annotations

import dataclasses
import enum

from bricklib_manuals.tags import normalize_step_tags
from bricklib_rendering.composition.model import RasterImage
from bricklib_rendering.output import ImageSize, OutputResolution, PhysicalSize

COMPILED_MANUAL_SCHEMA_VERSION = 3
DEFAULT_MANUAL_MANIFEST_FILENAME = "manual-manifest.yaml"


class StepOutputKind(enum.Enum):
    """
    Serializable category of output produced by a compiled manual step.
    """

    NO_OUTPUT = "no-output"
    SUBASSEMBLY = "subassembly"
    SUBASSEMBLY_REPETITION = "subassembly-repetition"
    BUFFER = "buffer"
    COMPLEX = "complex"


@dataclasses.dataclass(frozen=True)
class CompiledStepImageMetadata:
    """
    Metadata required to reconstruct a raster image without loading its bytes.
    """

    mime_type: str
    pixel_size: ImageSize
    physical_size: PhysicalSize | None = None
    resolution: OutputResolution | None = None

    def __post_init__(self) -> None:
        if not self.mime_type:
            raise ValueError("Compiled step image MIME type cannot be empty")

    @classmethod
    def from_raster_image(cls, image: RasterImage) -> CompiledStepImageMetadata:
        """
        Create image metadata from an in-memory raster image.
        """
        return cls(
            mime_type=image.mime_type,
            pixel_size=image.pixel_size,
            physical_size=image.physical_size,
            resolution=image.resolution,
        )


@dataclasses.dataclass(frozen=True)
class CompiledStepImageRef:
    """
    Manifest reference to an image file belonging to one compiled manual step.
    """

    path: str
    metadata: CompiledStepImageMetadata

    def __post_init__(self) -> None:
        if not self.path:
            raise ValueError("Compiled step image path cannot be empty")


@dataclasses.dataclass(frozen=True)
class CompiledManualStep:
    """
    One compiled manual step entry stored in the manual manifest.
    """

    index: int
    name: str
    output_kind: StepOutputKind
    visible: bool
    image: CompiledStepImageRef | None = None
    tags: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if self.index <= 0:
            raise ValueError("Compiled manual step index must be positive")
        if not self.name:
            raise ValueError("Compiled manual step name cannot be empty")
        if self.output_kind == StepOutputKind.NO_OUTPUT and self.image is not None:
            raise ValueError("No-output compiled manual steps cannot reference images")
        object.__setattr__(self, "tags", normalize_step_tags(self.tags))


@dataclasses.dataclass(frozen=True)
class CompiledManualSourceInfo:
    """
    Source file metadata used to check compiled manual freshness.
    """

    manual_id: str
    path: str
    hash: str

    def __post_init__(self) -> None:
        if not self.manual_id:
            raise ValueError("Compiled manual source ID cannot be empty")
        if not self.path:
            raise ValueError("Compiled manual source path cannot be empty")
        if not self.hash:
            raise ValueError("Compiled manual source hash cannot be empty")


@dataclasses.dataclass(frozen=True)
class CompiledManualDependencyInfo:
    """
    One hashed source dependency used to check compiled manual freshness.
    """

    type: str
    id: str
    hash: str

    def __post_init__(self) -> None:
        if not self.type:
            raise ValueError("Compiled manual dependency type cannot be empty")
        if not self.id:
            raise ValueError("Compiled manual dependency ID cannot be empty")
        if not self.hash:
            raise ValueError("Compiled manual dependency hash cannot be empty")


@dataclasses.dataclass(frozen=True)
class CompiledManualCompilerInfo:
    """
    Compiler and configuration metadata used to check compiled manual freshness.
    """

    version: str | None = None
    config_hash: str | None = None

    def __post_init__(self) -> None:
        if self.version == "":
            raise ValueError("Compiled manual compiler version cannot be empty")
        if self.config_hash == "":
            raise ValueError("Compiled manual compiler config hash cannot be empty")


@dataclasses.dataclass(frozen=True)
class CompiledManualBuildInfo:
    """
    Optional metadata describing how a compiled manual bundle was produced.
    """

    source_name: str | None = None
    source: CompiledManualSourceInfo | None = None
    dependencies: tuple[CompiledManualDependencyInfo, ...] = dataclasses.field(
        default_factory=tuple
    )
    compiler: CompiledManualCompilerInfo | None = None

    def __post_init__(self) -> None:
        if self.source_name == "":
            raise ValueError("Compiled manual source name cannot be empty")
        object.__setattr__(
            self,
            "dependencies",
            tuple(
                sorted(
                    self.dependencies,
                    key=lambda dependency: (dependency.type, dependency.id),
                )
            ),
        )


@dataclasses.dataclass(frozen=True)
class CompiledManualManifest:
    """
    Reusable manifest for a compiled manual image bundle.
    """

    steps: tuple[CompiledManualStep, ...]
    schema_version: int = COMPILED_MANUAL_SCHEMA_VERSION
    build_info: CompiledManualBuildInfo = dataclasses.field(
        default_factory=CompiledManualBuildInfo
    )

    def __post_init__(self) -> None:
        if self.schema_version <= 0:
            raise ValueError("Compiled manual schema version must be positive")

        object.__setattr__(self, "steps", tuple(self.steps))
        indexes = [step.index for step in self.steps]
        if len(set(indexes)) != len(indexes):
            raise ValueError("Compiled manual step indexes must be unique")
