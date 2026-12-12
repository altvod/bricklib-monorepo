import tempfile
import unittest
from pathlib import Path

from bricklib_manuals.compilation.filesystem import FileSystemCompiledManualStore
from bricklib_manuals.compilation.model import (
    COMPILED_MANUAL_SCHEMA_VERSION,
    DEFAULT_MANUAL_MANIFEST_FILENAME,
    CompiledManualBuildInfo,
    CompiledManualManifest,
    CompiledManualStep,
    CompiledStepImageMetadata,
    CompiledStepImageRef,
    StepOutputKind,
)
from bricklib_manuals.compilation.serialization import (
    dump_manifest_yaml,
    load_manifest_yaml,
)
from bricklib_manuals.compilation.store import (
    BeginCompiledManualWriteRequest,
    CompiledManualStore,
    CompiledManualWriteSession,
    LoadCompiledManualManifestRequest,
    LoadCompiledStepImageRequest,
    WriteCompiledManualStepRequest,
)
from bricklib_rendering.composition.model import RasterImage
from bricklib_rendering.output import ImageSize, OutputResolution


class CompiledManualModelTest(unittest.TestCase):
    def test_manifest_constants_describe_current_bundle_format(self) -> None:
        self.assertEqual(COMPILED_MANUAL_SCHEMA_VERSION, 3)
        self.assertEqual(DEFAULT_MANUAL_MANIFEST_FILENAME, "manual-manifest.yaml")

    def test_image_metadata_can_be_copied_from_raster_image(self) -> None:
        image = RasterImage(
            image=b"png",
            mime_type="image/png",
            pixel_size=ImageSize(100, 80),
            resolution=OutputResolution(300),
        )

        self.assertEqual(
            CompiledStepImageMetadata.from_raster_image(image),
            CompiledStepImageMetadata(
                mime_type="image/png",
                pixel_size=ImageSize(100, 80),
                resolution=OutputResolution(300),
            ),
        )

    def test_manifest_freezes_steps_and_validates_indexes(self) -> None:
        image_ref = CompiledStepImageRef(
            path="images/0001-step.png",
            metadata=CompiledStepImageMetadata("image/png", ImageSize(100, 80)),
        )
        step = CompiledManualStep(
            index=1,
            name="step-1",
            output_kind=StepOutputKind.SUBASSEMBLY,
            visible=True,
            image=image_ref,
            tags=("full_page",),
        )
        manifest = CompiledManualManifest(
            steps=[step],
            build_info=CompiledManualBuildInfo(source_name="manual.bams"),
        )

        self.assertEqual(manifest.steps, (step,))
        self.assertEqual(manifest.steps[0].tags, ("full_page",))
        self.assertEqual(manifest.build_info.source_name, "manual.bams")

        with self.assertRaises(ValueError):
            CompiledManualStep(
                index=0,
                name="step-1",
                output_kind=StepOutputKind.BUFFER,
                visible=True,
            )
        with self.assertRaises(ValueError):
            CompiledManualStep(
                index=1,
                name="",
                output_kind=StepOutputKind.BUFFER,
                visible=True,
            )
        with self.assertRaises(ValueError):
            CompiledManualManifest(steps=(step, step))

    def test_no_output_steps_do_not_reference_images(self) -> None:
        with self.assertRaises(ValueError):
            CompiledManualStep(
                index=1,
                name="hidden",
                output_kind=StepOutputKind.NO_OUTPUT,
                visible=False,
                image=CompiledStepImageRef(
                    path="images/hidden.png",
                    metadata=CompiledStepImageMetadata(
                        "image/png",
                        ImageSize(100, 80),
                    ),
                ),
            )

    def test_manifest_serializes_to_expected_yaml_shape(self) -> None:
        manifest = CompiledManualManifest(
            build_info=CompiledManualBuildInfo(source_name="example/manual.bams"),
            steps=(
                CompiledManualStep(
                    index=1,
                    name="step_1",
                    output_kind=StepOutputKind.SUBASSEMBLY,
                    visible=True,
                    tags=("full_page", "important"),
                    image=CompiledStepImageRef(
                        path="images/0001-step_1.png",
                        metadata=CompiledStepImageMetadata(
                            "image/png",
                            ImageSize(1200, 900),
                        ),
                    ),
                ),
                CompiledManualStep(
                    index=2,
                    name="hidden",
                    output_kind=StepOutputKind.NO_OUTPUT,
                    visible=False,
                ),
            ),
        )

        source = dump_manifest_yaml(manifest)

        self.assertIn("schema_version: 3", source)
        self.assertIn("source_name: example/manual.bams", source)
        self.assertIn("output_kind: subassembly", source)
        self.assertIn("tags:", source)
        self.assertIn("- full_page", source)
        self.assertIn("path: images/0001-step_1.png", source)
        self.assertIn("image: null", source)
        self.assertEqual(load_manifest_yaml(source), manifest)

        self.assertEqual(
            load_manifest_yaml(
                """
schema_version: 2
build_info: {}
steps:
  - index: 1
    name: first
    output_kind: subassembly
    visible: true
    image: null
"""
            )
            .steps[0]
            .tags,
            (),
        )

        with self.assertRaises(ValueError):
            WriteCompiledManualStepRequest(
                index=1,
                step_name="hidden",
                output_kind=StepOutputKind.NO_OUTPUT,
                visible=False,
                image=RasterImage(
                    image=b"png",
                    mime_type="image/png",
                    pixel_size=ImageSize(100, 80),
                ),
            )

    def test_old_subassembly_output_kinds_are_rejected(self) -> None:
        with self.assertRaises(ValueError):
            load_manifest_yaml(
                """
schema_version: 1
build_info: {}
steps:
  - index: 1
    name: first
    output_kind: assembly-part
    visible: true
    image: null
  - index: 2
    name: repeated
    output_kind: assembly-part-repetition
    visible: true
    image: null
"""
            )


class CompiledManualStoreTest(unittest.TestCase):
    def test_store_bases_are_abstract(self) -> None:
        for base_type in (CompiledManualStore, CompiledManualWriteSession):
            with self.subTest(base_type=base_type.__name__):
                with self.assertRaises(TypeError):
                    base_type()

    def test_store_request_dtos_preserve_streaming_step_image_granularity(
        self,
    ) -> None:
        image = RasterImage(
            image=b"png",
            mime_type="image/png",
            pixel_size=ImageSize(100, 80),
        )
        write_request = WriteCompiledManualStepRequest(
            index=1,
            step_name="step-1",
            output_kind=StepOutputKind.SUBASSEMBLY,
            visible=True,
            image=image,
            tags=("important",),
        )
        image_ref = CompiledStepImageRef(
            path="images/0001-step-1.png",
            metadata=CompiledStepImageMetadata.from_raster_image(image),
        )

        self.assertEqual(BeginCompiledManualWriteRequest().build_info.source_name, None)
        self.assertEqual(write_request.image, image)
        self.assertEqual(write_request.tags, ("important",))
        self.assertIsInstance(
            LoadCompiledManualManifestRequest(),
            LoadCompiledManualManifestRequest,
        )
        self.assertEqual(LoadCompiledStepImageRequest(image_ref).image, image_ref)

    def test_filesystem_store_writes_manifest_and_step_images(self) -> None:
        image = RasterImage(
            image=b"png-bytes",
            mime_type="image/png",
            pixel_size=ImageSize(100, 80),
            resolution=OutputResolution(300),
        )
        with tempfile.TemporaryDirectory() as directory:
            store = FileSystemCompiledManualStore(Path(directory))
            session = store.begin_write(
                BeginCompiledManualWriteRequest(
                    CompiledManualBuildInfo(source_name="manual.bams")
                )
            )

            image_step = session.write_step(
                WriteCompiledManualStepRequest(
                    index=1,
                    step_name="step 1",
                    output_kind=StepOutputKind.SUBASSEMBLY,
                    visible=True,
                    image=image,
                    tags=("full_page",),
                )
            )
            hidden_step = session.write_step(
                WriteCompiledManualStepRequest(
                    index=2,
                    step_name="hidden",
                    output_kind=StepOutputKind.NO_OUTPUT,
                    visible=False,
                )
            )
            manifest = session.finish()

            self.assertEqual(image_step.image.path, "images/0001-step-1.png")
            self.assertEqual(image_step.tags, ("full_page",))
            self.assertIsNone(hidden_step.image)
            self.assertEqual(manifest.steps, (image_step, hidden_step))
            self.assertTrue(
                (Path(directory) / DEFAULT_MANUAL_MANIFEST_FILENAME).exists()
            )
            self.assertEqual(
                (Path(directory) / "images" / "0001-step-1.png").read_bytes(),
                b"png-bytes",
            )
            self.assertEqual(
                store.load_manifest(LoadCompiledManualManifestRequest()),
                manifest,
            )
            self.assertEqual(
                store.load_step_image(LoadCompiledStepImageRequest(image_step.image)),
                image,
            )

    def test_filesystem_write_session_abort_removes_written_images(self) -> None:
        image = RasterImage(
            image=b"png-bytes",
            mime_type="image/png",
            pixel_size=ImageSize(100, 80),
        )
        with tempfile.TemporaryDirectory() as directory:
            store = FileSystemCompiledManualStore(Path(directory))
            session = store.begin_write(BeginCompiledManualWriteRequest())
            session.write_step(
                WriteCompiledManualStepRequest(
                    index=1,
                    step_name="step 1",
                    output_kind=StepOutputKind.SUBASSEMBLY,
                    visible=True,
                    image=image,
                )
            )

            session.abort()

            self.assertFalse((Path(directory) / "images" / "0001-step-1.png").exists())


if __name__ == "__main__":
    unittest.main()
