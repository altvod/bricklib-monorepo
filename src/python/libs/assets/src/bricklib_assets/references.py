from __future__ import annotations

import abc
import dataclasses


@dataclasses.dataclass(frozen=True)
class EntityRef(abc.ABC):
    """
    Reference to an entity that can act as an asset namespace or structural parent.
    """

    @abc.abstractmethod
    def sort_key(self) -> tuple[str, str, str, str, str]:
        """
        Return a stable ordering key.
        """


@dataclasses.dataclass(frozen=True)
class ProjectRef(EntityRef):
    """
    Reference to a project namespace.
    """

    project_id: str

    def sort_key(self) -> tuple[str, str, str, str, str]:
        """
        Return a stable ordering key.
        """
        return ("project", self.project_id, "", "", "")


@dataclasses.dataclass(frozen=True)
class LibraryRef(EntityRef):
    """
    Reference to a linked asset-library namespace.
    """

    library_id: str

    def sort_key(self) -> tuple[str, str, str, str, str]:
        """
        Return a stable ordering key.
        """
        return ("library", self.library_id, "", "", "")


@dataclasses.dataclass(frozen=True)
class AssetRef(EntityRef):
    """
    Reference to a project or library asset.

    The owner is the identity namespace owner, not the structural parent.
    """

    owner: ProjectRef | LibraryRef
    kind: str
    id: str

    def sort_key(self) -> tuple[str, str, str, str, str]:
        """
        Return a stable ordering key.
        """
        owner_type, owner_id, _, _, _ = self.owner.sort_key()
        return ("asset", owner_type, owner_id, self.kind, self.id)
