from __future__ import annotations

import dataclasses

from bricklib.documents.layout import ImageLayerSpec
from bricklib.documents.model import (
    GallerySection,
    LayeredPageSection,
    ManualSection,
    PagedDocument,
    PagedDocumentSpec,
    SetInventorySection,
)
from bricklib.documents.pagination import DocumentPaginator, ResolvedDocumentSection
from bricklib.documents.sources import (
    DocumentSourceError,
    DocumentSourceResolver,
    InventoryContentResolver,
    ResolvedSectionContent,
)


@dataclasses.dataclass(frozen=True)
class BuildPagedDocumentRequest:
    """
    Request to resolve sources and paginate a document spec.
    """

    spec: PagedDocumentSpec
    current_set_id: str | None = None


class PagedDocumentBuilder:
    """
    Orchestrates source resolution and pagination for paged documents.
    """

    def __init__(
        self,
        source_resolver: DocumentSourceResolver,
        inventory_resolver: InventoryContentResolver | None = None,
        paginator: DocumentPaginator | None = None,
    ) -> None:
        self._source_resolver = source_resolver
        self._inventory_resolver = inventory_resolver
        self._paginator = paginator or DocumentPaginator()

    def build(self, request: BuildPagedDocumentRequest) -> PagedDocument:
        """
        Resolve all section content and paginate the document.
        """
        resolved_sections = []
        for section in request.spec.sections:
            if isinstance(section, ManualSection):
                content = self._source_resolver.resolve_manual(
                    section.manual,
                    manual_style=section.manual_style,
                )
            elif isinstance(section, GallerySection):
                content = self._source_resolver.resolve(section.source)
            elif isinstance(section, LayeredPageSection):
                content = ResolvedSectionContent(
                    tuple(
                        self._source_resolver.resolve_image_path(layer.path)
                        for layer in section.layers
                        if isinstance(layer, ImageLayerSpec)
                    )
                )
            elif isinstance(section, SetInventorySection):
                if self._inventory_resolver is None:
                    raise DocumentSourceError(
                        "Set inventory sections require an inventory resolver"
                    )
                content = self._inventory_resolver.resolve_inventory(
                    section,
                    current_set_id=request.current_set_id,
                )
            else:
                raise TypeError(
                    f"Unsupported document section {type(section).__name__}"
                )
            resolved_sections.append(
                ResolvedDocumentSection(
                    section=section,
                    content=content,
                )
            )

        return self._paginator.paginate(
            request.spec,
            tuple(resolved_sections),
        )
