import dataclasses

from bricklib.project.model.metadata import ProjectMetadata
from bricklib.project.model.registry import ProjectRegistry


@dataclasses.dataclass(frozen=True)
class Project:
    """
    Complete project model containing metadata and registries.
    """

    metadata: ProjectMetadata
    registry: ProjectRegistry
