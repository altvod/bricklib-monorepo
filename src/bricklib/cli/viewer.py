from __future__ import annotations

import abc
import os
import subprocess
import sys
from pathlib import Path


class FileOpenError(Exception):
    """
    Raised when a file cannot be opened in the system default viewer.
    """


class FileOpener(abc.ABC):
    """
    Base class for opening files through an external viewer.
    """

    @abc.abstractmethod
    def open(self, path: Path) -> None:
        """
        Open a file in the system default viewer.
        """


class SystemFileOpener(FileOpener):
    """
    Opens files with the operating system's default application.
    """

    def open(self, path: Path) -> None:
        """
        Open a file with the platform's default viewer.
        """
        try:
            if sys.platform == "darwin":
                subprocess.Popen(["open", str(path)])
                return

            if sys.platform.startswith("win"):
                os.startfile(str(path))
                return

            linux_command = _linux_open_command(path)
            if linux_command is not None:
                subprocess.Popen(linux_command)
                return
        except OSError as exc:
            raise FileOpenError(f"Could not open {path}: {exc}") from exc

        raise FileOpenError(
            f"Could not open {path}: no supported system viewer command was found"
        )


def _linux_open_command(path: Path) -> list[str] | None:
    if _is_executable_available("xdg-open"):
        return ["xdg-open", str(path)]

    if _is_executable_available("gio"):
        return ["gio", "open", str(path)]

    return None


def _is_executable_available(command: str) -> bool:
    path = os.environ.get("PATH", "")
    for directory in path.split(os.pathsep):
        candidate = Path(directory) / command
        if candidate.is_file() and os.access(candidate, os.X_OK):
            return True

    return False
