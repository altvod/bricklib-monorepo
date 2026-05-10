import dataclasses


@dataclasses.dataclass(frozen=True)
class ProjectMetadata:
    config_version: str
    name: str
    description: str
