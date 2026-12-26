from __future__ import annotations

import dataclasses
from pathlib import Path
from typing import Any

import yaml
from marshmallow import Schema, ValidationError, fields, post_load, pre_load, validate

from bricklib_assets.asset_library.tags import normalize_tags
from bricklib_assets.serialization.schemas.rendering import (
    CameraFramingSchema,
    OutputResolutionSchema,
    PhysicalSizeSchema,
    RenderOutputSchema,
)
from bricklib_assets.serialization.schemas.tags import TagsField
from bricklib_core.ids.project import DocumentId
from bricklib_core.serialization.schemas.base import (
    DataclassSchema,
    TaggedDataclassSchema,
)
from bricklib_core.serialization.schemas.color import RgbaColorSchema
from bricklib_core.serialization.schemas.ids import (
    DocumentIdSchema,
    ManualIdSchema,
    ManualStyleIdSchema,
    PageFormatIdSchema,
    ScenePresetIdSchema,
)
from bricklib_core.serialization.schemas.quantity import DistanceSchema
from bricklib_documents.layout import (
    AutoTileGridLayout,
    DocumentLayer,
    GridAlignment,
    GridFillMode,
    GridHorizontalAlignment,
    GridSectionLayout,
    GridTileSize,
    GridVerticalAlignment,
    ImageLayerSpec,
    ImageScaling,
    ImageScalingMode,
    TextLayerSpec,
)
from bricklib_documents.model import (
    BorderLineStyle,
    ColorPageBackground,
    CountLabelMode,
    DocumentTextAlignment,
    DocumentTextAnchor,
    DocumentTextBoxSize,
    DocumentTextHorizontalAlignment,
    DocumentTextOffset,
    DocumentTextPlacement,
    DocumentTextStyle,
    DocumentTextVerticalAlignment,
    GallerySection,
    ImageBorderStyle,
    InventoryCountLabel,
    InventoryCountLabelPlacement,
    InventoryTileStyle,
    LayeredPageSection,
    ManualSection,
    MissingPhysicalSizeMode,
    PageBackground,
    PageCountPolicy,
    PagedDocumentSpec,
    PageFormat,
    PageMarginPolicy,
    PageNumberContinuity,
    PageNumbering,
    PageNumberRange,
    PageNumberStyle,
    PageNumberVisibility,
    PageNumberVisibilityMode,
    PageSetup,
    PhysicalAxisSpacing,
    PhysicalBox,
    PhysicalPadding,
    RasterImagePolicy,
    SectionPagination,
    SectionStretchPolicy,
    SetInventoryRendering,
    SetInventorySection,
    TileCornerShape,
    TileCornerStyle,
    TileFrameStyle,
    TileLabelPlacement,
)
from bricklib_documents.sources import (
    DocumentContentSource,
    ImageDirectorySource,
    ImageListSource,
    ManualReference,
    ManualStyleReference,
)
from bricklib_rendering.composition.model import DefaultFont
from bricklib_rendering.serialization.schemas.composition import FontSelectorSchema


@dataclasses.dataclass(frozen=True)
class DocumentConfig:
    """
    Loaded document YAML configuration.
    """

    id: DocumentId
    spec: PagedDocumentSpec
    description: str | None = None
    tags: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(self, "tags", normalize_tags(self.tags))


class DocumentConfigLoader:
    """
    Loads document YAML files into paged document specifications.
    """

    def load(self, path: Path | str) -> DocumentConfig:
        """
        Load one document YAML file.
        """
        data = yaml.safe_load(Path(path).read_text())
        if not isinstance(data, dict):
            raise ValueError("Document YAML must contain a mapping")

        return DocumentConfigSchema().load(data)


class PageFormatConfigLoader:
    """
    Loads reusable project page format YAML files.
    """

    def load(self, path: Path | str) -> PageFormat:
        """
        Load one reusable page format YAML file.
        """
        data = yaml.safe_load(Path(path).read_text())
        if not isinstance(data, dict):
            raise ValueError("Page format YAML must contain a mapping")

        return PageFormatSchema().load(data)


class PhysicalPaddingSchema(DataclassSchema):
    """
    Marshmallow schema for document physical padding.
    """

    dataclass_type = PhysicalPadding

    top = fields.Nested(DistanceSchema, required=True)
    right = fields.Nested(DistanceSchema, required=True)
    bottom = fields.Nested(DistanceSchema, required=True)
    left = fields.Nested(DistanceSchema, required=True)


class PhysicalAxisSpacingSchema(DataclassSchema):
    """
    Marshmallow schema for horizontal/vertical physical spacing.
    """

    dataclass_type = PhysicalAxisSpacing

    horizontal = fields.Nested(DistanceSchema, required=True)
    vertical = fields.Nested(DistanceSchema, required=True)


class PageMarginPolicySchema(DataclassSchema):
    """
    Marshmallow schema for page margin policies.
    """

    dataclass_type = PageMarginPolicy

    default = fields.Nested(
        PhysicalPaddingSchema,
        required=False,
        load_default=PhysicalPadding.zero,
    )
    odd = fields.Nested(
        PhysicalPaddingSchema,
        required=False,
        allow_none=True,
        load_default=None,
    )
    even = fields.Nested(
        PhysicalPaddingSchema,
        required=False,
        allow_none=True,
        load_default=None,
    )


class PageMarginPolicyField(fields.Field):
    """
    Field accepting either old direct margins or a margin policy object.
    """

    def _serialize(self, value: PageMarginPolicy, attr: str, obj: Any, **kwargs) -> Any:
        return PageMarginPolicySchema().dump(value)

    def _deserialize(
        self,
        value: Any,
        attr: str | None,
        data: Any,
        **kwargs: Any,
    ) -> PageMarginPolicy:
        if not isinstance(value, dict):
            raise ValidationError("Expected page margins object")
        if {"top", "right", "bottom", "left"}.issubset(value.keys()):
            return PageMarginPolicy(default=PhysicalPaddingSchema().load(value))
        return PageMarginPolicySchema().load(value)


def _max_distance(left, right):
    if _distance_to_millimeters(left) >= _distance_to_millimeters(right):
        return left
    return right


def _distance_to_millimeters(distance) -> Any:
    if distance.unit.name == "METERS":
        return distance.value * 1000
    return distance.value


class PhysicalBoxSchema(DataclassSchema):
    """
    Marshmallow schema for document physical boxes.
    """

    dataclass_type = PhysicalBox

    x = fields.Nested(DistanceSchema, required=True)
    y = fields.Nested(DistanceSchema, required=True)
    width = fields.Nested(DistanceSchema, required=True)
    height = fields.Nested(DistanceSchema, required=True)


class DocumentTextBoxSizeSchema(DataclassSchema):
    """
    Marshmallow schema for document text box sizes.
    """

    dataclass_type = DocumentTextBoxSize

    width = fields.Nested(DistanceSchema, required=True)
    height = fields.Nested(DistanceSchema, required=True)


class DocumentTextOffsetSchema(DataclassSchema):
    """
    Marshmallow schema for document text placement offsets.
    """

    dataclass_type = DocumentTextOffset

    x = fields.Nested(
        DistanceSchema,
        required=False,
        load_default=lambda: DocumentTextOffset().x,
    )
    y = fields.Nested(
        DistanceSchema,
        required=False,
        load_default=lambda: DocumentTextOffset().y,
    )


class DocumentTextAlignmentSchema(DataclassSchema):
    """
    Marshmallow schema for text alignment inside a document text box.
    """

    dataclass_type = DocumentTextAlignment

    horizontal = fields.Enum(
        DocumentTextHorizontalAlignment,
        by_value=True,
        required=False,
        load_default=DocumentTextHorizontalAlignment.CENTER,
    )
    vertical = fields.Enum(
        DocumentTextVerticalAlignment,
        by_value=True,
        required=False,
        load_default=DocumentTextVerticalAlignment.MIDDLE,
    )


class DocumentTextPlacementSchema(DataclassSchema):
    """
    Marshmallow schema for anchor-based document text placement.
    """

    dataclass_type = DocumentTextPlacement

    anchor = fields.Enum(
        DocumentTextAnchor,
        by_value=True,
        required=False,
        load_default=DocumentTextAnchor.TOP_LEFT,
    )
    offset = fields.Nested(
        DocumentTextOffsetSchema,
        required=False,
        load_default=DocumentTextOffset,
    )
    box = fields.Nested(
        DocumentTextBoxSizeSchema,
        required=False,
        allow_none=True,
        load_default=None,
    )
    text_alignment = fields.Nested(
        DocumentTextAlignmentSchema,
        data_key="text_alignment",
        required=False,
        load_default=DocumentTextAlignment,
    )


class DocumentTextStyleSchema(Schema):
    """
    Marshmallow schema for document text styles.
    """

    color = RgbaColorSchema(required=True)
    font_size_pt = fields.Decimal(
        required=False,
        as_string=True,
        load_default=None,
    )
    font_size_px = fields.Integer(
        required=False,
        load_default=None,
        validate=validate.Range(min=1),
    )
    font = FontSelectorSchema(required=False, load_default=DefaultFont)

    @post_load
    def make_style(self, data: dict[str, Any], **_: Any) -> DocumentTextStyle:
        """
        Build document text style, accepting old pixel-sized configs.
        """
        font_size_pt = data.get("font_size_pt")
        if font_size_pt is None:
            font_size_pt = data.get("font_size_px", 12)
        return DocumentTextStyle(
            color=data["color"],
            font_size_pt=font_size_pt,
            font=data["font"],
        )


class PageSetupSchema(DataclassSchema):
    """
    Marshmallow schema for document page setup.
    """

    dataclass_type = PageSetup

    trim_size = fields.Nested(PhysicalSizeSchema, required=True)
    resolution = fields.Nested(OutputResolutionSchema, required=True)
    margins = PageMarginPolicyField(
        required=False,
        load_default=PageMarginPolicy,
    )
    bleed = fields.Nested(
        PhysicalPaddingSchema,
        required=False,
        load_default=PhysicalPadding.zero,
    )
    safe_area = fields.Nested(
        PhysicalPaddingSchema,
        required=False,
        load_default=PhysicalPadding.zero,
    )


class PageFormatSchema(Schema):
    """
    Marshmallow schema for reusable project page formats.
    """

    id = PageFormatIdSchema(required=True)
    description = fields.String(required=False, allow_none=True, load_default=None)
    tags = TagsField(load_default=tuple, dump_default=tuple)
    page_size = fields.Nested(PhysicalSizeSchema, required=True)
    resolution = fields.Nested(OutputResolutionSchema, required=True)
    margins = PageMarginPolicyField(
        required=False,
        load_default=PageMarginPolicy,
    )
    bleed = fields.Nested(
        PhysicalPaddingSchema,
        required=False,
        load_default=PhysicalPadding.zero,
    )
    safe_area = fields.Nested(
        PhysicalPaddingSchema,
        required=False,
        load_default=PhysicalPadding.zero,
    )

    @post_load
    def make_page_format(self, data: dict[str, Any], **_: Any) -> PageFormat:
        """
        Create a reusable page format.
        """
        return PageFormat(
            id=data["id"],
            description=data["description"],
            page_size=data["page_size"],
            resolution=data["resolution"],
            margins=data["margins"],
            bleed=data["bleed"],
            safe_area=data["safe_area"],
            tags=data["tags"],
        )


class RasterImagePolicySchema(DataclassSchema):
    """
    Marshmallow schema for raster image policy.
    """

    dataclass_type = RasterImagePolicy

    missing_physical_size = fields.Enum(
        MissingPhysicalSizeMode,
        by_value=True,
        required=False,
        load_default=MissingPhysicalSizeMode.USE_DOCUMENT_RESOLUTION,
    )


class ImageBorderStyleSchema(DataclassSchema):
    """
    Marshmallow schema for document image border styles.
    """

    dataclass_type = ImageBorderStyle

    width = fields.Nested(DistanceSchema, required=True)
    color = RgbaColorSchema(required=True)
    style = fields.Enum(
        BorderLineStyle,
        by_value=True,
        required=False,
        load_default=BorderLineStyle.SOLID,
    )


class TileCornerStyleSchema(DataclassSchema):
    """
    Marshmallow schema for document tile corner styles.
    """

    dataclass_type = TileCornerStyle

    shape = fields.Enum(
        TileCornerShape,
        by_value=True,
        required=False,
        load_default=TileCornerShape.SQUARE,
    )
    radius = fields.Nested(
        DistanceSchema,
        required=False,
        load_default=lambda: TileCornerStyle().radius,
    )


class TileFrameStyleSchema(DataclassSchema):
    """
    Marshmallow schema for document tile frame styles.
    """

    dataclass_type = TileFrameStyle

    border = fields.Nested(
        ImageBorderStyleSchema,
        required=False,
        allow_none=True,
        load_default=None,
    )
    corners = fields.Nested(
        TileCornerStyleSchema,
        required=False,
        load_default=TileCornerStyle,
    )


class InventoryTileStyleSchema(Schema):
    """
    Marshmallow schema for set inventory tile styles.
    """

    spacing = fields.Nested(
        PhysicalAxisSpacingSchema,
        required=False,
        load_default=PhysicalAxisSpacing.zero,
    )
    padding = fields.Nested(PhysicalPaddingSchema, required=False, load_only=True)
    frame = fields.Nested(
        TileFrameStyleSchema,
        required=False,
        load_default=TileFrameStyle,
    )

    @pre_load
    def migrate_legacy_padding(
        self,
        data: dict[str, Any],
        **_: Any,
    ) -> dict[str, Any]:
        """
        Convert old four-sided tile padding into horizontal/vertical spacing.
        """
        if not isinstance(data, dict):
            return data
        if "spacing" in data or "padding" not in data:
            return data
        padding = PhysicalPaddingSchema().load(data["padding"])
        migrated = dict(data)
        migrated["spacing"] = PhysicalAxisSpacingSchema().dump(
            PhysicalAxisSpacing(
                horizontal=_max_distance(padding.left, padding.right),
                vertical=_max_distance(padding.top, padding.bottom),
            )
        )
        return migrated

    @post_load
    def make_tile_style(self, data: dict[str, Any], **_: Any) -> InventoryTileStyle:
        """
        Create an inventory tile style.
        """
        data.pop("padding", None)
        return InventoryTileStyle(**data)


class InventoryCountLabelSchema(DataclassSchema):
    """
    Marshmallow schema for set inventory count labels.
    """

    dataclass_type = InventoryCountLabel

    mode = fields.Enum(
        CountLabelMode,
        by_value=True,
        required=False,
        load_default=CountLabelMode.ONLY_MULTIPLE,
    )
    template = fields.String(required=False, load_default="x {count}")
    style = fields.Nested(
        DocumentTextStyleSchema,
        required=False,
        allow_none=True,
        load_default=None,
    )
    placement = fields.Nested(
        lambda: InventoryCountLabelPlacementSchema(),
        required=False,
        load_default=InventoryCountLabelPlacement,
    )


class InventoryCountLabelPlacementSchema(DataclassSchema):
    """
    Marshmallow schema for set inventory count label placement.
    """

    dataclass_type = InventoryCountLabelPlacement

    anchor = fields.Enum(
        TileLabelPlacement,
        by_value=True,
        required=False,
        load_default=TileLabelPlacement.BOTTOM_RIGHT,
    )
    offset_x = fields.Nested(
        DistanceSchema,
        required=False,
        load_default=lambda: InventoryCountLabelPlacement().offset_x,
    )
    offset_y = fields.Nested(
        DistanceSchema,
        required=False,
        load_default=lambda: InventoryCountLabelPlacement().offset_y,
    )


class SetInventoryRenderingSchema(DataclassSchema):
    """
    Marshmallow schema for set inventory brick preview rendering settings.
    """

    dataclass_type = SetInventoryRendering

    scene_preset_id = ScenePresetIdSchema(
        required=False,
        allow_none=True,
        load_default=None,
    )
    output = RenderOutputSchema(required=False, allow_none=True, load_default=None)
    background = RgbaColorSchema(
        required=False,
        allow_none=True,
        load_default=None,
    )
    framing = CameraFramingSchema(required=False, allow_none=True, load_default=None)


class PageCountPolicySchema(DataclassSchema):
    """
    Marshmallow schema for page count policy.
    """

    dataclass_type = PageCountPolicy

    multiple_of = fields.Integer(
        required=False,
        allow_none=True,
        load_default=None,
        validate=validate.Range(min=1),
    )


class ColorPageBackgroundSchema(TaggedDataclassSchema):
    """
    Marshmallow schema for solid document page backgrounds.
    """

    dataclass_type = ColorPageBackground

    type = fields.Constant("color", dump_only=True)
    color = RgbaColorSchema(required=True)


class PageBackgroundSchema(fields.Field):
    """
    Polymorphic field for supported document page backgrounds.
    """

    _dump_schemas: dict[type[PageBackground], type[Schema]] = {
        ColorPageBackground: ColorPageBackgroundSchema,
    }
    _load_schemas = {
        "color": ColorPageBackgroundSchema,
    }

    def _serialize(self, value: PageBackground, attr: str, obj: Any, **kwargs) -> Any:
        if value is None:
            return None
        for background_type, schema_type in self._dump_schemas.items():
            if isinstance(value, background_type):
                return schema_type().dump(value)
        raise ValidationError(f"Unsupported background {type(value).__name__}")

    def _deserialize(
        self,
        value: Any,
        attr: str | None,
        data: Any,
        **kwargs: Any,
    ) -> PageBackground | None:
        if value is None:
            return None
        if not isinstance(value, dict):
            raise ValidationError("Expected background object")
        try:
            schema_type = self._load_schemas[value.get("type")]
        except KeyError:
            raise ValidationError(
                f"Unsupported background type {value.get('type')!r}"
            ) from None
        return schema_type().load(value)


class ManualReferenceSchema(DataclassSchema):
    """
    Marshmallow schema for project-local manual references.
    """

    dataclass_type = ManualReference

    id = ManualIdSchema(required=True)


class ManualStyleReferenceSchema(DataclassSchema):
    """
    Marshmallow schema for project-local manual style references.
    """

    dataclass_type = ManualStyleReference

    id = ManualStyleIdSchema(required=True)


class ImageDirectorySourceSchema(TaggedDataclassSchema):
    """
    Marshmallow schema for image directory gallery sources.
    """

    dataclass_type = ImageDirectorySource

    type = fields.Constant("image-directory", dump_only=True)
    path = fields.String(required=True)


class ImageListSourceSchema(TaggedDataclassSchema):
    """
    Marshmallow schema for image list gallery sources.
    """

    dataclass_type = ImageListSource

    type = fields.Constant("image-list", dump_only=True)
    paths = fields.List(fields.String(), required=True)


class DocumentContentSourceSchema(fields.Field):
    """
    Polymorphic field for gallery content sources.
    """

    _dump_schemas: dict[type[DocumentContentSource], type[Schema]] = {
        ImageDirectorySource: ImageDirectorySourceSchema,
        ImageListSource: ImageListSourceSchema,
    }
    _load_schemas = {
        "image-directory": ImageDirectorySourceSchema,
        "image-list": ImageListSourceSchema,
    }

    def _serialize(
        self,
        value: DocumentContentSource,
        attr: str,
        obj: Any,
        **kwargs: Any,
    ) -> Any:
        for source_type, schema_type in self._dump_schemas.items():
            if isinstance(value, source_type):
                return schema_type().dump(value)
        raise ValidationError(f"Unsupported document source {type(value).__name__}")

    def _deserialize(
        self,
        value: Any,
        attr: str | None,
        data: Any,
        **kwargs: Any,
    ) -> DocumentContentSource:
        if not isinstance(value, dict):
            raise ValidationError("Expected document source object")
        try:
            schema_type = self._load_schemas[value.get("type")]
        except KeyError:
            raise ValidationError(
                f"Unsupported document source type {value.get('type')!r}"
            ) from None
        return schema_type().load(value)


class ImageScalingSchema(DataclassSchema):
    """
    Marshmallow schema for document image scaling.
    """

    dataclass_type = ImageScaling

    mode = fields.Enum(
        ImageScalingMode,
        by_value=True,
        required=False,
        load_default=ImageScalingMode.FIT,
    )


class GridAlignmentSchema(DataclassSchema):
    """
    Marshmallow schema for sticky grid alignment.
    """

    dataclass_type = GridAlignment

    horizontal = fields.Enum(
        GridHorizontalAlignment,
        by_value=True,
        required=False,
        load_default=GridHorizontalAlignment.CENTER,
    )
    vertical = fields.Enum(
        GridVerticalAlignment,
        by_value=True,
        required=False,
        load_default=GridVerticalAlignment.CENTER,
    )


class GridTileSizeSchema(DataclassSchema):
    """
    Marshmallow schema for explicit physical grid tile sizes.
    """

    dataclass_type = GridTileSize

    width = fields.Nested(DistanceSchema, required=True)
    height = fields.Nested(DistanceSchema, required=True)


class GridSectionLayoutSchema(TaggedDataclassSchema):
    """
    Marshmallow schema for fixed grid document section layouts.
    """

    dataclass_type = GridSectionLayout

    type = fields.Constant("grid", dump_only=True)
    columns = fields.Integer(required=True, validate=validate.Range(min=1))
    rows = fields.Integer(required=True, validate=validate.Range(min=1))
    image_scaling = fields.Nested(
        ImageScalingSchema,
        required=False,
        load_default=ImageScaling,
    )
    require_aspect_match = fields.Boolean(required=False, load_default=False)
    fill_mode = fields.Enum(
        GridFillMode,
        by_value=True,
        required=False,
        load_default=GridFillMode.STICKY,
    )
    alignment = fields.Nested(
        GridAlignmentSchema,
        required=False,
        load_default=GridAlignment,
    )
    tile_size = fields.Nested(
        GridTileSizeSchema,
        required=False,
        allow_none=True,
        load_default=None,
    )
    column_gap = fields.Nested(
        DistanceSchema,
        required=False,
        allow_none=True,
        load_default=None,
    )
    row_gap = fields.Nested(
        DistanceSchema,
        required=False,
        allow_none=True,
        load_default=None,
    )
    tile_border = fields.Nested(
        ImageBorderStyleSchema,
        required=False,
        allow_none=True,
        load_default=None,
    )
    cell_padding = fields.Nested(
        PhysicalPaddingSchema,
        required=False,
        load_default=PhysicalPadding.zero,
    )


class AutoTileGridLayoutSchema(TaggedDataclassSchema):
    """
    Marshmallow schema for auto-fit square tile grid layouts.
    """

    dataclass_type = AutoTileGridLayout

    type = fields.Constant("auto-tile-grid", dump_only=True)
    tile_size = fields.Nested(DistanceSchema, required=True)
    min_column_gap = fields.Nested(
        DistanceSchema,
        required=False,
        allow_none=True,
        load_default=None,
    )
    min_row_gap = fields.Nested(
        DistanceSchema,
        required=False,
        allow_none=True,
        load_default=None,
    )
    outer_gutters = fields.Boolean(required=False, load_default=True)
    alignment = fields.Nested(
        GridAlignmentSchema,
        required=False,
        load_default=GridAlignment,
    )
    section_padding = fields.Nested(
        PhysicalPaddingSchema,
        required=False,
        load_default=PhysicalPadding.zero,
    )


class ImageLayerSpecSchema(TaggedDataclassSchema):
    """
    Marshmallow schema for layered page image layers.
    """

    dataclass_type = ImageLayerSpec

    type = fields.Constant("image", dump_only=True)
    path = fields.String(required=True)
    box = fields.Nested(PhysicalBoxSchema, required=True)
    image_scaling = fields.Nested(
        ImageScalingSchema,
        required=False,
        load_default=ImageScaling,
    )
    require_aspect_match = fields.Boolean(required=False, load_default=False)
    opacity = fields.Float(
        required=False,
        load_default=1.0,
        validate=validate.Range(min=0.0, max=1.0),
    )


class TextLayerSpecSchema(TaggedDataclassSchema):
    """
    Marshmallow schema for layered page text layers.
    """

    dataclass_type = TextLayerSpec

    type = fields.Constant("text", dump_only=True)
    text = fields.String(required=True)
    placement = fields.Nested(DocumentTextPlacementSchema, required=True)
    style = fields.Nested(DocumentTextStyleSchema, required=True)


class DocumentLayerSchema(fields.Field):
    """
    Polymorphic field for layered page document layers.
    """

    _dump_schemas: dict[type[DocumentLayer], type[Schema]] = {
        TextLayerSpec: TextLayerSpecSchema,
        ImageLayerSpec: ImageLayerSpecSchema,
    }
    _load_schemas = {
        "text": TextLayerSpecSchema,
        "image": ImageLayerSpecSchema,
    }

    def _serialize(self, value: DocumentLayer, attr: str, obj: Any, **kwargs) -> Any:
        for layer_type, schema_type in self._dump_schemas.items():
            if isinstance(value, layer_type):
                return schema_type().dump(value)
        raise ValidationError(f"Unsupported document layer {type(value).__name__}")

    def _deserialize(
        self,
        value: Any,
        attr: str | None,
        data: Any,
        **kwargs: Any,
    ) -> DocumentLayer:
        if not isinstance(value, dict):
            raise ValidationError("Expected document layer object")
        try:
            schema_type = self._load_schemas[value.get("type")]
        except KeyError:
            raise ValidationError(
                f"Unsupported document layer type {value.get('type')!r}"
            ) from None
        return schema_type().load(value)


class GridLayoutSchema(fields.Field):
    """
    Polymorphic field for grid-based document section layouts.
    """

    _dump_schemas = {
        GridSectionLayout: GridSectionLayoutSchema,
    }
    _load_schemas = {
        "grid": GridSectionLayoutSchema,
    }

    def _serialize(self, value: Any, attr: str, obj: Any, **kwargs) -> Any:
        for layout_type, schema_type in self._dump_schemas.items():
            if isinstance(value, layout_type):
                return schema_type().dump(value)
        raise ValidationError(f"Unsupported document layout {type(value).__name__}")

    def _deserialize(
        self,
        value: Any,
        attr: str | None,
        data: Any,
        **kwargs: Any,
    ) -> GridSectionLayout:
        if not isinstance(value, dict):
            raise ValidationError("Expected document layout object")
        try:
            schema_type = self._load_schemas[value.get("type")]
        except KeyError:
            raise ValidationError(
                f"Unsupported document layout type {value.get('type')!r}"
            ) from None
        return schema_type().load(value)


class PageNumberRangeSchema(DataclassSchema):
    """
    Marshmallow schema for page number visibility ranges.
    """

    dataclass_type = PageNumberRange

    start = fields.Integer(
        required=False,
        load_default=1,
        validate=validate.Range(min=1),
    )
    end = fields.Integer(
        required=False,
        allow_none=True,
        load_default=None,
        validate=validate.Range(min=1),
    )


class PageNumberVisibilitySchema(DataclassSchema):
    """
    Marshmallow schema for page number visibility.
    """

    dataclass_type = PageNumberVisibility

    mode = fields.Enum(
        PageNumberVisibilityMode,
        by_value=True,
        required=False,
        load_default=PageNumberVisibilityMode.ALL,
    )
    range = fields.Nested(
        PageNumberRangeSchema,
        required=False,
        load_default=PageNumberRange,
    )


class PageNumberingSchema(DataclassSchema):
    """
    Marshmallow schema for page numbering settings.
    """

    dataclass_type = PageNumbering

    enabled = fields.Boolean(required=False, load_default=False)
    visibility = fields.Nested(
        PageNumberVisibilitySchema,
        required=False,
        load_default=PageNumberVisibility,
    )
    style = fields.Enum(
        PageNumberStyle,
        by_value=True,
        required=False,
        load_default=PageNumberStyle.ARABIC,
    )
    template = fields.String(required=False, load_default="{page}")
    first_value = fields.Integer(
        required=False,
        load_default=1,
        validate=validate.Range(min=1),
    )
    continuity = fields.Enum(
        PageNumberContinuity,
        by_value=True,
        required=False,
        load_default=PageNumberContinuity.CONTINUOUS,
    )
    text_style = fields.Nested(
        DocumentTextStyleSchema,
        required=False,
        allow_none=True,
        load_default=None,
    )
    placement = fields.Nested(
        DocumentTextPlacementSchema,
        required=False,
        allow_none=True,
        load_default=None,
    )


class SectionStretchPolicySchema(DataclassSchema):
    """
    Marshmallow schema for section stretching policy.
    """

    dataclass_type = SectionStretchPolicy

    enabled = fields.Boolean(required=False, load_default=False)
    weight = fields.Integer(
        required=False,
        load_default=1,
        validate=validate.Range(min=1),
    )


class SectionPaginationSchema(DataclassSchema):
    """
    Marshmallow schema for section pagination settings.
    """

    dataclass_type = SectionPagination

    stretch = fields.Nested(
        SectionStretchPolicySchema,
        required=False,
        load_default=SectionStretchPolicy,
    )


class _DocumentSectionCommonSchema(TaggedDataclassSchema):
    """
    Common fields for document section schemas.
    """

    name = fields.String(required=False, allow_none=True, load_default=None)
    background = PageBackgroundSchema(
        required=False,
        allow_none=True,
        load_default=None,
    )
    page_numbering = fields.Nested(
        PageNumberingSchema,
        required=False,
        load_default=PageNumbering,
    )
    pagination = fields.Nested(
        SectionPaginationSchema,
        required=False,
        load_default=SectionPagination,
    )


class LayeredPageSectionSchema(_DocumentSectionCommonSchema):
    """
    Marshmallow schema for a document section composed from page layers.
    """

    dataclass_type = LayeredPageSection

    type = fields.Constant("layered-page", dump_only=True)
    layers = fields.List(
        DocumentLayerSchema(),
        required=False,
        load_default=tuple,
    )


class GallerySectionSchema(_DocumentSectionCommonSchema):
    """
    Marshmallow schema for a gallery document section.
    """

    dataclass_type = GallerySection

    type = fields.Constant("gallery", dump_only=True)
    source = DocumentContentSourceSchema(required=True)
    layout = GridLayoutSchema(required=True)


class ManualSectionSchema(_DocumentSectionCommonSchema):
    """
    Marshmallow schema for a document section backed by a project manual.
    """

    dataclass_type = ManualSection

    type = fields.Constant("manual", dump_only=True)
    manual = fields.Nested(ManualReferenceSchema, required=True)
    manual_style = fields.Nested(
        ManualStyleReferenceSchema,
        required=False,
        allow_none=True,
        load_default=None,
    )
    layout = GridLayoutSchema(required=True)


class SetInventorySectionSchema(_DocumentSectionCommonSchema):
    """
    Marshmallow schema for set inventory document sections.
    """

    dataclass_type = SetInventorySection

    type = fields.Constant("set-inventory", dump_only=True)
    set_id = fields.String(
        required=False,
        allow_none=True,
        load_default=None,
    )
    include_extras = fields.Boolean(load_default=False)
    layout = fields.Nested(AutoTileGridLayoutSchema, required=True)
    tile_style = fields.Nested(
        InventoryTileStyleSchema,
        required=False,
        load_default=InventoryTileStyle,
    )
    count_label = fields.Nested(
        InventoryCountLabelSchema,
        required=False,
        load_default=InventoryCountLabel,
    )
    rendering = fields.Nested(
        SetInventoryRenderingSchema,
        required=False,
        load_default=SetInventoryRendering,
    )


class DocumentSectionSchema(fields.Field):
    """
    Polymorphic field for document sections.
    """

    _dump_schemas = {
        LayeredPageSection: LayeredPageSectionSchema,
        ManualSection: ManualSectionSchema,
        GallerySection: GallerySectionSchema,
        SetInventorySection: SetInventorySectionSchema,
    }
    _load_schemas = {
        "layered-page": LayeredPageSectionSchema,
        "manual": ManualSectionSchema,
        "gallery": GallerySectionSchema,
        "set-inventory": SetInventorySectionSchema,
    }

    def _serialize(self, value: Any, attr: str, obj: Any, **kwargs) -> Any:
        for section_type, schema_type in self._dump_schemas.items():
            if isinstance(value, section_type):
                return schema_type().dump(value)
        raise ValidationError(f"Unsupported document section {type(value).__name__}")

    def _deserialize(
        self,
        value: Any,
        attr: str | None,
        data: Any,
        **kwargs: Any,
    ) -> LayeredPageSection | ManualSection | GallerySection | SetInventorySection:
        if not isinstance(value, dict):
            raise ValidationError("Expected document section object")
        try:
            schema_type = self._load_schemas[value.get("type")]
        except KeyError:
            raise ValidationError(
                f"Unsupported document section type {value.get('type')!r}"
            ) from None
        return schema_type().load(value)


class PagedDocumentSpecSchema(Schema):
    """
    Marshmallow schema for paged document specifications.
    """

    page_setup = fields.Nested(
        PageSetupSchema,
        required=False,
        allow_none=True,
        load_default=None,
    )
    page_format_id = PageFormatIdSchema(
        data_key="page_format",
        required=False,
        allow_none=True,
        load_default=None,
    )
    sections = fields.List(DocumentSectionSchema(), required=True)
    page_count_policy = fields.Nested(
        PageCountPolicySchema,
        required=False,
        load_default=PageCountPolicy,
    )
    raster_image_policy = fields.Nested(
        RasterImagePolicySchema,
        required=False,
        load_default=RasterImagePolicy,
    )
    background = PageBackgroundSchema(
        required=False,
        allow_none=True,
        load_default=None,
    )

    @post_load
    def make_spec(self, data: dict[str, Any], **_: Any) -> PagedDocumentSpec:
        """
        Create a paged document specification.
        """
        return PagedDocumentSpec(
            page_setup=data["page_setup"],
            page_format_id=data["page_format_id"],
            sections=tuple(data["sections"]),
            page_count_policy=data["page_count_policy"],
            raster_image_policy=data["raster_image_policy"],
            background=data["background"],
        )


class DocumentConfigSchema(Schema):
    """
    Marshmallow schema for document YAML files.
    """

    id = DocumentIdSchema(required=True)
    description = fields.String(required=False, allow_none=True, load_default=None)
    tags = TagsField(load_default=tuple, dump_default=tuple)
    spec = fields.Nested(PagedDocumentSpecSchema, required=True)

    @post_load
    def make_config(self, data: dict[str, Any], **_: Any) -> DocumentConfig:
        """
        Create a loaded document configuration.
        """
        return DocumentConfig(
            id=data["id"],
            description=data["description"],
            tags=data["tags"],
            spec=data["spec"],
        )
