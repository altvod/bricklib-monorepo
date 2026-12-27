"""Optional Cycles still renderer. Blender runs outside the host Python environment."""

from __future__ import annotations

import io
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from bricklib_core.orchestration.cancellation import raise_if_cancelled
from bricklib_rendering.engines import Configuration
from bricklib_rendering.errors import MissingRenderDependencyError, RenderBackendError
from bricklib_rendering.renderer import Renderer
from bricklib_rendering.result import RenderResult
from bricklib_rendering_pyrender.cycles_scene import write_scene
from bricklib_rendering_pyrender.cycles_worker import worker
from bricklib_rendering_pyrender.renderer import TrimeshPyrenderRenderer

_DRIVER = Path(__file__).with_name("_blender.py")


def _executable() -> Path:
    override = os.environ.get("BRICKLIB_BLENDER")
    binary = shutil.which(override or "blender")
    if not binary and not override and sys.platform == "darwin":
        binary = shutil.which("/Applications/Blender.app/Contents/MacOS/Blender")
    if not binary:
        raise MissingRenderDependencyError(
            "Cycles requires Blender 4.0 or later with Cycles. "
            "Set BRICKLIB_BLENDER or choose a Pyrender preset."
        )
    return Path(binary).resolve()


def _run(command, directory):
    # Avoid loading project startup files, user preferences or the host virtualenv.
    with (directory / "blender.log").open("w+b") as log:
        try:
            with subprocess.Popen(
                command,
                cwd=directory,
                stdin=subprocess.DEVNULL,
                stdout=log,
                stderr=subprocess.STDOUT,
            ) as proc:
                try:
                    while proc.poll() is None:
                        raise_if_cancelled()
                        try:
                            proc.wait(timeout=0.25)
                        except subprocess.TimeoutExpired:
                            continue
                finally:
                    if proc.poll() is None:
                        proc.kill()
        except OSError as exc:
            raise RenderBackendError(f"Could not launch Blender: {exc}") from exc
        if proc.returncode or not (directory / "image.png").is_file():
            log.seek(max(0, log.tell() - 1400))
            detail = log.read().decode(errors="replace").strip()
            raise RenderBackendError(
                f"Cycles render failed ({proc.returncode}). {detail}"
            )


class CyclesRenderer(Renderer):
    """Reuse the resolved scene and framing without running OpenGL rasterization."""

    def __init__(self, source: TrimeshPyrenderRenderer, config: Configuration):
        self.source = source
        if config.engine != "cycles":
            raise ValueError("Expected a Cycles configuration.")
        settings = dict(config.settings)
        self.samples = settings["max_samples"]
        self.denoising = settings["denoising"]
        self.binary = _executable()
        self.device = os.environ.get("BRICKLIB_CYCLES_DEVICE", "AUTO").upper()
        if self.device not in ("AUTO", "METAL", "CPU"):
            raise ValueError("BRICKLIB_CYCLES_DEVICE must be AUTO, METAL or CPU.")

    def cache_identity(self):
        return ("cycles-v3", self.samples, self.denoising, *self._worker_identity())

    def _worker_identity(self):
        stat = self.binary.stat()
        return (
            self.device,
            str(self.binary),
            stat.st_size,
            stat.st_mtime_ns,
        )

    def resolve_camera_frame(self, request):
        return self.source.resolve_camera_frame(request)

    def render(self, request):
        raise_if_cancelled()
        scene, output = self.source.prepare_scene(request)
        deps = self.source.dependencies
        size = output.pixel_size
        with tempfile.TemporaryDirectory(prefix="bricklib-cycles-") as tmp:
            directory = Path(tmp).resolve()
            write_scene(
                directory,
                scene,
                size,
                request.environment.shadows.enabled,
                deps.numpy,
                denoising=self.denoising,
            )
            command = [
                str(self.binary),
                "--background",
                "--factory-startup",
                "--disable-autoexec",
                "--python-exit-code",
                "1",
                "--python",
                str(_DRIVER),
                "--",
            ]
            if os.environ.get("BRICKLIB_CYCLES_PERSISTENT", "1") == "0":
                _run(
                    [*command, str(directory), str(self.samples), self.device],
                    directory,
                )
            else:
                worker.render(
                    command,
                    self._worker_identity(),
                    directory,
                    self.samples,
                    self.device,
                )
            with deps.pillow_image.open(directory / "image.png") as image:
                if image.size != (size.width_px, size.height_px):
                    raise RenderBackendError(
                        f"Unexpected Cycles output dimensions {image.size}."
                    )
                rgba = tuple(round(float(v) * 255) for v in scene.bg_color)
                composed = deps.pillow_image.new("RGBA", image.size, rgba)
                composed.alpha_composite(image.convert("RGBA"))
                buffer = io.BytesIO()
                composed.save(buffer, format="PNG")
        return RenderResult(
            buffer.getvalue(),
            "image/png",
            size,
            output.physical_size,
            output.resolution,
        )
