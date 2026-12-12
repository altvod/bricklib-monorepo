import dataclasses
import io
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

from bricklib_core.colors.model import RgbaColor
from bricklib_documents.errors import DocumentExportError, DocumentLayoutError
from bricklib_documents.export import (
    DocxDocumentExporter,
    DocxExportRequest,
    PageImageExporter,
    PageImageExportRequest,
    PdfDocumentExporter,
    PdfExportRequest,
)
from bricklib_documents.export_profiles import (
    PdfConformance,
    ResolvedPdfExportProfile,
    ResolvedPdfOutputIntent,
)
from bricklib_documents.layout import (
    AutoTileGridLayout,
    GridAlignment,
    GridFillMode,
    GridHorizontalAlignment,
    GridSectionLayout,
    GridTileSize,
    GridVerticalAlignment,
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
    PageCountPolicy,
    PagedDocumentSpec,
    PageMarginPolicy,
    PageNumbering,
    PageNumberVisibility,
    PageNumberVisibilityMode,
    PageSetup,
    PhysicalAxisSpacing,
    PhysicalPadding,
    RasterImagePolicy,
    SectionPagination,
    SectionStretchPolicy,
    SetInventorySection,
    TileCornerShape,
    TileCornerStyle,
    TileFrameStyle,
    TileLabelPlacement,
    millimeters,
)
from bricklib_documents.pagination import DocumentPaginator, ResolvedDocumentSection
from bricklib_documents.rendering import BuildPagedDocumentRequest, PagedDocumentBuilder
from bricklib_documents.sources import (
    DocumentBuildOptions,
    DocumentSourceResolver,
    ManualCompilationMode,
    ManualReference,
    ManualStyleReference,
    ResolvedDocumentImage,
    ResolvedInventoryItem,
    ResolvedSectionContent,
)
from bricklib_manuals.compilation.filesystem import FileSystemCompiledManualStore
from bricklib_manuals.compilation.model import (
    CompiledManualBuildInfo,
    CompiledManualSourceInfo,
    StepOutputKind,
)
from bricklib_manuals.compilation.store import (
    BeginCompiledManualWriteRequest,
    WriteCompiledManualStepRequest,
)
from bricklib_rendering.composition.model import RasterImage
from bricklib_rendering.composition.pillow import (
    import_pillow_image_composer_dependencies,
)
from bricklib_rendering.output import ImageSize, OutputResolution, PhysicalSize


class DocumentPaginationTest(unittest.TestCase):
    def test_document_builder_resolves_manual_sections_through_manual_path(
        self,
    ) -> None:
        spec = _document_spec(
            sections=(
                ManualSection(
                    manual=ManualReference("build"),
                    manual_style=ManualStyleReference("default-manual"),
                    layout=GridSectionLayout(columns=1, rows=1),
                ),
            )
        )
        resolver = _RecordingSourceResolver(_content(1))
        document = PagedDocumentBuilder(resolver).build(BuildPagedDocumentRequest(spec))

        self.assertEqual(len(document.pages), 1)
        self.assertEqual(resolver.manual_ids, ["build"])
        self.assertEqual(resolver.manual_style_ids, ["default-manual"])
        self.assertEqual(resolver.generic_sources, [])

    def test_document_source_resolver_preserves_compiled_manual_step_tags(
        self,
    ) -> None:
        image = _raster_image(ImageSize(20, 20))
        with tempfile.TemporaryDirectory() as directory:
            base_dir = Path(directory)
            store = FileSystemCompiledManualStore(base_dir / "build")
            session = store.begin_write(
                BeginCompiledManualWriteRequest(
                    CompiledManualBuildInfo(
                        source=CompiledManualSourceInfo(
                            manual_id="build",
                            path="manuals/build.bams",
                            hash="source-hash",
                        )
                    )
                )
            )
            session.write_step(
                WriteCompiledManualStepRequest(
                    index=1,
                    step_name="prepare",
                    output_kind=StepOutputKind.SUBASSEMBLY,
                    visible=True,
                    image=image,
                    tags=("full_page", "important"),
                )
            )
            session.finish()

            content = DocumentSourceResolver(
                project_dir=base_dir,
                build_options=DocumentBuildOptions(
                    compiled_manuals_base_dir=base_dir,
                    manual_compilation_mode=ManualCompilationMode.REQUIRE_COMPILED,
                ),
            ).resolve_manual(ManualReference("build"))

        self.assertEqual(content.images[0].label, "prepare")
        self.assertEqual(content.images[0].tags, ("full_page", "important"))

    def test_grid_pagination_spreads_images_across_pages(self) -> None:
        spec = _document_spec(
            sections=(
                GallerySection(
                    source=_image_source(),
                    layout=GridSectionLayout(columns=2, rows=2),
                ),
            )
        )

        document = _paginate(spec, [_content(5)])

        self.assertEqual(len(document.pages), 2)
        self.assertEqual([len(page.images) for page in document.pages], [4, 1])

    def test_grid_pagination_attaches_tile_borders(self) -> None:
        border = ImageBorderStyle(
            width=millimeters("0.5"),
            color=RgbaColor(0.5, 0.5, 0.5),
            style=BorderLineStyle.DASHED,
        )
        spec = _document_spec(
            sections=(
                GallerySection(
                    source=_image_source(),
                    layout=GridSectionLayout(
                        columns=1,
                        rows=1,
                        tile_border=border,
                    ),
                ),
            )
        )

        document = _paginate(spec, [_content(1)])

        self.assertEqual(document.pages[0].images[0].border, border)

    def test_inventory_grid_derives_rows_columns_and_even_outer_gutters(self) -> None:
        spec = _document_spec(
            page_setup=PageSetup(
                trim_size=PhysicalSize(millimeters("100"), millimeters("70")),
                resolution=OutputResolution(100),
                margins=PhysicalPadding.zero(),
            ),
            sections=(
                SetInventorySection(
                    layout=AutoTileGridLayout(
                        tile_size=millimeters("20"),
                        min_column_gap=millimeters("2"),
                        min_row_gap=millimeters("2"),
                        outer_gutters=True,
                    )
                ),
            ),
        )

        document = _paginate(spec, [_inventory_content(7)])

        self.assertEqual(len(document.pages), 1)
        page = document.pages[0]
        self.assertEqual(len(page.images), 7)
        self.assertEqual(str(page.images[0].box.x.value), "4")
        self.assertEqual(str(page.images[1].box.x.value), "28")
        self.assertEqual(str(page.images[0].box.y.value), "2.5")
        self.assertEqual(str(page.images[4].box.y.value), "25.0")

    def test_inventory_tile_spacing_insets_frame_not_image_inside_frame(self) -> None:
        spec = _document_spec(
            page_setup=PageSetup(
                trim_size=PhysicalSize(millimeters("50"), millimeters("50")),
                resolution=OutputResolution(100),
                margins=PhysicalPadding.zero(),
            ),
            sections=(
                SetInventorySection(
                    layout=AutoTileGridLayout(
                        tile_size=millimeters("20"),
                        outer_gutters=False,
                    ),
                    tile_style=InventoryTileStyle(
                        spacing=PhysicalAxisSpacing(
                            horizontal=millimeters("2"),
                            vertical=millimeters("3"),
                        )
                    ),
                ),
            ),
        )

        document = _build_inventory_document(spec, _inventory_content(1))
        image_box = document.pages[0].images[0].box

        self.assertEqual(str(image_box.x.value), "2")
        self.assertEqual(str(image_box.y.value), "3")
        self.assertEqual(str(image_box.width.value), "16")
        self.assertEqual(str(image_box.height.value), "14")

    def test_inventory_grid_paginates_from_derived_capacity(self) -> None:
        spec = _document_spec(
            page_setup=PageSetup(
                trim_size=PhysicalSize(millimeters("50"), millimeters("50")),
                resolution=OutputResolution(100),
                margins=PhysicalPadding.zero(),
            ),
            sections=(
                SetInventorySection(
                    layout=AutoTileGridLayout(
                        tile_size=millimeters("20"),
                        min_column_gap=millimeters("2"),
                        min_row_gap=millimeters("2"),
                    )
                ),
            ),
        )

        document = _paginate(spec, [_inventory_content(5)])

        self.assertEqual(len(document.pages), 2)
        self.assertEqual([len(page.images) for page in document.pages], [4, 1])
        self.assertEqual(
            document.pages[0].images[0].box,
            document.pages[1].images[0].box,
        )

    def test_inventory_count_labels_follow_mode(self) -> None:
        spec = _document_spec(
            sections=(
                SetInventorySection(
                    layout=AutoTileGridLayout(tile_size=millimeters("10")),
                    count_label=InventoryCountLabel(
                        mode=CountLabelMode.ONLY_MULTIPLE,
                        placement=InventoryCountLabelPlacement(
                            anchor=TileLabelPlacement.BOTTOM_RIGHT
                        ),
                    ),
                ),
            ),
        )

        document = _build_inventory_document(
            spec,
            _inventory_content_from_counts((1, 2, 3)),
        )

        self.assertEqual(document.pages[0].texts, ())
        dark_pixel_counts = [
            len(_dark_pixels(_open_raster(document.pages[0].images[index].image)))
            for index in range(3)
        ]
        self.assertEqual(dark_pixel_counts[0], 0)
        self.assertGreater(dark_pixel_counts[1], 0)
        self.assertGreater(dark_pixel_counts[2], 0)

    def test_inventory_count_label_uses_anchor_and_physical_offsets(self) -> None:
        spec = _document_spec(
            page_setup=PageSetup(
                trim_size=PhysicalSize(millimeters("30"), millimeters("30")),
                resolution=OutputResolution(100),
                margins=PhysicalPadding.zero(),
            ),
            sections=(
                SetInventorySection(
                    layout=AutoTileGridLayout(
                        tile_size=millimeters("20"),
                        outer_gutters=False,
                    ),
                    count_label=InventoryCountLabel(
                        mode=CountLabelMode.ALWAYS,
                        placement=InventoryCountLabelPlacement(
                            anchor=TileLabelPlacement.TOP_CENTER,
                            offset_x=millimeters("2"),
                            offset_y=millimeters("3"),
                        ),
                    ),
                ),
            ),
        )

        document = _build_inventory_document(spec, _inventory_content_from_counts((4,)))

        self.assertEqual(document.pages[0].texts, ())
        dark_pixels = _dark_pixels(_open_raster(document.pages[0].images[0].image))
        self.assertGreater(len(dark_pixels), 0)
        self.assertGreater(min(x for x, _ in dark_pixels), 20)
        self.assertGreaterEqual(min(y for _, y in dark_pixels), 10)
        self.assertLess(max(y for _, y in dark_pixels), 30)

    def test_inventory_grid_rejects_tile_larger_than_content_box(self) -> None:
        spec = _document_spec(
            sections=(
                SetInventorySection(
                    layout=AutoTileGridLayout(tile_size=millimeters("40")),
                ),
            ),
        )

        with self.assertRaisesRegex(DocumentLayoutError, "tile size exceeds"):
            _paginate(spec, [_inventory_content(1)])

    def test_multiple_of_policy_redistributes_stretchable_grid_pages(self) -> None:
        spec = _document_spec(
            page_count_policy=PageCountPolicy(multiple_of=4),
            sections=(
                GallerySection(
                    source=_image_source(),
                    layout=GridSectionLayout(columns=2, rows=2),
                    pagination=SectionPagination(
                        stretch=SectionStretchPolicy(enabled=True, weight=1)
                    ),
                ),
            ),
        )

        document = _paginate(spec, [_content(8)])

        self.assertEqual(len(document.pages), 4)
        self.assertEqual([len(page.images) for page in document.pages], [2, 2, 2, 2])

    def test_page_number_visibility_is_section_relative_after_stretching(self) -> None:
        spec = _document_spec(
            page_count_policy=PageCountPolicy(multiple_of=4),
            sections=(
                GallerySection(
                    source=_image_source(),
                    layout=GridSectionLayout(columns=1, rows=1),
                    page_numbering=PageNumbering(
                        enabled=True,
                        visibility=PageNumberVisibility(PageNumberVisibilityMode.ODD),
                    ),
                    pagination=SectionPagination(
                        stretch=SectionStretchPolicy(enabled=True)
                    ),
                ),
            ),
        )

        document = _paginate(spec, [_content(4)])

        self.assertEqual(
            [text.text for page in document.pages for text in page.texts],
            ["1", "3"],
        )

    def test_require_aspect_match_rejects_mismatched_image(self) -> None:
        spec = _document_spec(
            sections=(
                GallerySection(
                    source=_image_source(),
                    layout=GridSectionLayout(
                        columns=1,
                        rows=1,
                        fill_mode=GridFillMode.SPACED,
                        require_aspect_match=True,
                    ),
                ),
            )
        )

        with self.assertRaises(DocumentLayoutError):
            _paginate(spec, [_content(1, size=ImageSize(100, 10))])

    def test_layered_page_section_places_text_layers(self) -> None:
        spec = _document_spec(
            sections=(
                LayeredPageSection(
                    layers=(
                        TextLayerSpec(
                            text="Cover",
                            placement=DocumentTextPlacement(
                                anchor=DocumentTextAnchor.TOP_LEFT,
                                offset=DocumentTextOffset(
                                    x=millimeters("0"),
                                    y=millimeters("0"),
                                ),
                                box=DocumentTextBoxSize(
                                    width=millimeters("25.4"),
                                    height=millimeters("10"),
                                ),
                                text_alignment=DocumentTextAlignment(
                                    horizontal=DocumentTextHorizontalAlignment.RIGHT,
                                    vertical=DocumentTextVerticalAlignment.BOTTOM,
                                ),
                            ),
                            style=DocumentTextStyle(RgbaColor(0.0, 0.0, 0.0)),
                        ),
                    ),
                ),
            )
        )

        document = _paginate(spec, [ResolvedSectionContent()])

        self.assertEqual(document.pages[0].texts[0].text, "Cover")
        self.assertEqual(
            document.pages[0].texts[0].placement.text_alignment.horizontal,
            DocumentTextHorizontalAlignment.RIGHT,
        )
        self.assertEqual(
            document.pages[0].texts[0].placement.text_alignment.vertical,
            DocumentTextVerticalAlignment.BOTTOM,
        )

    def test_sticky_grid_uses_configured_gap_without_spacing_to_page_edges(
        self,
    ) -> None:
        spec = _document_spec(
            sections=(
                GallerySection(
                    source=_image_source(),
                    layout=GridSectionLayout(
                        columns=2,
                        rows=1,
                        column_gap=millimeters("5"),
                    ),
                ),
            )
        )

        document = _paginate(spec, [_content(2)])

        first, second = document.pages[0].images
        self.assertEqual(str(first.box.width.value), "10.2")
        self.assertEqual(str(first.box.height.value), "10.2")
        self.assertEqual(
            str(second.box.x.value - first.box.x.value - first.box.width.value),
            "5.0",
        )
        self.assertEqual(str(first.box.y.value), "7.6")

    def test_sticky_grid_alignment_controls_extra_space(self) -> None:
        spec = _document_spec(
            sections=(
                GallerySection(
                    source=_image_source(),
                    layout=GridSectionLayout(
                        columns=2,
                        rows=1,
                        column_gap=millimeters("2"),
                        alignment=GridAlignment(
                            horizontal=GridHorizontalAlignment.RIGHT,
                            vertical=GridVerticalAlignment.BOTTOM,
                        ),
                        tile_size=GridTileSize(
                            width=millimeters("5"),
                            height=millimeters("5"),
                        ),
                    ),
                ),
            )
        )

        document = _paginate(spec, [_content(2)])

        first, _ = document.pages[0].images
        self.assertEqual(str(first.box.x.value), "13.4")
        self.assertEqual(str(first.box.y.value), "20.4")

    def test_page_margin_policy_applies_odd_and_even_content_boxes(self) -> None:
        spec = _document_spec(
            page_setup=PageSetup(
                trim_size=PhysicalSize(millimeters("30"), millimeters("30")),
                resolution=OutputResolution(100),
                margins=PageMarginPolicy(
                    default=PhysicalPadding.zero(),
                    odd=PhysicalPadding(
                        top=millimeters("1"),
                        right=millimeters("1"),
                        bottom=millimeters("1"),
                        left=millimeters("1"),
                    ),
                    even=PhysicalPadding(
                        top=millimeters("2"),
                        right=millimeters("2"),
                        bottom=millimeters("2"),
                        left=millimeters("2"),
                    ),
                ),
            ),
            sections=(
                GallerySection(
                    source=_image_source(),
                    layout=GridSectionLayout(columns=1, rows=1),
                ),
            ),
        )

        document = _paginate(spec, [_content(2)])

        self.assertEqual(str(document.pages[0].images[0].box.x.value), "1")
        self.assertEqual(str(document.pages[1].images[0].box.x.value), "2")


class DocumentExportTest(unittest.TestCase):
    def test_page_image_export_uses_document_resolution(self) -> None:
        spec = _document_spec()
        document = _paginate(spec, [_content(1)])

        result = PageImageExporter().export(PageImageExportRequest(document))

        self.assertEqual(result.pages[0].pixel_size, ImageSize(100, 100))

    def test_page_image_export_draws_tile_border(self) -> None:
        spec = _document_spec(
            sections=(
                GallerySection(
                    source=_image_source(),
                    layout=GridSectionLayout(
                        columns=1,
                        rows=1,
                        tile_border=ImageBorderStyle(
                            width=millimeters("1"),
                            color=RgbaColor(0.0, 0.0, 0.0),
                        ),
                    ),
                ),
            )
        )
        document = _paginate(spec, [_content(1)])

        result = PageImageExporter().export(PageImageExportRequest(document))

        dependencies = import_pillow_image_composer_dependencies()
        image = dependencies.image.open(io.BytesIO(result.pages[0].image)).convert(
            "RGBA"
        )
        self.assertEqual(image.getpixel((1, 1)), (0, 0, 0, 255))

    def test_page_image_export_draws_inventory_tile_border_above_image(self) -> None:
        spec = _document_spec(
            sections=(
                SetInventorySection(
                    layout=AutoTileGridLayout(
                        tile_size=millimeters("20"),
                        outer_gutters=False,
                    ),
                    tile_style=InventoryTileStyle(
                        frame=TileFrameStyle(
                            border=ImageBorderStyle(
                                width=millimeters("1"),
                                color=RgbaColor(0.0, 0.0, 0.0),
                            )
                        )
                    ),
                ),
            )
        )
        document = _build_inventory_document(spec, _inventory_content(1))

        result = PageImageExporter().export(PageImageExportRequest(document))

        dependencies = import_pillow_image_composer_dependencies()
        image = dependencies.image.open(io.BytesIO(result.pages[0].image)).convert(
            "RGBA"
        )
        self.assertEqual(image.getpixel((12, 12)), (0, 0, 0, 255))

    def test_page_image_export_applies_alpha_to_non_square_inventory_border(
        self,
    ) -> None:
        for shape in (TileCornerShape.ROUNDED, TileCornerShape.CUT):
            with self.subTest(shape=shape):
                spec = _document_spec(
                    sections=(
                        SetInventorySection(
                            layout=AutoTileGridLayout(
                                tile_size=millimeters("20"),
                                outer_gutters=False,
                            ),
                            tile_style=InventoryTileStyle(
                                frame=TileFrameStyle(
                                    border=ImageBorderStyle(
                                        width=millimeters("1"),
                                        color=RgbaColor(0.0, 0.0, 0.0, 0.5),
                                    ),
                                    corners=TileCornerStyle(
                                        shape=shape,
                                        radius=millimeters("3"),
                                    ),
                                )
                            ),
                        ),
                    )
                )
                document = _build_inventory_document(spec, _inventory_content(1))

                result = PageImageExporter().export(PageImageExportRequest(document))

                dependencies = import_pillow_image_composer_dependencies()
                image = dependencies.image.open(
                    io.BytesIO(result.pages[0].image)
                ).convert("RGBA")
                red, green, blue, alpha = image.getpixel((39, 11))
                self.assertEqual(alpha, 255)
                self.assertTrue(100 <= red <= 180)
                self.assertEqual(red, green)
                self.assertEqual(green, blue)

    def test_page_image_export_clips_inventory_content_to_non_square_corners(
        self,
    ) -> None:
        for shape in (TileCornerShape.ROUNDED, TileCornerShape.CUT):
            with self.subTest(shape=shape):
                spec = _document_spec(
                    sections=(
                        SetInventorySection(
                            layout=AutoTileGridLayout(
                                tile_size=millimeters("20"),
                                outer_gutters=False,
                            ),
                            tile_style=InventoryTileStyle(
                                frame=TileFrameStyle(
                                    corners=TileCornerStyle(
                                        shape=shape,
                                        radius=millimeters("3"),
                                    ),
                                )
                            ),
                        ),
                    )
                )
                document = dataclasses.replace(
                    _build_inventory_document(spec, _inventory_content(1)),
                    background=ColorPageBackground(RgbaColor(0.0, 0.0, 1.0)),
                )

                result = PageImageExporter().export(PageImageExportRequest(document))

                dependencies = import_pillow_image_composer_dependencies()
                image = dependencies.image.open(
                    io.BytesIO(result.pages[0].image)
                ).convert("RGBA")
                self.assertEqual(image.getpixel((11, 11)), (0, 0, 255, 255))

    def test_actual_size_requires_physical_metadata_when_policy_fails(self) -> None:
        spec = _document_spec(
            sections=(
                GallerySection(
                    source=_image_source(),
                    layout=GridSectionLayout(
                        columns=1,
                        rows=1,
                        image_scaling=ImageScaling(ImageScalingMode.ACTUAL_SIZE),
                    ),
                ),
            )
        )
        document = _paginate(spec, [_content(1)])

        with self.assertRaises(DocumentExportError):
            PageImageExporter().export(
                PageImageExportRequest(
                    document,
                    RasterImagePolicy(MissingPhysicalSizeMode.FAIL),
                )
            )

    def test_pdf_export_writes_images_as_xobjects(self) -> None:
        spec = _document_spec(
            sections=(
                GallerySection(
                    source=_image_source(),
                    layout=GridSectionLayout(
                        columns=1,
                        rows=1,
                        tile_border=ImageBorderStyle(
                            width=millimeters("0.5"),
                            color=RgbaColor(0.5, 0.5, 0.5),
                            style=BorderLineStyle.DASHED,
                        ),
                    ),
                    page_numbering=PageNumbering(enabled=True),
                ),
            )
        )
        document = _paginate(spec, [_content(1)])

        result = PdfDocumentExporter().export(PdfExportRequest(document))

        self.assertTrue(result.document.startswith(b"%PDF-1.4"))
        self.assertIn(b"/Subtype /Image", result.document)
        self.assertIn(b"/Type /Font", result.document)
        self.assertIn(b"] 0 d", result.document)
        self.assertIn(b" re S Q", result.document)

    def test_standard_pdf_declares_srgb_for_images_and_vector_colors(self) -> None:
        document = _paginate(_document_spec(), [_content(1)])

        result = PdfDocumentExporter().export(PdfExportRequest(document))

        self.assertIn(b"/ColorSpace [/ICCBased", result.document)
        self.assertIn(b"/ColorSpace << /CS0 [/ICCBased", result.document)
        self.assertNotIn(b"/ColorSpace /DeviceRGB", result.document)

    def test_pdf_x_1a_flattens_pages_to_cmyk_with_output_intent(self) -> None:
        document = _paginate(_document_spec(), [_content(1)])
        profile = ResolvedPdfExportProfile(
            conformance=PdfConformance.PDF_X_1A_2003,
            output_intent=ResolvedPdfOutputIntent(registered="FOGRA27"),
        )

        result = PdfDocumentExporter().export(
            PdfExportRequest(document, profile=profile)
        )

        self.assertIn(b"/GTS_PDFXVersion (PDF/X-1a:2003)", result.document)
        self.assertIn(b"/OutputConditionIdentifier (FOGRA27)", result.document)
        self.assertIn(b"/DeviceCMYK", result.document)
        self.assertNotIn(b"/DeviceRGB", result.document)
        self.assertNotIn(b"/Type /Font", result.document)

    def test_docx_export_writes_separate_image_parts(self) -> None:
        spec = _document_spec(
            sections=(
                GallerySection(
                    source=_image_source(),
                    layout=GridSectionLayout(
                        columns=2,
                        rows=1,
                        tile_border=ImageBorderStyle(
                            width=millimeters("0.5"),
                            color=RgbaColor(0.5, 0.5, 0.5),
                            style=BorderLineStyle.DASHED,
                        ),
                    ),
                    page_numbering=PageNumbering(enabled=True),
                ),
            )
        )
        document = _paginate(spec, [_content(2)])

        result = DocxDocumentExporter().export(DocxExportRequest(document))

        with ZipFile(io.BytesIO(result.document)) as archive:
            names = set(archive.namelist())
            document_xml = archive.read("word/document.xml")
            relationships_xml = archive.read("word/_rels/document.xml.rels")

        self.assertIn("word/media/image1.png", names)
        self.assertIn("word/media/image2.png", names)
        self.assertIn(b"<w:drawing>", document_xml)
        self.assertIn(b"<wp:anchor", document_xml)
        self.assertNotIn(b"<wp:inline", document_xml)
        self.assertIn(b'relativeFrom="page"', document_xml)
        self.assertIn(b"<a:ln", document_xml)
        self.assertIn(b'<a:prstDash val="dash"/>', document_xml)
        self.assertIn(b"<v:shape", document_xml)
        self.assertNotIn(b"<v:rect", document_xml)
        self.assertIn(b"mso-position-horizontal-relative:page", document_xml)
        self.assertIn(b"relationships/image", relationships_xml)

    def test_docx_export_preserves_border_alpha(self) -> None:
        spec = _document_spec(
            sections=(
                GallerySection(
                    source=_image_source(),
                    layout=GridSectionLayout(columns=1, rows=1),
                ),
            )
        )
        document = _paginate(spec, [_content(1)])
        document = dataclasses.replace(
            document,
            pages=(
                dataclasses.replace(
                    document.pages[0],
                    images=(
                        dataclasses.replace(
                            document.pages[0].images[0],
                            border=ImageBorderStyle(
                                width=millimeters("1"),
                                color=RgbaColor(0.0, 0.0, 0.0, 0.5),
                            ),
                        ),
                    ),
                ),
            ),
        )

        result = DocxDocumentExporter().export(DocxExportRequest(document))

        with ZipFile(io.BytesIO(result.document)) as archive:
            document_xml = archive.read("word/document.xml")

        self.assertIn(b'<a:alpha val="50000"/>', document_xml)

    def test_docx_export_uses_page_breaks_only_between_pages(self) -> None:
        spec = _document_spec(
            sections=(
                GallerySection(
                    source=_image_source(),
                    layout=GridSectionLayout(columns=1, rows=1),
                ),
            )
        )
        document = _paginate(spec, [_content(3)])

        result = DocxDocumentExporter().export(DocxExportRequest(document))

        with ZipFile(io.BytesIO(result.document)) as archive:
            document_xml = archive.read("word/document.xml")

        self.assertEqual(len(document.pages), 3)
        self.assertEqual(document_xml.count(b'w:type="page"'), 2)
        self.assertEqual(document_xml.count(b"<wp:anchor"), 3)
        self.assertNotIn(b"<wp:inline", document_xml)


def _document_spec(
    *,
    page_setup: PageSetup | None = None,
    sections=None,
    page_count_policy: PageCountPolicy | None = None,
) -> PagedDocumentSpec:
    return PagedDocumentSpec(
        page_setup=page_setup
        or PageSetup(
            trim_size=PhysicalSize(millimeters("25.4"), millimeters("25.4")),
            resolution=OutputResolution(100),
            margins=PhysicalPadding.zero(),
        ),
        sections=sections
        or (
            GallerySection(
                source=_image_source(),
                layout=GridSectionLayout(columns=1, rows=1),
            ),
        ),
        page_count_policy=page_count_policy or PageCountPolicy(),
    )


def _image_source() -> object:
    return object()


class _RecordingSourceResolver:
    def __init__(self, content: ResolvedSectionContent) -> None:
        self.content = content
        self.manual_ids: list[str] = []
        self.manual_style_ids: list[str | None] = []
        self.generic_sources: list[object] = []

    def resolve_manual(
        self,
        manual: ManualReference,
        *,
        manual_style: ManualStyleReference | None = None,
    ) -> ResolvedSectionContent:
        self.manual_ids.append(manual.id.value)
        self.manual_style_ids.append(
            manual_style.id.value if manual_style is not None else None
        )
        return self.content

    def resolve(self, source: object) -> ResolvedSectionContent:
        self.generic_sources.append(source)
        return self.content


def _paginate(spec: PagedDocumentSpec, contents) -> object:
    return DocumentPaginator().paginate(
        spec,
        tuple(
            ResolvedDocumentSection(section, content)
            for section, content in zip(spec.sections, contents, strict=True)
        ),
    )


def _build_inventory_document(
    spec: PagedDocumentSpec,
    content: ResolvedSectionContent,
) -> object:
    return PagedDocumentBuilder(
        _RecordingSourceResolver(_content(0)),
        inventory_resolver=_RecordingInventoryResolver(content),
    ).build(BuildPagedDocumentRequest(spec))


class _RecordingInventoryResolver:
    def __init__(self, content: ResolvedSectionContent) -> None:
        self.content = content

    def resolve_inventory(
        self,
        section: SetInventorySection,
        *,
        current_set_id: str | None = None,
    ) -> ResolvedSectionContent:
        return self.content


def _content(
    count: int,
    *,
    size: ImageSize | None = None,
) -> ResolvedSectionContent:
    size = size or ImageSize(20, 20)
    return ResolvedSectionContent(
        tuple(
            ResolvedDocumentImage(_raster_image(size), label=f"image-{index}")
            for index in range(count)
        )
    )


def _inventory_content(count: int) -> ResolvedSectionContent:
    return _inventory_content_from_counts(tuple(1 for _ in range(count)))


def _inventory_content_from_counts(counts: tuple[int, ...]) -> ResolvedSectionContent:
    return ResolvedSectionContent(
        inventory_items=tuple(
            ResolvedInventoryItem(
                materialized_brick_id=f"brick-{index}",
                count=count,
                image=_raster_image(ImageSize(20, 20)),
            )
            for index, count in enumerate(counts, start=1)
        )
    )


def _open_raster(image: RasterImage):
    dependencies = import_pillow_image_composer_dependencies()
    return dependencies.image.open(io.BytesIO(image.image)).convert("RGBA")


def _dark_pixels(image) -> list[tuple[int, int]]:
    dark_pixels = []
    for y_px in range(image.height):
        for x_px in range(image.width):
            red, green, blue, alpha = image.getpixel((x_px, y_px))
            if alpha and red < 100 and green < 100 and blue < 100:
                dark_pixels.append((x_px, y_px))
    return dark_pixels


def _raster_image(size: ImageSize) -> RasterImage:
    dependencies = import_pillow_image_composer_dependencies()
    image = dependencies.image.new("RGB", (size.width_px, size.height_px), "white")
    output = io.BytesIO()
    image.save(output, format="PNG")
    return RasterImage(
        image=output.getvalue(),
        mime_type="image/png",
        pixel_size=size,
    )
