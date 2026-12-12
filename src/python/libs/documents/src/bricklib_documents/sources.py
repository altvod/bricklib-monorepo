from __future__ import annotations

import abc
import dataclasses
import enum
import hashlib
from collections.abc import Callable
from pathlib import Path

from bricklib_core.ids.project import ManualId, ManualStyleId
from bricklib_documents.errors import DocumentSourceError
from bricklib_manuals.compilation.filesystem import FileSystemCompiledManualStore
from bricklib_manuals.compilation.model import CompiledManualManifest
from bricklib_manuals.compilation.store import (
    CompiledManualStore,
    LoadCompiledManualManifestRequest,
    LoadCompiledStepImageRequest,
)
from bricklib_manuals.progress import ManualProgressReporter, NullManualProgressReporter
from bricklib_manuals.tags import normalize_step_tags
from bricklib_rendering.composition.model import RasterImage
from bricklib_rendering.composition.pillow import (
    import_pillow_image_composer_dependencies,
)
from bricklib_rendering.output import ImageSize


@dataclasses.dataclass(frozen=True)
class ManualReference:
    """
    Project-local reference to a manual source script.
    """

    id: ManualId | str

    def __post_init__(self) -> None:
        if isinstance(self.id, ManualId):
            manual_id = self.id
        else:
            manual_id = ManualId(self.id)
        object.__setattr__(self, "id", manual_id)


@dataclasses.dataclass(frozen=True)
class ManualStyleReference:
    """
    Project-local reference to a manual visual style.
    """

    id: ManualStyleId | str

    def __post_init__(self) -> None:
        if isinstance(self.id, ManualStyleId):
            manual_style_id = self.id
        else:
            manual_style_id = ManualStyleId(self.id)
        object.__setattr__(self, "id", manual_style_id)


class ManualCompilationMode(enum.Enum):
    """
    Controls how document generation interacts with manual compilation.
    """

    COMPILE_ONLY = "compile-only"
    REQUIRE_COMPILED = "require-compiled"
    COMPILE_IF_STALE = "compile-if-stale"
    FORCE_COMPILE = "force-compile"


@dataclasses.dataclass(frozen=True)
class DocumentBuildOptions:
    """
    Runtime options for resolving document section content during build/export.
    """

    compiled_manuals_base_dir: Path | str
    manual_compilation_mode: ManualCompilationMode = (
        ManualCompilationMode.COMPILE_IF_STALE
    )

    def __post_init__(self) -> None:
        object.__setattr__(
            self,
            "compiled_manuals_base_dir",
            Path(self.compiled_manuals_base_dir),
        )


class DocumentContentSource(abc.ABC):
    """
    Base class for document content sources.
    """

    @abc.abstractmethod
    def __init__(self) -> None:
        """
        Initialize a document content source.
        """


@dataclasses.dataclass(frozen=True)
class ImageDirectorySource(DocumentContentSource):
    """
    Document source backed by all supported images in a directory.
    """

    path: Path | str

    def __post_init__(self) -> None:
        object.__setattr__(self, "path", Path(self.path))


@dataclasses.dataclass(frozen=True)
class ImageListSource(DocumentContentSource):
    """
    Document source backed by an explicit image path sequence.
    """

    paths: tuple[Path | str, ...]

    def __post_init__(self) -> None:
        paths = tuple(Path(path) for path in self.paths)
        if not paths:
            raise ValueError("Image list source must contain at least one path")
        object.__setattr__(self, "paths", paths)


@dataclasses.dataclass(frozen=True)
class ResolvedDocumentImage:
    """
    One resolved image available to a document section.
    """

    image: RasterImage
    label: str | None = None
    tags: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(self, "tags", normalize_step_tags(self.tags))


@dataclasses.dataclass(frozen=True)
class ResolvedInventoryItem:
    """
    One resolved set inventory item available to an inventory section.
    """

    materialized_brick_id: str
    count: int
    image: RasterImage
    label: str | None = None

    def __post_init__(self) -> None:
        if not self.materialized_brick_id:
            raise ValueError("Inventory item materialized brick ID cannot be empty")
        if self.count <= 0:
            raise ValueError("Inventory item count must be positive")


@dataclasses.dataclass(frozen=True)
class ResolvedSectionContent:
    """
    Resolved ordered content for one section.
    """

    images: tuple[ResolvedDocumentImage, ...] = ()
    inventory_items: tuple[ResolvedInventoryItem, ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(self, "images", tuple(self.images))
        object.__setattr__(self, "inventory_items", tuple(self.inventory_items))


class ManualCompilerService(abc.ABC):
    """
    Base class for services that compile project manual scripts.
    """

    @abc.abstractmethod
    def compile_manual(
        self,
        reference: ManualReference,
        output_dir: Path,
        *,
        manual_style: ManualStyleReference | None = None,
        progress_reporter: ManualProgressReporter | None = None,
    ) -> None:
        """
        Compile the referenced manual into the given output directory.
        """


class ManualFreshnessChecker(abc.ABC):
    """
    Base class for checking compiled manual freshness.
    """

    @abc.abstractmethod
    def is_fresh(
        self,
        reference: ManualReference,
        manifest: CompiledManualManifest,
        *,
        manual_style: ManualStyleReference | None = None,
    ) -> bool:
        """
        Return whether a compiled manual manifest is fresh for the reference.
        """


class SourcePathFreshnessChecker(ManualFreshnessChecker):
    """
    Minimal freshness checker that matches manifest source path metadata.
    """

    def is_fresh(
        self,
        reference: ManualReference,
        manifest: CompiledManualManifest,
        *,
        manual_style: ManualStyleReference | None = None,
    ) -> bool:
        """
        Return whether manifest source metadata points at the same manual path.
        """
        source = manifest.build_info.source
        return source is not None and source.manual_id == reference.id.value


@dataclasses.dataclass(frozen=True)
class SourceHashFreshnessChecker(ManualFreshnessChecker):
    """
    Freshness checker that compares source path and SHA-256 hash metadata.
    """

    project_dir: Path | str

    def __post_init__(self) -> None:
        object.__setattr__(self, "project_dir", Path(self.project_dir))

    def is_fresh(
        self,
        reference: ManualReference,
        manifest: CompiledManualManifest,
        *,
        manual_style: ManualStyleReference | None = None,
    ) -> bool:
        """
        Return whether manifest source metadata matches the current source file.
        """
        source = manifest.build_info.source
        if source is None or source.manual_id != reference.id.value:
            return False

        source_path = self.project_dir / source.path
        if not source_path.is_file():
            return False

        return source.hash == _hash_file(source_path)


class InventoryContentResolver(abc.ABC):
    """
    Base class for resolving set inventory document content.
    """

    @abc.abstractmethod
    def resolve_inventory(
        self,
        section,
        *,
        current_set_id: str | None = None,
    ) -> ResolvedSectionContent:
        """
        Resolve an inventory section into ordered inventory items.
        """


@dataclasses.dataclass(frozen=True)
class DocumentSourceResolver:
    """
    Resolves document section content sources into raster images.
    """

    project_dir: Path | str
    manual_compiler: ManualCompilerService | None = None
    freshness_checker: ManualFreshnessChecker = dataclasses.field(
        default_factory=SourcePathFreshnessChecker
    )
    build_options: DocumentBuildOptions | None = None
    compiled_store_factory: Callable[[Path], CompiledManualStore] = (
        FileSystemCompiledManualStore
    )

    def __post_init__(self) -> None:
        object.__setattr__(self, "project_dir", Path(self.project_dir))

    def resolve(self, source: DocumentContentSource) -> ResolvedSectionContent:
        """
        Resolve a content source into ordered document images.
        """
        if isinstance(source, ImageDirectorySource):
            return self._resolve_image_directory(source)
        if isinstance(source, ImageListSource):
            return self._resolve_image_list(source.paths)

        raise DocumentSourceError(
            f"Unsupported document source {type(source).__name__}"
        )

    def resolve_manual(
        self,
        manual: ManualReference,
        *,
        manual_style: ManualStyleReference | None = None,
        progress_reporter: ManualProgressReporter | None = None,
    ) -> ResolvedSectionContent:
        """
        Resolve a project manual reference into ordered rendered page images.
        """
        return self._resolve_manual(
            manual,
            manual_style=manual_style,
            progress_reporter=progress_reporter or NullManualProgressReporter(),
        )

    def resolve_image_path(self, path: Path | str) -> ResolvedDocumentImage:
        """
        Resolve one project-relative image path for a layered page image layer.
        """
        resolved_path = self._resolve_path(Path(path))
        if not resolved_path.is_file():
            raise DocumentSourceError(f"Image file does not exist: {resolved_path}")
        return ResolvedDocumentImage(
            image=_load_raster_image(resolved_path),
            label=resolved_path.stem,
        )

    def _resolve_manual(
        self,
        manual: ManualReference,
        *,
        manual_style: ManualStyleReference | None = None,
        progress_reporter: ManualProgressReporter | None = None,
    ) -> ResolvedSectionContent:
        if self.build_options is None:
            raise DocumentSourceError("Manual document sections require build options")
        progress_reporter = progress_reporter or NullManualProgressReporter()

        output_dir = _compiled_manual_output_dir(
            self.build_options.compiled_manuals_base_dir,
            manual,
        )
        store = self.compiled_store_factory(output_dir)
        manifest = self._load_manifest_if_present(store)
        mode = self.build_options.manual_compilation_mode
        should_compile = mode == ManualCompilationMode.FORCE_COMPILE

        if mode == ManualCompilationMode.REQUIRE_COMPILED:
            if manifest is None:
                raise DocumentSourceError(
                    f"Manual {manual.id.value} is not compiled at {output_dir}"
                )
            if not self.freshness_checker.is_fresh(
                manual,
                manifest,
                manual_style=manual_style,
            ):
                raise DocumentSourceError(
                    f"Compiled manual {output_dir} is stale for {manual.id.value}"
                )
        elif mode == ManualCompilationMode.COMPILE_ONLY:
            self._compile_manual(
                manual,
                output_dir,
                manual_style=manual_style,
                progress_reporter=progress_reporter,
            )
            return ResolvedSectionContent()
        elif mode == ManualCompilationMode.COMPILE_IF_STALE:
            should_compile = manifest is None or not self.freshness_checker.is_fresh(
                manual,
                manifest,
                manual_style=manual_style,
            )

        if should_compile:
            self._compile_manual(
                manual,
                output_dir,
                manual_style=manual_style,
                progress_reporter=progress_reporter,
            )
            manifest = store.load_manifest(LoadCompiledManualManifestRequest())

        if manifest is None:
            manifest = store.load_manifest(LoadCompiledManualManifestRequest())

        return self._resolve_compiled_manual(store, manifest)

    def _resolve_compiled_manual(
        self,
        store: CompiledManualStore,
        manifest: CompiledManualManifest | None = None,
    ) -> ResolvedSectionContent:
        manifest = manifest or store.load_manifest(LoadCompiledManualManifestRequest())
        images = []
        for step in manifest.steps:
            if not step.visible or step.image is None:
                continue
            image = store.load_step_image(LoadCompiledStepImageRequest(step.image))
            images.append(
                ResolvedDocumentImage(
                    image=image,
                    label=step.name,
                    tags=step.tags,
                )
            )

        return ResolvedSectionContent(tuple(images))

    def _resolve_image_directory(
        self,
        source: ImageDirectorySource,
    ) -> ResolvedSectionContent:
        directory = self._resolve_path(source.path)
        if not directory.is_dir():
            raise DocumentSourceError(f"Image directory does not exist: {directory}")

        paths = tuple(
            path
            for path in sorted(directory.iterdir())
            if path.is_file() and _is_supported_image_path(path)
        )
        return self._resolve_image_list(paths)

    def _resolve_image_list(
        self,
        paths: tuple[Path | str, ...],
    ) -> ResolvedSectionContent:
        images = []
        for path in paths:
            images.append(self.resolve_image_path(path))
        return ResolvedSectionContent(tuple(images))

    def _compile_manual(
        self,
        reference: ManualReference,
        output_dir: Path,
        *,
        manual_style: ManualStyleReference | None = None,
        progress_reporter: ManualProgressReporter | None = None,
    ) -> None:
        if self.manual_compiler is None:
            raise DocumentSourceError("Manual compilation requires a compiler service")
        self.manual_compiler.compile_manual(
            reference,
            output_dir,
            manual_style=manual_style,
            progress_reporter=progress_reporter or NullManualProgressReporter(),
        )

    def _load_manifest_if_present(
        self,
        store: CompiledManualStore,
    ) -> CompiledManualManifest | None:
        try:
            return store.load_manifest(LoadCompiledManualManifestRequest())
        except FileNotFoundError:
            return None

    def _resolve_path(self, path: Path) -> Path:
        if path.is_absolute():
            return path
        return self.project_dir / path


def _load_raster_image(path: Path) -> RasterImage:
    dependencies = import_pillow_image_composer_dependencies()
    image = dependencies.image.open(path)
    pixel_size = ImageSize(width_px=image.width, height_px=image.height)
    return RasterImage(
        image=path.read_bytes(),
        mime_type=_mime_type_for_image(path, image.format),
        pixel_size=pixel_size,
    )


def _mime_type_for_image(path: Path, image_format: str | None) -> str:
    if image_format:
        normalized = image_format.lower()
        if normalized == "jpeg":
            return "image/jpeg"
        if normalized == "png":
            return "image/png"
        if normalized == "webp":
            return "image/webp"

    extension = path.suffix.lower()
    if extension in (".jpg", ".jpeg"):
        return "image/jpeg"
    if extension == ".png":
        return "image/png"
    if extension == ".webp":
        return "image/webp"
    return "application/octet-stream"


def _is_supported_image_path(path: Path) -> bool:
    return path.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp")


def _compiled_manual_output_dir(base_dir: Path, reference: ManualReference) -> Path:
    return base_dir / reference.id.value


def _hash_file(path: Path) -> str:
    digest = hashlib.sha256()
    digest.update(path.read_bytes())
    return digest.hexdigest()
