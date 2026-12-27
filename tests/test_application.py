import dataclasses
import decimal
import struct
import tempfile
import unittest
import zlib
from pathlib import Path

from bricklib_application.app import (
    BricklibApplication,
    EvaluateFormulaSpec,
    RenderDocumentDraftImagesSpec,
    _ApplicationInventoryContentResolver,
    _ApplicationManualCompilerService,
    _ProjectManualFreshnessChecker,
)
from bricklib_application.manual import resize_step_output_render_config
from bricklib_application.manuals import (
    CompileManualSpec,
    ManualStepPreviewOutputSpec,
    RenderManualStepPreviewsSpec,
    ValidateManualSpec,
)
from bricklib_application.rendering import (
    ApplicationRenderOptions,
    BrickGeometryPortPreviewMatch,
    MaterializedBrickConnectionReference,
    RenderAllSpec,
    RenderBrickGeometryPortPreviewSpec,
    RenderBrickGeometrySpec,
    RenderBrickSpec,
    RenderConnectionSpec,
    RenderEnactmentSpec,
)
from bricklib_core.colors.model import RgbaColor, RgbColor
from bricklib_core.formula.formula import Formula
from bricklib_core.ids.asset_library import (
    BrickConnectionName,
    MaterializedBrickId,
    ScenePresetId,
)
from bricklib_core.ids.project import BrickSetId, DocumentId, ManualId, ManualStyleId
from bricklib_documents.model import SetInventoryRendering, SetInventorySection
from bricklib_documents.sources import ManualReference, ManualStyleReference
from bricklib_expressions.evaluation.quantity import Unit
from bricklib_manuals.compilation.filesystem import FileSystemCompiledManualStore
from bricklib_manuals.compilation.model import CompiledManualDependencyInfo
from bricklib_manuals.compilation.store import LoadCompiledManualManifestRequest
from bricklib_manuals.rendering.config import FramedTilesBufferPresentationConfig
from bricklib_rendering.framing import FitCameraFraming, FrameVisibleObjects
from bricklib_rendering.output import ImageSize, PixelPadding, PixelRenderOutput
from bricklib_rendering.renderer import Renderer
from bricklib_rendering.result import RenderResult
from bricklib_rendering.scene import RenderRequest
from bricklib_rendering_pyrender.matrix import transformation_to_matrix
from bricklib_workspace.manual.interpreter.brick_references import (
    ManualBrickReferenceMode,
)
from bricklib_workspace.project.project_loader import ProjectLoader


class BricklibApplicationTest(unittest.TestCase):
    def setUp(self) -> None:
        self.project_path = (
            Path(__file__).resolve().parents[1] / "examples/basic" / "project"
        )
        self.registry = ProjectLoader().load_project(str(self.project_path))
        self.renderer = FakeRenderer()
        self.app = BricklibApplication(
            self.project_path,
            self.registry,
            renderer_factory=lambda _project_dir, _registry: self.renderer,
        )
        self.options = ApplicationRenderOptions(
            scene_preset_id=ScenePresetId("default-trimetric"),
            output=PixelRenderOutput(ImageSize(64, 48)),
            framing=FitCameraFraming(FrameVisibleObjects(), margin_ratio=0.1),
            background=RgbaColor(1.0, 1.0, 1.0),
        )

    def test_renderer_follows_draft_registry_and_restored_materials(self):
        seen = []

        def factory(_project_dir, registry):
            seen.append(registry)
            return FakeRenderer()

        app = BricklibApplication(
            self.project_path, self.registry, renderer_factory=factory
        )
        original = app._renderer_instance()
        self.assertIs(app._renderer_instance(), original)
        draft = dataclasses.replace(self.registry)
        app.registry = draft
        preview = app._renderer_instance()
        self.assertIsNot(preview, original)
        app.registry = self.registry
        self.assertIsNot(app._renderer_instance(), preview)
        self.assertIs(seen[1], draft)
        self.assertIs(seen[2], self.registry)

    def test_validate_project_resolves_registered_data(self) -> None:
        result = self.app.validate_project()

        self.assertEqual(result.materialized_bricks, 3)
        self.assertEqual(result.scene_presets, 2)
        self.assertEqual(result.transform_templates, 3)
        self.assertEqual(result.manual_styles, 1)
        self.assertEqual(result.manual_animation_styles, 1)
        self.assertEqual(result.page_formats, 1)
        self.assertEqual(result.video_export_profiles, 1)
        self.assertEqual(result.connection_ports, 2)
        self.assertEqual(result.manuals, 1)
        self.assertEqual(result.videos, 2)
        self.assertEqual(result.sets, 1)

    def test_project_loader_stores_project_asset_paths_as_project_relative(
        self,
    ) -> None:
        registry = ProjectLoader().load_project("projects/at-sets/project")
        top_manual = next(
            manual
            for manual in registry.manuals
            if manual.id.value == "window-floor-connector-demo"
        )
        brick_set = next(set_ for set_ in registry.sets if set_.id.value == "set-001")
        set_manual = next(
            manual
            for manual in brick_set.manuals
            if manual.id.value == "set-001-simple-house"
        )

        self.assertEqual(registry.root_path, Path("."))
        self.assertEqual(
            top_manual.path,
            Path("manuals/window-floor-connector-demo.bams"),
        )
        self.assertEqual(brick_set.root_path, Path("sets/set-001-house"))
        self.assertEqual(
            set_manual.path,
            Path("sets/set-001-house/manuals/simple-house.bams"),
        )

    def test_document_draft_render_with_relative_project_dir_resolves_manual_paths(
        self,
    ) -> None:
        project_path = Path("projects/at-sets/project")
        registry = ProjectLoader().load_project(project_path)
        renderer = FakeRenderer()
        app = BricklibApplication(
            project_path,
            registry,
            renderer_factory=lambda _project_dir, _registry: renderer,
        )
        content = (
            project_path / "documents" / "window-floor-connector-demo.yaml"
        ).read_text(encoding="utf-8")

        with tempfile.TemporaryDirectory() as temp_dir:
            result = app.render_document_draft_images(
                RenderDocumentDraftImagesSpec(
                    document_id=DocumentId("window-floor-connector-demo"),
                    content=content,
                    compiled_manuals_base_dir=Path(temp_dir),
                )
            )

        self.assertEqual(result.document_id, DocumentId("window-floor-connector-demo"))
        self.assertGreater(len(result.pages), 0)
        self.assertGreater(len(renderer.requests), 0)

    def test_evaluate_formula_resolves_project_variables(self) -> None:
        result = self.app.evaluate_formula(EvaluateFormulaSpec(Formula("[block_size]")))

        self.assertEqual(result.value, decimal.Decimal("20"))
        self.assertEqual(result.unit, Unit.MILLIMETERS)

    def test_validate_manual_syntax_only_parses_bams_script(self) -> None:
        result = self.app.validate_manual(
            ValidateManualSpec(
                manual_id=ManualId("three-block-line"),
                syntax_only=True,
            )
        )

        self.assertTrue(result.syntax_only)
        self.assertEqual(result.step_count, 11)
        self.assertIsNone(result.visible_output_count)

    def test_validate_manual_executes_bams_script_without_rendering(self) -> None:
        result = self.app.validate_manual(
            ValidateManualSpec(manual_id=ManualId("three-block-line"))
        )

        self.assertFalse(result.syntax_only)
        self.assertEqual(result.step_count, 11)
        self.assertEqual(result.visible_output_count, 11)
        self.assertEqual(self.renderer.requests, [])

    def test_validate_set_executes_alias_based_manuals(self) -> None:
        result = self.app.validate_set(BrickSetId("set-001"))

        self.assertIsNotNone(result)
        self.assertEqual(result.step_count, 10)

    def test_prepared_manual_renders_only_requested_steps(self):
        content = (self.project_path / "manuals/three-block-line.bams").read_text()
        with tempfile.TemporaryDirectory() as directory:
            prepared = Path(directory) / "prepared.zip"
            app = BricklibApplication(
                self.project_path,
                self.registry,
                renderer_factory=lambda *_: self.fail("graphics during preparation"),
            )
            app.prepare_manual_steps(content, prepared)
            for width in (160, 320):
                self.renderer.requests.clear()
                result = self.app.render_manual_step_previews(
                    RenderManualStepPreviewsSpec(
                        content="invalid BAMS cannot be replayed",
                        outputs=(
                            ManualStepPreviewOutputSpec(2, Path(directory) / "out.png"),
                        ),
                        output_size=ImageSize(width, 90),
                    ),
                    prepared=prepared,
                )
                self.assertEqual(len(self.renderer.requests), 1)
                self.assertEqual(result.steps[0].step_name, "first_connection_finished")
                self.assertEqual(result.steps[0].pixel_size, ImageSize(width, 90))

    def test_render_manual_step_previews_writes_unsaved_step_images(self) -> None:
        content = (self.project_path / "manuals" / "three-block-line.bams").read_text(
            encoding="utf-8"
        )
        with tempfile.TemporaryDirectory() as temp_dir:
            output_file = Path(temp_dir) / "step.png"
            second_output_file = Path(temp_dir) / "second-step.png"

            result = self.app.render_manual_step_previews(
                RenderManualStepPreviewsSpec(
                    content=content,
                    outputs=(
                        ManualStepPreviewOutputSpec(
                            step_index=0,
                            output_file=output_file,
                        ),
                        ManualStepPreviewOutputSpec(
                            step_index=1,
                            output_file=second_output_file,
                        ),
                    ),
                    output_size=ImageSize(160, 90),
                )
            )

            self.assertEqual(
                [step.step_name for step in result.steps],
                ["first_connection_parts", "first_connection"],
            )
            self.assertEqual(
                [step.output_file for step in result.steps],
                [output_file, second_output_file],
            )
            self.assertEqual(
                [step.mime_type for step in result.steps],
                ["image/png"] * 2,
            )
            self.assertEqual(
                [step.pixel_size for step in result.steps],
                [ImageSize(160, 90)] * 2,
            )
            self.assertTrue(output_file.exists())
            self.assertTrue(second_output_file.exists())
            self.assertGreater(len(output_file.read_bytes()), 0)
            self.assertGreater(len(second_output_file.read_bytes()), 0)
            self.assertGreater(len(self.renderer.requests), 0)

    def test_resized_manual_preview_config_preserves_complex_settings(self) -> None:
        runtime_config = self.app.build_manual_runtime_config()
        preview_output = PixelRenderOutput(ImageSize(160, 90))
        defaulted = resize_step_output_render_config(
            runtime_config.render_config,
            preview_output,
        )

        self.assertEqual(defaulted.buffer.tile_output, preview_output)
        self.assertEqual(defaulted.subassembly_repetition.tile_output, preview_output)

        complex_config = dataclasses.replace(
            runtime_config.render_config.complex,
            base_margin_ratio=0.5,
        )
        explicit_buffer_tile_output = PixelRenderOutput(ImageSize(40, 40))
        explicit_complex_buffer_tile_output = PixelRenderOutput(ImageSize(48, 48))
        explicit_complex_repetition_tile_output = PixelRenderOutput(ImageSize(32, 32))
        complex_buffer = runtime_config.render_config.complex_buffer
        complex_repetition = runtime_config.render_config.complex_subassembly_repetition
        self.assertIsNotNone(complex_buffer)
        self.assertIsNotNone(complex_repetition)
        render_config = dataclasses.replace(
            runtime_config.render_config,
            complex=complex_config,
            buffer=dataclasses.replace(
                runtime_config.render_config.buffer,
                tile_output=explicit_buffer_tile_output,
            ),
            complex_buffer=dataclasses.replace(
                complex_buffer,
                tile_output=explicit_complex_buffer_tile_output,
                presentation=FramedTilesBufferPresentationConfig(),
            ),
            complex_subassembly_repetition=dataclasses.replace(
                complex_repetition,
                tile_output=explicit_complex_repetition_tile_output,
            ),
        )

        resized = resize_step_output_render_config(
            render_config,
            preview_output,
        )

        self.assertIs(resized.complex, complex_config)
        self.assertEqual(resized.complex.base_margin_ratio, 0.5)
        self.assertEqual(resized.buffer.tile_output, explicit_buffer_tile_output)
        self.assertIsNotNone(resized.complex_buffer)
        self.assertEqual(
            resized.complex_buffer.tile_output,
            explicit_complex_buffer_tile_output,
        )
        self.assertIsNone(resized.complex_buffer.presentation.collage_output)
        self.assertIsNotNone(resized.complex_subassembly_repetition)
        self.assertEqual(
            resized.complex_subassembly_repetition.tile_output,
            explicit_complex_repetition_tile_output,
        )
        self.assertEqual(
            resized.complex_subassembly_repetition.collage_output,
            preview_output,
        )

    def test_compile_manual_manifest_records_project_dependency_hashes(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            self.app.compile_manual(
                CompileManualSpec(
                    manual_id=ManualId("set-001-three-block-line"),
                    output_dir=Path(temp_dir),
                    brick_reference_mode=ManualBrickReferenceMode.SET,
                    current_set_id=BrickSetId("set-001"),
                )
            )
            manifest = FileSystemCompiledManualStore(Path(temp_dir)).load_manifest(
                LoadCompiledManualManifestRequest()
            )

        dependencies = {
            (dependency.type, dependency.id): dependency.hash
            for dependency in manifest.build_info.dependencies
        }

        self.assertEqual(manifest.build_info.source.path, _SET_MANUAL_PATH.as_posix())
        for dependency_key in (
            ("manual-style", "default-manual"),
            ("brick-set", "set-001"),
            ("materialized-brick", "example.brick-01-default"),
            ("materialized-brick", "example.brick-02-default"),
            ("materialized-brick", "example.brick-03-two-color"),
            ("brick-geometry", "example.brick-01"),
            ("brick-geometry", "example.brick-02"),
            ("brick-geometry", "example.brick-03"),
            ("brick-model-file", "example.bricks/block.3mf"),
            ("brick-model-file", "example.bricks/connector.3mf"),
            ("brick-model-file", "example.bricks/sliced_block.3mf"),
            ("material", "example.example-material"),
            ("material", "example.example-accent-material"),
            ("connection-port", "example.block-socket"),
            ("connection-port", "example.connector-half"),
            ("connection-primitive", "example.keyed-star-8"),
            ("scene-preset", "example.default-trimetric"),
            ("scene-preset", "example.default-trimetric-flat"),
            ("camera-preset", "example.default-trimetric"),
            ("lighting-preset", "example.default-studio"),
            ("variable-definition", "example.block_size"),
        ):
            with self.subTest(dependency_key=dependency_key):
                self.assertRegex(dependencies[dependency_key], r"^[0-9a-f]{64}$")

    def test_project_manual_freshness_checker_compares_dependencies(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            self.app.compile_manual(
                CompileManualSpec(
                    manual_id=ManualId("set-001-three-block-line"),
                    output_dir=Path(temp_dir),
                    brick_reference_mode=ManualBrickReferenceMode.SET,
                    current_set_id=BrickSetId("set-001"),
                )
            )
            manifest = FileSystemCompiledManualStore(Path(temp_dir)).load_manifest(
                LoadCompiledManualManifestRequest()
            )

        checker = _ProjectManualFreshnessChecker(self.app, BrickSetId("set-001"))
        reference = ManualReference(ManualId("set-001-three-block-line"))
        dependency = manifest.build_info.dependencies[0]
        stale_manifest = dataclasses.replace(
            manifest,
            build_info=dataclasses.replace(
                manifest.build_info,
                dependencies=(
                    CompiledManualDependencyInfo(
                        type=dependency.type,
                        id=dependency.id,
                        hash="0" * 64,
                    ),
                    *manifest.build_info.dependencies[1:],
                ),
            ),
        )

        self.assertTrue(checker.is_fresh(reference, manifest))
        self.assertFalse(checker.is_fresh(reference, stale_manifest))
        from bricklib_application.engines import operation
        from bricklib_rendering.engines import configure

        document = operation(self.app, "document")
        nested = _ProjectManualFreshnessChecker(document, BrickSetId("set-001"))
        self.assertTrue(nested.is_fresh(reference, manifest))
        document.registry.render_operation["renderer"] = configure("cycles").payload()
        self.assertFalse(nested.is_fresh(reference, manifest))

    def test_document_manual_compiler_service_passes_manual_style(self) -> None:
        app = _RecordingCompileManualApplication()
        service = _ApplicationManualCompilerService(app)

        service.compile_manual(
            ManualReference("build"),
            Path("out"),
            manual_style=ManualStyleReference("default-manual"),
        )

        self.assertEqual(app.spec.manual_id, ManualId("build"))
        self.assertEqual(app.spec.output_dir, Path("out"))
        self.assertEqual(app.spec.manual_style_id, ManualStyleId("default-manual"))

    def test_render_brick_writes_renderer_result(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            output_file = Path(temp_dir) / "brick.png"

            result = self.app.render_brick(
                RenderBrickSpec(
                    materialized_brick_id=MaterializedBrickId("brick-01-default"),
                    output_file=output_file,
                    options=self.options,
                )
            )

        self.assertEqual(result.pixel_size.width_px, 64)
        self.assertEqual(self.renderer.requests[0].scene.objects[0].id, "brick")

    def test_render_brick_accepts_library_qualified_reference(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            self.app.render_brick(
                RenderBrickSpec(
                    materialized_brick_id="example.brick-01-default",
                    output_file=Path(temp_dir) / "brick.png",
                    options=self.options,
                )
            )

        self.assertEqual(self.renderer.requests[0].scene.objects[0].id, "brick")

    def test_render_brick_geometry_uses_preview_material(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            result = self.app.render_brick_geometry(
                RenderBrickGeometrySpec(
                    library_id="example",
                    brick_geometry_id="brick-01",
                    preview_color=RgbColor(225 / 255, 159 / 255, 90 / 255),
                    output_file=Path(temp_dir) / "brick-geometry.png",
                    options=self.options,
                )
            )

        render_object = self.renderer.requests[0].scene.objects[0]
        self.assertEqual(result.pixel_size.width_px, 64)
        self.assertEqual(render_object.id, "brick")
        self.assertEqual(
            render_object.model.filename,
            "../asset-library/bricks/block.3mf",
        )
        self.assertNotIn(
            render_object.materialization.material_id,
            {material.id for material in self.app.registry.asset_library.materials},
        )

    def test_render_connection_places_base_and_moving_bricks(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            self.app.render_connection(
                RenderConnectionSpec(
                    base=self._reference("brick-01-default", "right"),
                    moving=self._reference("brick-02-default", "top"),
                    output_file=Path(temp_dir) / "connection.png",
                    options=self.options,
                )
            )

        self.assertEqual(
            [
                render_object.id
                for render_object in self.renderer.requests[0].scene.objects
            ],
            ["base", "moving"],
        )

    def test_render_enactment_renders_requested_step(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            self.app.render_enactment(
                RenderEnactmentSpec(
                    base=self._reference("brick-01-default", "right"),
                    moving=self._reference("brick-02-default", "top"),
                    step_index=0,
                    output_file=Path(temp_dir) / "enactment.png",
                    options=self.options,
                )
            )

        self.assertEqual(len(self.renderer.requests[0].scene.objects), 2)

    def test_render_enactment_places_symmetric_connector_ports_above_top_socket(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            for connection_name in ("bottom", "top"):
                self.app.render_enactment(
                    RenderEnactmentSpec(
                        base=self._reference("brick-03-two-color", "top"),
                        moving=self._reference("brick-02-default", connection_name),
                        step_index=0,
                        output_file=Path(temp_dir) / f"{connection_name}.png",
                        options=self.options,
                    )
                )

        moving_translations = [
            self._moving_translation(request.scene.objects)
            for request in self.renderer.requests
        ]
        rounded_translations = [
            (round(x, 6), round(y, 6), round(z, 6)) for x, y, z in moving_translations
        ]
        self.assertEqual(
            rounded_translations,
            [(0.0, 0.0, 30.0), (0.0, 0.0, 30.0)],
        )

    def test_brick_geometry_port_preview_can_show_last_enactment_step(self) -> None:
        match = BrickGeometryPortPreviewMatch(
            target_connection_name=BrickConnectionName("top"),
            matching_brick_geometry_id="brick-02",
            matching_connection_name=BrickConnectionName("top"),
        )
        with tempfile.TemporaryDirectory() as temp_dir:
            self.app.render_brick_geometry_port_preview(
                RenderBrickGeometryPortPreviewSpec(
                    library_id="example",
                    brick_geometry_id="brick-01",
                    preview_color=RgbColor(0.8, 0.5, 0.2),
                    matching_preview_color=RgbColor(0.2, 0.5, 0.8),
                    main_opacity=0.5,
                    matching_opacity=1.0,
                    matches=(match,),
                    output_file=Path(temp_dir) / "connected.png",
                    options=self.options,
                )
            )
            self.app.render_brick_geometry_port_preview(
                RenderBrickGeometryPortPreviewSpec(
                    library_id="example",
                    brick_geometry_id="brick-01",
                    preview_color=RgbColor(0.8, 0.5, 0.2),
                    matching_preview_color=RgbColor(0.2, 0.5, 0.8),
                    main_opacity=0.5,
                    matching_opacity=1.0,
                    matches=(match,),
                    output_file=Path(temp_dir) / "enacted.png",
                    options=self.options,
                    enact=True,
                )
            )

        connected_translation = self._object_translation(
            self.renderer.requests[0].scene.objects,
            "match-0",
        )
        enacted_translation = self._object_translation(
            self.renderer.requests[1].scene.objects,
            "match-0",
        )
        self.assertNotEqual(connected_translation, enacted_translation)

    def test_render_all_renders_each_materialized_brick(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            results = self.app.render_all(
                RenderAllSpec(
                    output_dir=Path(temp_dir),
                    options=self.options,
                )
            )

        self.assertEqual(len(results), 3)
        self.assertEqual(len(self.renderer.requests), 3)

    def test_inventory_preview_rendering_defaults_to_fit_framing(self) -> None:
        resolver = _ApplicationInventoryContentResolver(self.app)

        options = resolver._preview_render_options(SetInventorySection())

        self.assertIsInstance(options.framing, FitCameraFraming)
        self.assertIsInstance(options.framing.target, FrameVisibleObjects)
        self.assertEqual(options.framing.margin_ratio, 0.08)
        self.assertEqual(options.output.resolve().pixel_padding, PixelPadding.zero())

    def test_inventory_preview_cache_path_includes_rendering_settings(self) -> None:
        resolver = _ApplicationInventoryContentResolver(self.app)
        default_options = resolver._preview_render_options(SetInventorySection())
        wide_options = resolver._preview_render_options(
            SetInventorySection(
                rendering=SetInventoryRendering(
                    output=PixelRenderOutput(ImageSize(320, 256))
                )
            )
        )

        self.assertNotEqual(
            resolver._preview_output_file("brick-01-default", default_options),
            resolver._preview_output_file("brick-01-default", wide_options),
        )

    def test_inventory_preview_cache_path_uses_unified_default_root(self) -> None:
        resolver = _ApplicationInventoryContentResolver(self.app)
        options = resolver._preview_render_options(SetInventorySection())

        output_file = resolver._preview_output_file("brick-01-default", options)

        self.assertEqual(
            output_file.parent,
            Path.home()
            / ".bricklib"
            / "cache"
            / "projects"
            / "example-project"
            / "documents"
            / "inventory-previews",
        )

    def test_inventory_preview_cache_path_uses_app_cache_root(self) -> None:
        app = BricklibApplication(
            self.project_path,
            self.registry,
            renderer_factory=lambda _project_dir, _registry: self.renderer,
            cache_root_dir=Path("cache-root"),
        )
        resolver = _ApplicationInventoryContentResolver(app)
        options = resolver._preview_render_options(SetInventorySection())

        output_file = resolver._preview_output_file("brick-01-default", options)

        self.assertEqual(
            output_file.parent,
            Path("cache-root")
            / "projects"
            / "example-project"
            / "documents"
            / "inventory-previews",
        )

    def _reference(
        self,
        materialized_brick_id: str,
        connection_name: str,
    ) -> MaterializedBrickConnectionReference:
        return MaterializedBrickConnectionReference(
            MaterializedBrickId(materialized_brick_id),
            BrickConnectionName(connection_name),
        )

    def _moving_translation(self, render_objects) -> tuple[float, float, float]:
        return self._object_translation(render_objects, "moving")

    def _object_translation(
        self,
        render_objects,
        object_id: str,
    ) -> tuple[float, float, float]:
        for render_object in render_objects:
            if render_object.id == object_id:
                matrix = transformation_to_matrix(render_object.transform)
                return matrix[0][3], matrix[1][3], matrix[2][3]

        raise AssertionError(f"Rendered scene has no {object_id!r} object")


class FakeRenderer(Renderer):
    """
    Test renderer that records requests and returns deterministic PNG-like bytes.
    """

    def __init__(self) -> None:
        self.requests: list[RenderRequest] = []

    def render(self, request: RenderRequest) -> RenderResult:
        """
        Record the render request and return minimal image metadata.
        """
        self.requests.append(request)
        resolved_output = request.output.resolve()
        return RenderResult(
            image=_make_png_bytes(
                resolved_output.pixel_size.width_px,
                resolved_output.pixel_size.height_px,
            ),
            mime_type="image/png",
            pixel_size=resolved_output.pixel_size,
            physical_size=resolved_output.physical_size,
            resolution=resolved_output.resolution,
        )


class _RecordingCompileManualApplication:
    def __init__(self) -> None:
        self.spec: CompileManualSpec | None = None

    def compile_manual(self, spec: CompileManualSpec):
        self.spec = spec


_SET_MANUAL_PATH = Path("sets/set-001-basic-bricks/manuals/three-block-line.bams")


def _make_png_bytes(width: int, height: int) -> bytes:
    def chunk(kind: bytes, data: bytes) -> bytes:
        return (
            struct.pack(">I", len(data))
            + kind
            + data
            + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
        )

    scanline = b"\x00" + b"\xff\xff\xff\xff" * width
    raw = scanline * height
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(
            b"IHDR",
            struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0),
        )
        + chunk(b"IDAT", zlib.compress(raw))
        + chunk(b"IEND", b"")
    )
