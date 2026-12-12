import dataclasses


@dataclasses.dataclass(frozen=True)
class ProjectMetadata:
    """
    Descriptive metadata for a bricklib project.
    """

    config_version: str
    name: str
    description: str
