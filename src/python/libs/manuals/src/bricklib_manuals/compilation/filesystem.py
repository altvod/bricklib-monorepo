from __future__ import annotations

import dataclasses
import re
from pathlib import Path

from bricklib_manuals.compilation.model import (
    DEFAULT_MANUAL_MANIFEST_FILENAME,
    CompiledManualBuildInfo,
    CompiledManualManifest,
    CompiledManualStep,
    CompiledStepImageMetadata,
    CompiledStepImageRef,
)
from bricklib_manuals.compilation.serialization import (
    dump_manifest_yaml,
    load_manifest_yaml,
)
from bricklib_manuals.compilation.store import (
    BeginCompiledManualWriteRequest,
    CompiledManualStore,
    CompiledManualWriteSession,
    LoadCompiledManualManifestRequest,
    LoadCompiledStepImageRequest,
    WriteCompiledManualStepRequest,
)
from bricklib_rendering.composition.model import RasterImage

_IMAGE_DIR_NAME = "images"
_FILENAME_SAFE = re.compile(r"[^A-Za-z0-9_.-]+")


@dataclasses.dataclass(frozen=True)
class FileSystemCompiledManualStore(CompiledManualStore):
    """
    Reads and writes compiled manual bundles in a filesystem directory.
    """

    root_dir: Path | str
    manifest_filename: str = DEFAULT_MANUAL_MANIFEST_FILENAME

    def __post_init__(self) -> None:
        object.__setattr__(self, "root_dir", Path(self.root_dir))
        if not self.manifest_filename:
            raise ValueError("Compiled manual manifest filename cannot be empty")

    def begin_write(
        self,
        request: BeginCompiledManualWriteRequest,
    ) -> CompiledManualWriteSession:
        """
        Start writing a compiled manual bundle.
        """
        self.root_dir.mkdir(parents=True, exist_ok=True)
        self._images_dir.mkdir(parents=True, exist_ok=True)
        return _FileSystemCompiledManualWriteSession(
            root_dir=self.root_dir,
            manifest_path=self._manifest_path,
            images_dir=self._images_dir,
            build_info=request.build_info,
        )

    def load_manifest(
        self,
        request: LoadCompiledManualManifestRequest,
    ) -> CompiledManualManifest:
        """
        Load the compiled manual manifest without loading step image bytes.
        """
        del request
        return load_manifest_yaml(self._manifest_path.read_text())

    def load_step_image(self, request: LoadCompiledStepImageRequest) -> RasterImage:
        """
        Load one compiled manual step image from its manifest reference.
        """
        image_path = self.root_dir / request.image.path
        metadata = request.image.metadata
        return RasterImage(
            image=image_path.read_bytes(),
            mime_type=metadata.mime_type,
            pixel_size=metadata.pixel_size,
            physical_size=metadata.physical_size,
            resolution=metadata.resolution,
        )

    @property
    def _manifest_path(self) -> Path:
        return self.root_dir / self.manifest_filename

    @property
    def _images_dir(self) -> Path:
        return self.root_dir / _IMAGE_DIR_NAME


@dataclasses.dataclass
class _FileSystemCompiledManualWriteSession(CompiledManualWriteSession):
    """
    Filesystem-backed streaming compiled manual write session.
    """

    root_dir: Path
    manifest_path: Path
    images_dir: Path
    build_info: CompiledManualBuildInfo
    _steps: list[CompiledManualStep] = dataclasses.field(default_factory=list)
    _written_files: list[Path] = dataclasses.field(default_factory=list)
    _finished: bool = False

    def write_step(
        self,
        request: WriteCompiledManualStepRequest,
    ) -> CompiledManualStep:
        """
        Persist one compiled manual step and return its manifest entry.
        """
        self._ensure_open()
        image_ref = self._write_image(request) if request.image is not None else None
        step = CompiledManualStep(
            index=request.index,
            name=request.step_name,
            output_kind=request.output_kind,
            visible=request.visible,
            image=image_ref,
            tags=request.tags,
        )
        self._steps.append(step)
        return step

    def finish(self) -> CompiledManualManifest:
        """
        Finish the write session and return the completed manifest.
        """
        self._ensure_open()
        manifest = CompiledManualManifest(
            steps=tuple(self._steps),
            build_info=self.build_info,
        )
        self.manifest_path.write_text(dump_manifest_yaml(manifest))
        self._written_files.append(self.manifest_path)
        self._finished = True
        return manifest

    def abort(self) -> None:
        """
        Abort the write session and remove files written by this session.
        """
        if self._finished:
            return

        for path in reversed(self._written_files):
            try:
                path.unlink()
            except FileNotFoundError:
                pass
        self._steps.clear()
        self._finished = True

    def _write_image(
        self,
        request: WriteCompiledManualStepRequest,
    ) -> CompiledStepImageRef:
        image = request.image
        if image is None:
            raise ValueError("Cannot write empty compiled manual step image")

        filename = _step_image_filename(
            index=request.index,
            step_name=request.step_name,
            mime_type=image.mime_type,
        )
        path = self.images_dir / filename
        path.write_bytes(image.image)
        self._written_files.append(path)

        return CompiledStepImageRef(
            path=f"{_IMAGE_DIR_NAME}/{filename}",
            metadata=CompiledStepImageMetadata.from_raster_image(image),
        )

    def _ensure_open(self) -> None:
        if self._finished:
            raise RuntimeError("Compiled manual write session is already finished")


def _step_image_filename(index: int, step_name: str, mime_type: str) -> str:
    return f"{index:04d}-{_safe_filename_part(step_name)}.{_image_extension(mime_type)}"


def _safe_filename_part(value: str) -> str:
    sanitized = _FILENAME_SAFE.sub("-", value.strip()).strip("-")
    return sanitized or "step"


def _image_extension(mime_type: str) -> str:
    if mime_type == "image/png":
        return "png"
    if mime_type == "image/jpeg":
        return "jpg"
    if mime_type == "image/webp":
        return "webp"
    return "bin"
