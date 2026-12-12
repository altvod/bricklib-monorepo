from __future__ import annotations

from pathlib import Path


def default_cache_root_dir() -> Path:
    """
    Return the default root for all bricklib-managed caches.
    """
    return Path.home() / ".bricklib" / "cache"


def project_cache_dir(project_id: str, cache_root_dir: Path | None = None) -> Path:
    """
    Return the root cache directory for one project.
    """
    root = cache_root_dir or default_cache_root_dir()
    return root / "projects" / project_id


def project_preview_cache_dir(
    project_id: str,
    cache_root_dir: Path | None = None,
) -> Path:
    """
    Return the UI preview cache directory for one project.
    """
    return project_cache_dir(project_id, cache_root_dir) / "previews" / "ui"


def project_manuals_cache_dir(
    project_id: str,
    cache_root_dir: Path | None = None,
) -> Path:
    """
    Return the compiled-manual cache directory for one project.
    """
    return project_cache_dir(project_id, cache_root_dir) / "manuals"


def project_documents_cache_dir(
    project_id: str,
    cache_root_dir: Path | None = None,
) -> Path:
    """
    Return the document cache directory for one project.
    """
    return project_cache_dir(project_id, cache_root_dir) / "documents"


def project_videos_cache_dir(
    project_id: str,
    cache_root_dir: Path | None = None,
) -> Path:
    """
    Return the video output cache directory for one project.
    """
    return project_cache_dir(project_id, cache_root_dir) / "videos"
