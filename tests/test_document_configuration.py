import tempfile
import textwrap
import unittest
from pathlib import Path

from bricklib.documents.configuration import DocumentConfigLoader
from bricklib.documents.layout import GridSectionLayout, ImageScalingMode
from bricklib.documents.model import BorderLineStyle, DocumentTextAnchor
from bricklib.documents.sources import ManualDocumentSource
from bricklib.ids.project import DocumentId
from bricklib.rendering.composition.model import SystemFont


class DocumentConfigLoaderTest(unittest.TestCase):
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
                          source:
                            type: manual
                            manual:
                              path: manuals/build.bams
                          layout:
                            type: grid
                            columns: 2
                            rows: 2
                            image_scaling:
                              mode: fit
                            require_aspect_match: true
                            tile_border:
                              width: {value: "0.5", unit: millimeters}
                              color: "#A0A0A0"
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
        self.assertIsInstance(section.source, ManualDocumentSource)
        self.assertEqual(section.source.manual.path, Path("manuals/build.bams"))
        self.assertIsInstance(section.layout, GridSectionLayout)
        self.assertEqual(section.layout.columns, 2)
        self.assertEqual(section.layout.rows, 2)
        self.assertEqual(section.layout.image_scaling.mode, ImageScalingMode.FIT)
        self.assertTrue(section.layout.require_aspect_match)
        self.assertEqual(section.layout.tile_border.style, BorderLineStyle.DASHED)
        self.assertEqual(str(section.layout.tile_border.width.value), "0.5")
        self.assertAlmostEqual(section.layout.tile_border.color.red, 160 / 255)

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
                          source:
                            type: empty
                          layout:
                            type: layered-page
                            text-layers:
                              - text: Cover
                                placement:
                                  anchor: top-center
                                  offset:
                                    x: {value: "0", unit: millimeters}
                                    y: {value: "40", unit: millimeters}
                                  box:
                                    width: {value: "100", unit: millimeters}
                                    height: {value: "12", unit: millimeters}
                                style:
                                  color: "#202020"
                                  font_size_pt: "24"
                                  font:
                                    type: system
                                    family: system-sans
                                    weight: bold
                          page_numbering:
                            enabled: true
                            text_style:
                              color: "#202020"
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
        text_layer = section.layout.text_layers[0]
        self.assertEqual(text_layer.placement.anchor, DocumentTextAnchor.TOP_CENTER)
        self.assertEqual(text_layer.style.font_size_pt, 24)
        self.assertIsInstance(text_layer.style.font, SystemFont)
        self.assertEqual(
            section.page_numbering.placement.anchor,
            DocumentTextAnchor.BOTTOM_CENTER,
        )
