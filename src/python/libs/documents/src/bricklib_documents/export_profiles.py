from __future__ import annotations

import abc
import dataclasses
import enum
from pathlib import Path
from typing import Any

import yaml
from marshmallow import Schema, ValidationError, fields, post_load, validates_schema

from bricklib_assets.asset_library.tags import normalize_tags
from bricklib_assets.serialization.schemas.tags import TagsField
from bricklib_core.ids.project import DocumentExportProfileId
from bricklib_core.serialization.schemas.ids import DocumentExportProfileIdSchema


class DocumentExportFormat(enum.Enum):
    """
    Output format produced by a reusable document export profile.
    """

    IMAGES = "images"
    DOCX = "docx"
    PDF = "pdf"


class DocumentExportProfile(abc.ABC):
    """
    Base class for reusable format-specific document export profiles.
    """

    @property
    @abc.abstractmethod
    def id(self) -> DocumentExportProfileId:
        """
        Return the reusable profile ID.
        """

    @property
    @abc.abstractmethod
    def format(self) -> DocumentExportFormat:
        """
        Return the output format produced by the profile.
        """


class PdfConformance(enum.Enum):
    """
    Supported PDF conformance levels.
    """

    STANDARD = "standard"
    PDF_X_1A_2003 = "pdf-x-1a-2003"


@dataclasses.dataclass(frozen=True)
class PdfOutputIntent:
    """
    PDF output intent selected by registered condition or custom ICC profile.
    """

    registered: str | None = None
    icc_profile: Path | None = None

    def __post_init__(self) -> None:
        if (self.registered is None) == (self.icc_profile is None):
            raise ValueError(
                "PDF output intent must define exactly one of registered or icc-profile"
            )


@dataclasses.dataclass(frozen=True)
class PdfDocumentExportProfile(DocumentExportProfile):
    """
    Reusable PDF document export profile.
    """

    profile_id: DocumentExportProfileId
    conformance: PdfConformance = PdfConformance.STANDARD
    output_intent: PdfOutputIntent | None = None
    description: str | None = None
    tags: tuple[str, ...] = ()

    @property
    def id(self) -> DocumentExportProfileId:
        return self.profile_id

    @property
    def format(self) -> DocumentExportFormat:
        return DocumentExportFormat.PDF

    def __post_init__(self) -> None:
        object.__setattr__(self, "tags", normalize_tags(self.tags))
        if (
            self.conformance == PdfConformance.PDF_X_1A_2003
            and self.output_intent is None
        ):
            raise ValueError("PDF/X-1a:2003 export profiles require an output-intent")


@dataclasses.dataclass(frozen=True)
class ResolvedPdfOutputIntent:
    """
    PDF output intent with any custom ICC profile loaded for one export.
    """

    registered: str | None = None
    icc_profile: bytes | None = None

    def __post_init__(self) -> None:
        if (self.registered is None) == (self.icc_profile is None):
            raise ValueError(
                "Resolved PDF output intent must define exactly one source"
            )


@dataclasses.dataclass(frozen=True)
class ResolvedPdfExportProfile:
    """
    PDF export policy resolved from reusable project configuration.
    """

    conformance: PdfConformance = PdfConformance.STANDARD
    output_intent: ResolvedPdfOutputIntent | None = None

    def __post_init__(self) -> None:
        if (
            self.conformance == PdfConformance.PDF_X_1A_2003
            and self.output_intent is None
        ):
            raise ValueError("PDF/X-1a:2003 export requires an output intent")


class DocumentExportProfileLoader:
    """
    Loads reusable document export-profile YAML files.
    """

    def load(self, path: Path | str) -> DocumentExportProfile:
        """
        Load one reusable document export profile.
        """
        data = yaml.safe_load(Path(path).read_text())
        if not isinstance(data, dict):
            raise ValueError("Document export-profile YAML must contain a mapping")
        return DocumentExportProfileSchema().load(data)


class PdfOutputIntentSchema(Schema):
    """
    Schema for a PDF output intent.
    """

    registered = fields.String(required=False, allow_none=True, load_default=None)
    icc_profile = fields.String(
        data_key="icc-profile",
        required=False,
        allow_none=True,
        load_default=None,
    )

    @validates_schema
    def validate_source(self, data: dict[str, Any], **_: Any) -> None:
        if (data.get("registered") is None) == (data.get("icc_profile") is None):
            raise ValidationError("Define exactly one of registered or icc-profile")

    @post_load
    def make_output_intent(self, data: dict[str, Any], **_: Any) -> PdfOutputIntent:
        return PdfOutputIntent(
            registered=data["registered"],
            icc_profile=(
                Path(data["icc_profile"]) if data["icc_profile"] is not None else None
            ),
        )


class DocumentExportProfileSchema(Schema):
    """
    Schema for reusable format-specific document export profiles.
    """

    profile_id = DocumentExportProfileIdSchema(data_key="id", required=True)
    format = fields.Enum(DocumentExportFormat, by_value=True, required=True)
    description = fields.String(required=False, allow_none=True, load_default=None)
    tags = TagsField(load_default=tuple, dump_default=tuple)
    conformance = fields.Enum(
        PdfConformance,
        by_value=True,
        required=False,
        load_default=PdfConformance.STANDARD,
    )
    output_intent = fields.Nested(
        PdfOutputIntentSchema,
        data_key="output-intent",
        required=False,
        allow_none=True,
        load_default=None,
    )

    @validates_schema
    def validate_profile(self, data: dict[str, Any], **_: Any) -> None:
        if data["format"] != DocumentExportFormat.PDF:
            raise ValidationError(
                "Only PDF document export profiles are currently supported",
                field_name="format",
            )
        if (
            data["conformance"] == PdfConformance.PDF_X_1A_2003
            and data["output_intent"] is None
        ):
            raise ValidationError(
                "PDF/X-1a:2003 export profiles require an output-intent",
                field_name="output-intent",
            )

    @post_load
    def make_profile(
        self,
        data: dict[str, Any],
        **_: Any,
    ) -> DocumentExportProfile:
        return PdfDocumentExportProfile(
            profile_id=data["profile_id"],
            description=data["description"],
            tags=data["tags"],
            conformance=data["conformance"],
            output_intent=data["output_intent"],
        )


def resolve_pdf_export_profile(
    profile: PdfDocumentExportProfile,
    project_dir: Path,
) -> ResolvedPdfExportProfile:
    """
    Resolve one reusable PDF profile for an export request.
    """
    output_intent = profile.output_intent
    if output_intent is None:
        return ResolvedPdfExportProfile(conformance=profile.conformance)
    if output_intent.registered is not None:
        resolved_intent = ResolvedPdfOutputIntent(registered=output_intent.registered)
    else:
        path = project_dir / output_intent.icc_profile
        try:
            profile_bytes = path.read_bytes()
        except OSError as exc:
            raise ValueError(
                f"Could not read output-intent ICC profile {path}: {exc}"
            ) from exc
        resolved_intent = ResolvedPdfOutputIntent(icc_profile=profile_bytes)
    return ResolvedPdfExportProfile(
        conformance=profile.conformance,
        output_intent=resolved_intent,
    )
