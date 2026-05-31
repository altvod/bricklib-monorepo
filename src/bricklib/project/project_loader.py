from pathlib import Path

from fschema import FSLoader

from bricklib.project.model.project import Project
from bricklib.project.project_schema import ProjectFSchema


class ProjectLoader:
    """
    Loads bricklib project directories.
    """

    def load_project(self, project_path: str | Path) -> Project:
        """
        Load a bricklib project directory containing a project.yaml file.
        """
        return FSLoader(ProjectFSchema()).load(str(project_path))
