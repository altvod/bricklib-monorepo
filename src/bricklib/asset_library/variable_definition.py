import dataclasses

from bricklib.asset_library.tags import normalize_tags
from bricklib.formula.formula import Formula
from bricklib.ids.asset_library import VariableDefinitionId
from bricklib.models.identified import IdentifiedItem


@dataclasses.dataclass(frozen=True)
class VariableDefinition(IdentifiedItem[VariableDefinitionId]):
    """
    Defines an expression variable available to project formulas.
    """

    value: Formula
    tags: tuple[str, ...] = ()
    source_filename: str | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "tags", normalize_tags(self.tags))
