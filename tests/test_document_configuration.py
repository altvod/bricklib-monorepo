import tempfile
import textwrap
import unittest
from pathlib import Path

from bricklib.documents.configuration import (
    DocumentConfigLoader,
    PageFormatConfigLoader,
)
from bricklib.documents.export_profiles import (
    DocumentExportProfileLoader,
    PdfConformance,
    PdfDocumentExportProfile,
)
from bricklib.documents.layout import (
    GridFillMode,
    GridHorizontalAlignment,
    GridSectionLayout,
    GridVerticalAlignment,
    ImageScalingMode,
)
from bricklib.documents.model import (
    BorderLineStyle,
    DocumentTextAnchor,
    DocumentTextHorizontalAlignment,
    DocumentTextVerticalAlignment,
    ImagesSection,
    LayeredPageSection,
)
from bricklib.documents.sources import ManualDocumentSource
from bricklib.ids.project import DocumentId, ManualId, PageFormatId
from bricklib.rendering.composition.model import SystemFont


class DocumentConfigLoaderTest(unittest.TestCase):
    def test_loads_pdf_export_profile_with_registered_output_intent(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            path = Path(temporary_directory) / "pdf-x1a.yaml"
            path.write_text(
                textwrap.dedent(
                    """
                    id: print-pdf
                    format: pdf
                    conformance: pdf-x-1a-2003
                    output-intent:
                      registered: FOGRA27
                    """
                ).strip()
                + "\n",
                encoding="utf-8",
            )

            profile = DocumentExportProfileLoader().load(path)

        self.assertIsInstance(profile, PdfDocumentExportProfile)
        self.assertEqual(profile.conformance, PdfConformance.PDF_X_1A_2003)
        self.assertEqual(profile.output_intent.registered, "FOGRA27")

    def test_pdf_output_intent_requires_exactly_one_source(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            path = Path(temporary_directory) / "pdf-x1a.yaml"
            path.write_text(
                textwrap.dedent(
                    """
                    id: print-pdf
                    format: pdf
                    conformance: pdf-x-1a-2003
                    output-intent:
                      registered: FOGRA27
                      icc-profile: resources/printer.icc
                    """
                ).strip()
                + "\n",
                encoding="utf-8",
            )

            with self.assertRaisesRegex(Exception, "exactly one"):
                DocumentExportProfileLoader().load(path)

    def test_loads_paged_document_configuration(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            path = Path(temporary_directory) / "document.yaml"
            path.write_text(
                textwrap.dedent(
                    """
                    id: instruction-book
                    spec:
                      page_setup:
                        trim_size:
                          width: {value: "210", unit: millimeters}
                          height: {value: "297", unit: millimeters}
                        resolution:
                          dpi: 300
                      page_count_policy:
                        multiple_of: 4
                      sections:
                        - name: build
                          type: images
                          source:
                            type: manual
                            manual:
                              id: build
                          layout:
                            type: grid
                            columns: 2
                            rows: 2
                            image_scaling:
                              mode: fit
                            require_aspect_match: true
                            fill_mode: sticky
                            alignment:
                              horizontal: center
                              vertical: bottom
                            tile_size:
                              width: {value: "80", unit: millimeters}
                              height: {value: "60", unit: millimeters}
                            tile_border:
                              width: {value: "0.5", unit: millimeters}
                              color: "#A0A0A0FF"
                              style: dashed
                    """
                ).strip()
                + "\n",
                encoding="utf-8",
            )

            config = DocumentConfigLoader().load(path)

        self.assertEqual(config.id, DocumentId("instruction-book"))
        self.assertEqual(config.spec.page_count_policy.multiple_of, 4)
        section = config.spec.sections[0]
        self.assertIsInstance(section, ImagesSection)
        self.assertIsInstance(section.source, ManualDocumentSource)
        self.assertEqual(section.source.manual.id, ManualId("build"))
        self.assertIsInstance(section.layout, GridSectionLayout)
        self.assertEqual(section.layout.columns, 2)
        self.assertEqual(section.layout.rows, 2)
        self.assertEqual(section.layout.image_scaling.mode, ImageScalingMode.FIT)
        self.assertTrue(section.layout.require_aspect_match)
        self.assertEqual(section.layout.fill_mode, GridFillMode.STICKY)
        self.assertEqual(
            section.layout.alignment.horizontal,
            GridHorizontalAlignment.CENTER,
        )
        self.assertEqual(
            section.layout.alignment.vertical,
            GridVerticalAlignment.BOTTOM,
        )
        self.assertEqual(str(section.layout.tile_size.width.value), "80")
        self.assertEqual(section.layout.tile_border.style, BorderLineStyle.DASHED)
        self.assertEqual(str(section.layout.tile_border.width.value), "0.5")
        self.assertAlmostEqual(section.layout.tile_border.color.red, 160 / 255)

    def test_loads_page_format_configuration(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            path = Path(temporary_directory) / "page-format.yaml"
            path.write_text(
                textwrap.dedent(
                    """
                    id: a5-landscape
                    description: A5 landscape.
                    page_size:
                      width: {value: "210", unit: millimeters}
                      height: {value: "148", unit: millimeters}
                    resolution:
                      dpi: 300
                    margins:
                      odd:
                        top: {value: "12", unit: millimeters}
                        right: {value: "10", unit: millimeters}
                        bottom: {value: "14", unit: millimeters}
                        left: {value: "16", unit: millimeters}
                      even:
                        top: {value: "12", unit: millimeters}
                        right: {value: "16", unit: millimeters}
                        bottom: {value: "14", unit: millimeters}
                        left: {value: "10", unit: millimeters}
                    """
                ).strip()
                + "\n",
                encoding="utf-8",
            )

            page_format = PageFormatConfigLoader().load(path)

        self.assertEqual(page_format.id, PageFormatId("a5-landscape"))
        self.assertEqual(page_format.resolution.dpi, 300)
        self.assertEqual(str(page_format.margins.for_page(1).left.value), "16")
        self.assertEqual(str(page_format.margins.for_page(2).left.value), "10")

    def test_loads_document_page_format_reference(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            path = Path(temporary_directory) / "document.yaml"
            path.write_text(
                textwrap.dedent(
                    """
                    id: instruction-book
                    spec:
                      page_format: a5-landscape
                      sections:
                        - type: images
                          source:
                            type: image-list
                            paths:
                              - placeholder.png
                          layout:
                            type: grid
                            columns: 1
                            rows: 1
                    """
                ).strip()
                + "\n",
                encoding="utf-8",
            )

            config = DocumentConfigLoader().load(path)

        self.assertEqual(config.spec.page_format_id, PageFormatId("a5-landscape"))
        self.assertIsNone(config.spec.page_setup)

    def test_loads_document_text_settings(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            path = Path(temporary_directory) / "document.yaml"
            path.write_text(
                textwrap.dedent(
                    """
                    id: cover-book
                    spec:
                      page_setup:
                        trim_size:
                          width: {value: "210", unit: millimeters}
                          height: {value: "297", unit: millimeters}
                        resolution:
                          dpi: 300
                      sections:
                        - name: cover
                          type: layered-page
                          layers:
                              - type: text
                                text: Cover
                                placement:
                                  anchor: top-center
                                  offset:
                                    x: {value: "0", unit: millimeters}
                                    y: {value: "40", unit: millimeters}
                                  box:
                                    width: {value: "100", unit: millimeters}
                                    height: {value: "12", unit: millimeters}
                                  text_alignment:
                                    horizontal: right
                                    vertical: bottom
                                style:
                                  color: "#202020FF"
                                  font_size_pt: "24"
                                  font:
                                    type: system
                                    family: system-sans
                                    weight: bold
                          page_numbering:
                            enabled: true
                            text_style:
                              color: "#202020FF"
                              font_size_pt: "9"
                            placement:
                              anchor: bottom-center
                              offset:
                                y: {value: "-8", unit: millimeters}
                    """
                ).strip()
                + "\n",
                encoding="utf-8",
            )

            config = DocumentConfigLoader().load(path)

        section = config.spec.sections[0]
        self.assertIsInstance(section, LayeredPageSection)
        text_layer = section.layers[0]
        self.assertEqual(text_layer.placement.anchor, DocumentTextAnchor.TOP_CENTER)
        self.assertEqual(
            text_layer.placement.text_alignment.horizontal,
            DocumentTextHorizontalAlignment.RIGHT,
        )
        self.assertEqual(
            text_layer.placement.text_alignment.vertical,
            DocumentTextVerticalAlignment.BOTTOM,
        )
        self.assertEqual(text_layer.style.font_size_pt, 24)
        self.assertIsInstance(text_layer.style.font, SystemFont)
        self.assertEqual(
            section.page_numbering.placement.anchor,
            DocumentTextAnchor.BOTTOM_CENTER,
        )

    def test_loads_nested_set_document_sections(self) -> None:
        path = (
            Path(__file__).parent.parent
            / "projects"
            / "at-sets"
            / "project"
            / "sets"
            / "set-001-house"
            / "documents"
            / "simple-house.yaml"
        )

        config = DocumentConfigLoader().load(path)

        self.assertEqual(len(config.spec.sections), 2)
        self.assertEqual(config.spec.sections[0].name, "cover")
        self.assertIsInstance(config.spec.sections[0], LayeredPageSection)
        self.assertEqual(config.spec.sections[1].name, "build")
        self.assertIsInstance(config.spec.sections[1], ImagesSection)
