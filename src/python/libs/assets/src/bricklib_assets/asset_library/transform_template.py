import dataclasses

from bricklib_assets.asset_library.geometry.transformation import RawTransformation
from bricklib_assets.asset_library.tags import normalize_tags
from bricklib_core.ids.asset_library import TransformTemplateId
from bricklib_core.models.identified import IdentifiedItem


@dataclasses.dataclass(frozen=True)
class TransformTemplate(IdentifiedItem[TransformTemplateId]):
    """
    Reusable copy-by-value template for transformation fields.
    """

    transformation: RawTransformation
    tags: tuple[str, ...] = ()
    source_filename: str | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "tags", normalize_tags(self.tags))
