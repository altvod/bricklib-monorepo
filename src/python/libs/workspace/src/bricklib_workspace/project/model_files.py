"""Library-owned 3MF discovery, suggestions and path checks."""

from __future__ import annotations

import dataclasses
import re
from collections import defaultdict
from collections.abc import Iterator
from pathlib import Path

from bricklib_assets.editing.model import AssetEditDiagnostic
from bricklib_workspace.project.model.project import AssetLibraryReference, Project


def model_roots(root: Path, ref: AssetLibraryReference) -> tuple[Path, ...]:
    """Resolve configured roots once, rejecting escapes through links or parents."""
    root = root.resolve()
    roots = []
    for name in ref.model_directories:
        directory = (root / name).resolve()
        if (
            not name.strip()
            or Path(name).is_absolute()
            or not directory.is_relative_to(root)
        ):
            raise ValueError(
                f"{ref.id.value}: invalid relative model directory {name!r}"
            )
        if not directory.is_dir():
            raise ValueError(f"{ref.id.value}: missing model directory {name!r}")
        roots.append(directory)
    if ref.geometry_id_pattern is not None:
        try:
            pattern = re.compile(ref.geometry_id_pattern)
        except re.error as exc:
            raise ValueError(f"Invalid geometry_id_pattern: {exc}") from exc
        if not pattern.groups:
            raise ValueError("geometry_id_pattern must capture the suggested ID")
    return tuple(roots)


def check_model(path: Path, roots: tuple[Path, ...]) -> Path:
    """Check a model before allowing the renderer to open it."""
    resolved = path.resolve()
    if not any(resolved.is_relative_to(directory) for directory in roots):
        raise ValueError("Model is outside configured model directories")
    if resolved.suffix.lower() != ".3mf":
        raise ValueError("Expected a .3mf model")
    if not resolved.is_file():
        raise ValueError("Model file is missing")
    return resolved


def model_diagnostics(
    project: Project, project_dir: Path
) -> Iterator[AssetEditDiagnostic]:
    """Validate loaded geometry paths, including unused definitions."""
    for library in project.asset_libraries:
        ref = library.reference
        try:
            roots = model_roots(project_dir / ref.path, ref)
        except (ValueError, OSError) as exc:
            yield AssetEditDiagnostic("error", str(exc))
            continue
        if not roots:
            continue
        for geometry in library.library.brick_geometries:
            try:
                check_model(project_dir / geometry.filename, roots)
            except (ValueError, OSError) as exc:
                yield AssetEditDiagnostic(
                    "error",
                    f"{ref.id.value}.{geometry.id.value}: {exc}: {geometry.filename}",
                    field_path="filename",
                )


def suggested_id(stem: str, pattern: str | None, taken: set[str]) -> str:
    """Reserve a stable suggestion without treating a filename as asset identity."""
    match = re.search(pattern, stem) if pattern else None
    base = (
        re.sub(r"[^a-zA-Z0-9_-]+", "-", (match and match[1]) or stem).strip("-")
        or "model"
    )
    candidate = base
    number = 2
    while candidate.casefold() in taken:
        candidate = f"{base}-{number}"
        number += 1
    taken.add(candidate.casefold())
    return candidate


def model_inventory(project: Project, project_dir: Path) -> list[dict]:
    """Join file metadata to zero or more geometries without parsing mesh data."""
    result = []
    for library in project.asset_libraries:
        ref = library.reference
        root = (project_dir / ref.path).resolve()
        errors = []
        paths = {}
        for name in ref.model_directories:
            try:
                (directory,) = model_roots(
                    root, dataclasses.replace(ref, model_directories=(name,))
                )
                for path in directory.rglob("*"):
                    if path.suffix.lower() != ".3mf":
                        continue
                    try:
                        resolved = check_model(path, (directory,))
                        stat = resolved.stat()
                    except OSError, ValueError:
                        continue
                    paths[resolved] = f"{stat.st_size}-{stat.st_mtime_ns}"
            except (ValueError, OSError) as exc:
                errors.append(str(exc))
        by_path = defaultdict(list)
        geometries = library.library.brick_geometries
        taken = {
            item.id.value.casefold() for item in project.asset_library.brick_geometries
        }
        taken.update(
            p.stem.casefold() for p in (root / "brick-geometries").glob("*.yaml")
        )
        reserved = sorted(taken)
        for item in geometries:
            path = (project_dir / item.filename).resolve()
            if path not in paths:
                if ref.model_directories:
                    errors.append(
                        f"{item.id.value}: missing or excluded model {item.filename}"
                    )
                continue
            by_path[path].append({"id": item.id.value, "tags": list(item.tags)})
        files = []
        for path in sorted(
            paths, key=lambda x: (x.as_posix().casefold(), x.as_posix())
        ):
            files.append(
                dict(
                    filename=path.relative_to(root).as_posix(),
                    fingerprint=paths[path],
                    suggestion=suggested_id(path.stem, ref.geometry_id_pattern, taken),
                    geometries=by_path[path],
                )
            )
        result.append(
            dict(
                id=ref.id.value,
                directories=ref.model_directories,
                errors=errors,
                reserved=reserved,
                models=files,
            )
        )
    return result
