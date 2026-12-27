import dataclasses
from pathlib import Path

from fschema import FSLoader

from bricklib_workspace.project.model.project import (
    BrickSet,
    CompositionDefinition,
    DocumentDefinition,
    DocumentExportProfileDefinition,
    ManualAnimationStyleDefinition,
    ManualDefinition,
    ManualStyleDefinition,
    PageFormatDefinition,
    Project,
    TransitionStyleDefinition,
    VideoDefinition,
    VideoExportProfileDefinition,
)
from bricklib_workspace.project.project_schema import ProjectFSchema


class ProjectLoader:
    """
    Loads bricklib project directories.
    """

    def load_project(self, project_path: str | Path) -> Project:
        """
        Load a bricklib project directory containing a project.yaml file.
        """
        project_root = Path(project_path).expanduser().resolve()
        project = FSLoader(ProjectFSchema()).load(str(project_root))
        return _project_with_relative_paths(project, project_root)


def _project_with_relative_paths(project: Project, project_root: Path) -> Project:
    """
    Return a project whose project-owned source paths are project-relative.
    """
    dependency_index = project.dependency_index
    normalized = dataclasses.replace(
        project,
        root_path=_relative_to_project(project.root_path, project_root),
        manual_styles=tuple(
            _manual_style_with_relative_path(item, project_root)
            for item in project.manual_styles
        ),
        page_formats=tuple(
            _page_format_with_relative_path(item, project_root)
            for item in project.page_formats
        ),
        document_export_profiles=tuple(
            _document_export_profile_with_relative_path(item, project_root)
            for item in project.document_export_profiles
        ),
        video_export_profiles=tuple(
            _video_export_profile_with_relative_path(item, project_root)
            for item in project.video_export_profiles
        ),
        transition_styles=tuple(
            _transition_style_with_relative_path(item, project_root)
            for item in project.transition_styles
        ),
        manual_animation_styles=tuple(
            _manual_animation_style_with_relative_path(item, project_root)
            for item in project.manual_animation_styles
        ),
        manuals=tuple(
            _manual_with_relative_path(item, project_root) for item in project.manuals
        ),
        documents=tuple(
            _document_with_relative_path(item, project_root)
            for item in project.documents
        ),
        compositions=tuple(
            _composition_with_relative_path(item, project_root)
            for item in project.compositions
        ),
        videos=tuple(
            _video_with_relative_path(item, project_root) for item in project.videos
        ),
        sets=tuple(
            _set_with_relative_paths(item, project_root) for item in project.sets
        ),
    )
    object.__setattr__(normalized, "dependency_index", dependency_index)
    return normalized


def _set_with_relative_paths(brick_set: BrickSet, project_root: Path) -> BrickSet:
    """
    Return a brick set whose project-owned source paths are project-relative.
    """
    return dataclasses.replace(
        brick_set,
        root_path=_relative_to_project(brick_set.root_path, project_root),
        manuals=tuple(
            _manual_with_relative_path(item, project_root) for item in brick_set.manuals
        ),
        documents=tuple(
            _document_with_relative_path(item, project_root)
            for item in brick_set.documents
        ),
        compositions=tuple(
            _composition_with_relative_path(item, project_root)
            for item in brick_set.compositions
        ),
        videos=tuple(
            _video_with_relative_path(item, project_root) for item in brick_set.videos
        ),
    )


def _manual_with_relative_path(
    manual: ManualDefinition,
    project_root: Path,
) -> ManualDefinition:
    return dataclasses.replace(
        manual,
        path=_relative_to_project(manual.path, project_root),
    )


def _document_with_relative_path(
    document: DocumentDefinition,
    project_root: Path,
) -> DocumentDefinition:
    return dataclasses.replace(
        document,
        path=_relative_to_project(document.path, project_root),
    )


def _manual_style_with_relative_path(
    manual_style: ManualStyleDefinition,
    project_root: Path,
) -> ManualStyleDefinition:
    return dataclasses.replace(
        manual_style,
        path=_relative_to_project(manual_style.path, project_root),
    )


def _transition_style_with_relative_path(
    transition_style: TransitionStyleDefinition,
    project_root: Path,
) -> TransitionStyleDefinition:
    return dataclasses.replace(
        transition_style,
        path=_relative_to_project(transition_style.path, project_root),
    )


def _manual_animation_style_with_relative_path(
    manual_animation_style: ManualAnimationStyleDefinition,
    project_root: Path,
) -> ManualAnimationStyleDefinition:
    return dataclasses.replace(
        manual_animation_style,
        path=_relative_to_project(manual_animation_style.path, project_root),
    )


def _page_format_with_relative_path(
    page_format: PageFormatDefinition,
    project_root: Path,
) -> PageFormatDefinition:
    return dataclasses.replace(
        page_format,
        path=_relative_to_project(page_format.path, project_root),
    )


def _document_export_profile_with_relative_path(
    profile: DocumentExportProfileDefinition,
    project_root: Path,
) -> DocumentExportProfileDefinition:
    return dataclasses.replace(
        profile,
        path=_relative_to_project(profile.path, project_root),
    )


def _video_export_profile_with_relative_path(
    profile: VideoExportProfileDefinition,
    project_root: Path,
) -> VideoExportProfileDefinition:
    return dataclasses.replace(
        profile,
        path=_relative_to_project(profile.path, project_root),
    )


def _composition_with_relative_path(
    composition: CompositionDefinition,
    project_root: Path,
) -> CompositionDefinition:
    return dataclasses.replace(
        composition,
        path=_relative_to_project(composition.path, project_root),
    )


def _video_with_relative_path(
    video: VideoDefinition,
    project_root: Path,
) -> VideoDefinition:
    return dataclasses.replace(
        video,
        path=_relative_to_project(video.path, project_root),
    )


def _relative_to_project(path: Path, project_root: Path) -> Path:
    if not path.is_absolute():
        try:
            return path.resolve().relative_to(project_root)
        except ValueError:
            return path

    try:
        return path.relative_to(project_root)
    except ValueError:
        return path
