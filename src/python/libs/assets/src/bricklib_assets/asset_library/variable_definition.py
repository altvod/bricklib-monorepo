import dataclasses

from bricklib_assets.asset_library.tags import normalize_tags
from bricklib_core.formula.formula import Formula
from bricklib_core.ids.asset_library import VariableDefinitionId
from bricklib_core.models.identified import IdentifiedItem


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
