from __future__ import annotations

import dataclasses

from bricklib.documents.model import PagedDocument, PagedDocumentSpec
from bricklib.documents.pagination import DocumentPaginator, ResolvedDocumentSection
from bricklib.documents.sources import DocumentSourceResolver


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
            resolved_sections.append(
                ResolvedDocumentSection(
                    section=section,
                    content=self._source_resolver.resolve(section.source),
                )
            )

        return self._paginator.paginate(
            request.spec,
            tuple(resolved_sections),
        )
