from fschema import FSLoader

from bricklib.project.model.registry import ProjectRegistry
from bricklib.project.project_schema import BricklibProjectFSchema


class ProjectLoader:
    """"""

    def load_project(self, project_path: str) -> ProjectRegistry:
        return FSLoader(BricklibProjectFSchema()).load(project_path)
