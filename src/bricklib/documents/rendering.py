from __future__ import annotations

import dataclasses

from bricklib.documents.layout import ImageLayerSpec
from bricklib.documents.model import (
    ImagesSection,
    LayeredPageSection,
    PagedDocument,
    PagedDocumentSpec,
)
from bricklib.documents.pagination import DocumentPaginator, ResolvedDocumentSection
from bricklib.documents.sources import DocumentSourceResolver, ResolvedSectionContent


@dataclasses.dataclass(frozen=True)
class BuildPagedDocumentRequest:
    """
    Request to resolve sources and paginate a document spec.
    """

    spec: PagedDocumentSpec


class PagedDocumentBuilder:
    """
    Orchestrates source resolution and pagination for paged documents.
    """

    def __init__(
        self,
        source_resolver: DocumentSourceResolver,
        paginator: DocumentPaginator | None = None,
    ) -> None:
        self._source_resolver = source_resolver
        self._paginator = paginator or DocumentPaginator()

    def build(self, request: BuildPagedDocumentRequest) -> PagedDocument:
        """
        Resolve all section sources and paginate the document.
        """
        resolved_sections = []
        for section in request.spec.sections:
            if isinstance(section, ImagesSection):
                content = self._source_resolver.resolve(section.source)
            elif isinstance(section, LayeredPageSection):
                content = ResolvedSectionContent(
                    tuple(
                        self._source_resolver.resolve_image_path(layer.path)
                        for layer in section.layers
                        if isinstance(layer, ImageLayerSpec)
                    )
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
