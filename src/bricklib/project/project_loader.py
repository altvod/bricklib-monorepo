from pathlib import Path

from fschema import FSLoader

from bricklib.project.model.registry import ProjectRegistry
from bricklib.project.project_schema import ProjectFSchema


class ProjectLoader:
    """
    Loads bricklib project directories.
    """

    def load_project(self, project_path: str | Path) -> ProjectRegistry:
        """
        Load a bricklib project directory containing a project.yaml file.
        """
        return FSLoader(ProjectFSchema()).load(str(project_path))
