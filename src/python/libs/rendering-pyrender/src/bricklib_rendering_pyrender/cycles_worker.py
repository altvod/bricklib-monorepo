"""One private, serial Blender subprocess per rendering process."""

from __future__ import annotations

import atexit
import json
import subprocess
import tempfile
import threading
import time
from pathlib import Path

from bricklib_core.orchestration.cancellation import raise_if_cancelled
from bricklib_rendering.errors import RenderBackendError

_IDLE_SECONDS = 120
_JOB_SECONDS = 1800


class _Child:
    def __init__(self, command, identity):
        self.identity = identity
        self.work = tempfile.TemporaryDirectory(prefix="bricklib-blender-")
        self.log = tempfile.TemporaryFile(dir=self.work.name)
        try:
            self.process = subprocess.Popen(
                [*command, "--worker"],
                cwd=self.work.name,
                stdin=subprocess.PIPE,
                stdout=self.log,
                stderr=subprocess.STDOUT,
            )
        except OSError as exc:
            self.log.close()
            self.work.cleanup()
            raise RenderBackendError(f"Could not launch Blender: {exc}") from exc

    def close(self, *, abort=False):
        proc = self.process
        try:
            if abort and proc.poll() is None:
                proc.kill()
            try:
                proc.stdin.close()
            except BrokenPipeError:
                pass
            try:
                proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
        finally:
            self.log.close()
            self.work.cleanup()

    def render(self, directory: Path, samples: int, device: str):
        # The temporary job directory is unique. An atomic completion marker
        # distinguishes a finished write from a partially encoded PNG.
        done = directory / "complete"
        self.log.seek(0)
        self.log.truncate()
        deadline = time.monotonic() + _JOB_SECONDS
        try:
            message = json.dumps([str(directory), samples, device]) + "\n"
            self.process.stdin.write(message.encode("ascii"))
            self.process.stdin.flush()
            while not done.exists():
                raise_if_cancelled()
                if self.process.poll() is not None:
                    break
                if time.monotonic() >= deadline:
                    raise RenderBackendError("Cycles worker timed out.")
                time.sleep(0.05)
        except OSError as exc:
            raise RenderBackendError(
                f"Cycles worker communication failed: {exc}"
            ) from exc
        raise_if_cancelled()
        if not done.exists() or not (directory / "image.png").is_file():
            self.log.seek(max(0, self.log.seek(0, 2) - 1400))
            detail = self.log.read().decode(errors="replace").strip()
            raise RenderBackendError(f"Cycles render failed. {detail}")


class CyclesWorker:
    """Serialize jobs, including requests from independent renderer instances."""

    def __init__(self):
        self._lock = threading.Lock()
        self._child = None
        self._timer = None

    def _stop(self, *, abort=False):
        if self._timer:
            self._timer.cancel()
            self._timer = None
        if self._child:
            child, self._child = self._child, None
            child.close(abort=abort)

    def close(self):
        with self._lock:
            self._stop()

    def _expire(self):
        with self._lock:
            if self._timer is threading.current_thread():
                self._stop()

    def render(self, command, identity, directory, samples, device):
        while not self._lock.acquire(timeout=0.1):
            raise_if_cancelled()
        try:
            raise_if_cancelled()
            if self._timer:
                self._timer.cancel()
                self._timer = None
            child = self._child
            if child and (
                child.identity != identity or child.process.poll() is not None
            ):
                self._stop()
            if not self._child:
                self._child = _Child(command, identity)
            try:
                self._child.render(directory, samples, device)
            except BaseException:
                self._stop(abort=True)
                raise
            self._timer = threading.Timer(_IDLE_SECONDS, self._expire)
            self._timer.daemon = True
            self._timer.start()
        finally:
            self._lock.release()


worker = CyclesWorker()
atexit.register(worker.close)
