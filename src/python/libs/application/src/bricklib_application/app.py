from __future__ import annotations

import dataclasses
import decimal
import enum
import hashlib
import json
from collections.abc import Callable
from pathlib import Path

import yaml

from bricklib_application.manual import (
    ProjectManualRuntimeFactory,
    resize_step_output_render_config,
)
from bricklib_application.manual_cache import ProjectManualDependencyHashBuilder
from bricklib_application.manuals import (
    CompileManualSpec,
    ManualCompilationFileResult,
    ManualStepPreviewOutputSpec,
    ManualStepPreviewRenderResult,
    ManualStepPreviewsRenderResult,
    ManualValidationResult,
    RenderManualStepPreviewsSpec,
    ValidateManualSpec,
    ValidationStepOutputRenderer,
)
from bricklib_application.rendering import (
    ApplicationRenderOptions,
    BrickGeometryPortPreviewMatch,
    RenderAllSpec,
    RenderBrickGeometryPortPreviewSpec,
    RenderBrickGeometrySpec,
    RenderBrickSpec,
    RenderConnectionSpec,
    RenderEnactmentSpec,
    RenderFileResult,
    RenderGeneratedObjectAssetPreviewSpec,
)
from bricklib_application.videos import (
    EncodeRenderedVideoDraftFramesSpec,
    EncodeRenderedVideoFramesSpec,
    ExportVideoDraftSpec,
    ExportVideoSpec,
    ProjectVideoBuildService,
    RenderVideoDraftFrameRangeSpec,
    RenderVideoFrameRangeSpec,
    RenderVideoResult,
    RenderVideoSpec,
    VideoApplicationError,
    VideoDraftExportResult,
    VideoExportResult,
    VideoFrameRangePlan,
)
from bricklib_assembly.geometry_processor import AssemblyGeometryProcessor
from bricklib_assembly.placement import (
    AbsolutePlacement,
    ConnectedPlacement,
    EnactedConnectedPlacement,
)
from bricklib_assembly.state import AssemblyState, BrickConnectionReference
from bricklib_assets.asset_library.geometry.transformation import RawTransformation
from bricklib_assets.asset_library.material import (
    Material,
    MaterialRepresentation,
    MaterialType,
    MaterialVendorInfo,
    PrintLayers,
)
from bricklib_assets.asset_library.materialization import SingleMaterial
from bricklib_assets.asset_library.materialized_brick import MaterializedBrick
from bricklib_assets.asset_library.model import AssetLibrary
from bricklib_assets.evaluation.geometry_evaluator import GeometryEvaluator
from bricklib_assets.references import AssetRef
from bricklib_core.cache_paths import (
    default_cache_root_dir,
    project_documents_cache_dir,
    project_manuals_cache_dir,
)
from bricklib_core.colors.model import RgbaColor, RgbColor
from bricklib_core.formula.formula import Formula
from bricklib_core.geometry.preprocessing.transformation import (
    TransformationPreprocessor,
)
from bricklib_core.geometry.primitives.quantity import Distance, DistanceUnit
from bricklib_core.geometry.primitives.transformation import Transformation
from bricklib_core.ids.assembly import (
    AssemblyEnactmentId,
    BrickInstanceId,
    SubassemblyId,
)
from bricklib_core.ids.asset_library import (
    BrickGeometryId,
    CameraPresetId,
    LightingPresetId,
    MaterialId,
    MaterializedBrickId,
    ScenePresetId,
)
from bricklib_core.ids.project import (
    AssetLibraryReferenceId,
    BrickSetId,
    DocumentExportProfileId,
    DocumentId,
    ManualAnimationStyleId,
    ManualId,
    ManualStyleId,
    VideoExportProfileId,
)
from bricklib_core.models.asset_reference import (
    ResolvedMaterializedBrickReference,
    materialized_brick_reference_name,
)
from bricklib_core.models.reference import (
    GeneratedRegularObjectModelReference,
)
from bricklib_documents.configuration import (
    DocumentConfigLoader,
    DocumentConfigSchema,
    PageFormatConfigLoader,
)
from bricklib_documents.export import (
    DocxDocumentExporter,
    DocxExportRequest,
    PageImageExporter,
    PageImageExportRequest,
    PdfDocumentExporter,
    PdfExportRequest,
)
from bricklib_documents.export_profiles import (
    DocumentExportProfileLoader,
    PdfDocumentExportProfile,
    ResolvedPdfExportProfile,
    resolve_pdf_export_profile,
)
from bricklib_documents.layout import ImageLayerSpec
from bricklib_documents.model import (
    GallerySection,
    LayeredPageSection,
    ManualSection,
    SetInventorySection,
)
from bricklib_documents.progress import (
    DocumentProgressReporter,
    NullDocumentProgressReporter,
)
from bricklib_documents.rendering import BuildPagedDocumentRequest, PagedDocumentBuilder
from bricklib_documents.sources import (
    DocumentBuildOptions,
    DocumentSourceResolver,
    ImageDirectorySource,
    ImageListSource,
    InventoryContentResolver,
    ManualCompilationMode,
    ManualCompilerService,
    ManualFreshnessChecker,
    ManualReference,
    ManualStyleReference,
    ResolvedInventoryItem,
    ResolvedSectionContent,
)
from bricklib_expressions.evaluation.quantity import Unit
from bricklib_manuals.animation.loaders import ManualAnimationStyleLoader
from bricklib_manuals.compilation.filesystem import FileSystemCompiledManualStore
from bricklib_manuals.compilation.model import (
    DEFAULT_MANUAL_MANIFEST_FILENAME,
    CompiledManualBuildInfo,
    CompiledManualManifest,
    CompiledManualSourceInfo,
)
from bricklib_manuals.dsl.ast import LocalAliasReferenceExpression
from bricklib_manuals.dsl.metadata import executable_manual_document
from bricklib_manuals.dsl.parser.lark.parser import LarkManualDslParser
from bricklib_manuals.output import NoStepOutput
from bricklib_manuals.prepared import atomic_output, read_prepared, write_prepared
from bricklib_manuals.progress import ManualProgressReporter, NullManualProgressReporter
from bricklib_rendering.composition.model import RasterImage
from bricklib_rendering.composition.pillow import (
    import_pillow_image_composer_dependencies,
)
from bricklib_rendering.engines import DEFAULT_RENDERER, Configuration
from bricklib_rendering.framing import FitCameraFraming, FrameVisibleObjects
from bricklib_rendering.materialization import SingleRenderMaterial
from bricklib_rendering.output import ImageSize, PixelRenderOutput
from bricklib_rendering.renderer import Renderer
from bricklib_rendering.scene import (
    RenderObject,
    RenderRequest,
    RenderScene,
    RenderStyle,
    Transparent,
)
from bricklib_scenes.assembly_to_rendering import (
    AssemblyRenderSceneBuilder,
    AssemblyRenderSceneSpec,
)
from bricklib_video.loaders import VideoExportProfileLoader
from bricklib_workspace.converters.asset_library_to_assembly import (
    ProjectBrickInstantiator,
)
from bricklib_workspace.converters.asset_library_to_manual_rendering import (
    ProjectManualStyleResolver,
)
from bricklib_workspace.manual.compilation.compiler import (
    ManualCompiler,
    ManualDocumentCompilationRequest,
)
from bricklib_workspace.manual.interpreter.brick_references import (
    ManualBrickReferenceMode,
    ManualBrickReferenceResolver,
    ManualSetBrickReferences,
)
from bricklib_workspace.manual.interpreter.interpreter import ManualDslInterpreter
from bricklib_workspace.manual.plan.model import ManualPlan
from bricklib_workspace.manual.plan.runner import ManualPlanRunner
from bricklib_workspace.manual.processor import ManualPlanProcessor
from bricklib_workspace.project.asset_resolver import ProjectAssetResolver
from bricklib_workspace.project.formula_evaluator import ProjectFormulaEvaluator
from bricklib_workspace.project.formula_policy import project_policy_diagnostics
from bricklib_workspace.project.model.project import (
    ManualDefinition,
    Project,
    ProjectAssetLibrary,
)
from bricklib_workspace.project.model_files import model_diagnostics
from bricklib_workspace.project.render_material_library_builder import (
    ProjectRenderMaterialLibraryBuilder,
)
from bricklib_workspace.project.render_request_builder import (
    ProjectRenderRequestBuilder,
    ProjectRenderRequestSpec,
    ProjectScenePresetFactory,
    ProjectScenePresetSpec,
)
from bricklib_workspace.project.scene_preset_resolver import ProjectScenePresetResolver
from bricklib_workspace.project.studio import validate_studio
from bricklib_workspace.videos.resolution import ProjectVideoResolver

_MAIN_SUBASSEMBLY_ID = SubassemblyId("main")
_BRICK_INSTANCE_ID = BrickInstanceId("brick")
_BASE_INSTANCE_ID = BrickInstanceId("base")
_MOVING_INSTANCE_ID = BrickInstanceId("moving")
_ENACTMENT_ID = AssemblyEnactmentId("enactment")


def _preview_ids(project):
    """Allocate temporary identities disjoint from all loaded materials and bricks."""
    from itertools import count

    used = {item.id.value for item in project.asset_library.materials}
    used.update(
        item.id.value
        for library in project.asset_libraries
        for item in library.library.materialized_bricks
    )
    for index in count():
        candidate = f"preview-{index}"
        if candidate not in used:
            yield candidate


RendererFactory = Callable[[Path, Project], Renderer]


class BricklibApplicationError(Exception):
    """
    Base class for reusable bricklib application orchestration errors.
    """


class MissingDefaultScenePresetError(BricklibApplicationError):
    """
    Raised when rendering needs a scene preset and none can be inferred.
    """


@dataclasses.dataclass(frozen=True)
class ProjectValidationResult:
    """
    Summary of a successfully validated project.
    """

    connection_primitives: int
    connection_ports: int
    brick_geometries: int
    materials: int
    materialized_bricks: int
    camera_presets: int
    lighting_presets: int
    scene_presets: int
    transform_templates: int
    manual_styles: int
    manual_animation_styles: int
    page_formats: int
    document_export_profiles: int
    video_export_profiles: int
    manuals: int
    documents: int
    compositions: int
    videos: int
    sets: int
    variable_definitions: int
    transition_styles: int = 0


@dataclasses.dataclass(frozen=True)
class EvaluateFormulaSpec:
    """
    Request to evaluate a formula in the loaded project context.
    """

    formula: Formula


@dataclasses.dataclass(frozen=True)
class FormulaEvaluationResult:
    """
    Result of evaluating a formula in the loaded project context.
    """

    value: decimal.Decimal
    unit: Unit


@dataclasses.dataclass(frozen=True)
class ValidateDocumentSpec:
    """
    Request to validate one configured document.
    """

    document_id: DocumentId
    brick_set_id: BrickSetId | None = None


@dataclasses.dataclass(frozen=True)
class DocumentValidationResult:
    """
    Summary of a successfully validated document configuration.
    """

    document_id: DocumentId
    source_file: Path
    page_count: int


@dataclasses.dataclass(frozen=True)
class RenderDocumentImagesSpec:
    """
    Request to render one configured document as page images.
    """

    document_id: DocumentId
    output_dir: Path
    brick_set_id: BrickSetId | None = None
    compiled_manuals_base_dir: Path | None = None
    manual_compilation_mode: ManualCompilationMode = (
        ManualCompilationMode.COMPILE_IF_STALE
    )
    progress_reporter: DocumentProgressReporter = dataclasses.field(
        default_factory=NullDocumentProgressReporter
    )


@dataclasses.dataclass(frozen=True)
class DocumentImagesRenderResult:
    """
    Summary of document page image rendering.
    """

    document_id: DocumentId
    output_dir: Path
    page_count: int


@dataclasses.dataclass(frozen=True)
class RenderDocumentDraftImagesSpec:
    """
    Request to render an unsaved document configuration as page images.
    """

    document_id: DocumentId
    content: str
    brick_set_id: BrickSetId | None = None
    compiled_manuals_base_dir: Path | None = None
    manual_compilation_mode: ManualCompilationMode = (
        ManualCompilationMode.COMPILE_IF_STALE
    )
    progress_reporter: DocumentProgressReporter = dataclasses.field(
        default_factory=NullDocumentProgressReporter
    )


@dataclasses.dataclass(frozen=True)
class ExportDocumentDraftSpec:
    """
    Request to export an unsaved document configuration as one file.
    """

    document_id: DocumentId
    content: str
    document_format: DocumentOutputFormat
    export_profile_id: DocumentExportProfileId | None = None
    brick_set_id: BrickSetId | None = None
    compiled_manuals_base_dir: Path | None = None
    manual_compilation_mode: ManualCompilationMode = (
        ManualCompilationMode.COMPILE_IF_STALE
    )
    progress_reporter: DocumentProgressReporter = dataclasses.field(
        default_factory=NullDocumentProgressReporter
    )


@dataclasses.dataclass(frozen=True)
class DocumentDraftImagesRenderResult:
    """
    Rasterized page images for an unsaved document configuration.
    """

    document_id: DocumentId
    pages: tuple[RasterImage, ...]

    def __post_init__(self) -> None:
        object.__setattr__(self, "pages", tuple(self.pages))


@dataclasses.dataclass(frozen=True)
class DocumentDraftExportResult:
    """
    Exported single-file bytes for an unsaved document configuration.
    """

    document_id: DocumentId
    document: bytes
    document_format: DocumentOutputFormat
    mime_type: str
    filename: str
    page_count: int


class DocumentOutputFormat(enum.Enum):
    """
    Supported output formats for configured document rendering.
    """

    IMAGES = "images"
    DOCX = "docx"
    PDF = "pdf"


@dataclasses.dataclass(frozen=True)
class RenderDocumentSpec:
    """
    Request to render one configured document into the selected output format.
    """

    document_id: DocumentId
    output_dir: Path
    document_format: DocumentOutputFormat | None = None
    export_profile_id: DocumentExportProfileId | None = None
    brick_set_id: BrickSetId | None = None
    compiled_manuals_base_dir: Path | None = None
    manual_compilation_mode: ManualCompilationMode = (
        ManualCompilationMode.COMPILE_IF_STALE
    )


@dataclasses.dataclass(frozen=True)
class DocumentRenderResult:
    """
    Summary of configured document rendering.
    """

    document_id: DocumentId
    output_path: Path
    document_format: DocumentOutputFormat
    page_count: int


@dataclasses.dataclass(frozen=True)
class ExportDocumentDocxSpec:
    """
    Request to export one configured document as DOCX.
    """

    document_id: DocumentId
    output_file: Path
    brick_set_id: BrickSetId | None = None
    compiled_manuals_base_dir: Path | None = None
    manual_compilation_mode: ManualCompilationMode = (
        ManualCompilationMode.COMPILE_IF_STALE
    )


@dataclasses.dataclass(frozen=True)
class DocumentDocxExportResult:
    """
    Summary of document DOCX export.
    """

    document_id: DocumentId
    output_file: Path
    page_count: int


@dataclasses.dataclass(frozen=True)
class ExportDocumentPdfSpec:
    """
    Request to export one configured document as PDF.
    """

    document_id: DocumentId
    output_file: Path
    brick_set_id: BrickSetId | None = None
    compiled_manuals_base_dir: Path | None = None
    manual_compilation_mode: ManualCompilationMode = (
        ManualCompilationMode.COMPILE_IF_STALE
    )


@dataclasses.dataclass(frozen=True)
class DocumentPdfExportResult:
    """
    Summary of document PDF export.
    """

    document_id: DocumentId
    output_file: Path
    page_count: int


@dataclasses.dataclass(frozen=True)
class CompileDocumentManualsSpec:
    """
    Request to compile manuals used by one configured document.
    """

    document_id: DocumentId
    brick_set_id: BrickSetId | None = None
    compiled_manuals_base_dir: Path | None = None
    manual_compilation_mode: ManualCompilationMode = (
        ManualCompilationMode.COMPILE_IF_STALE
    )


@dataclasses.dataclass(frozen=True)
class CompileDocumentManualsResult:
    """
    Summary of compiling manuals for a configured document.
    """

    document_id: DocumentId
    source_file: Path


class BricklibApplication:
    """
    Project-scoped orchestration entry point used by CLI and future frontends.
    """

    def __init__(
        self,
        project_dir: str | Path,
        registry: Project,
        renderer_factory: RendererFactory | None = None,
        cache_root_dir: str | Path | None = None,
    ) -> None:
        self.project_dir = Path(project_dir).expanduser().resolve()
        self.registry = registry
        self.cache_root_dir = (
            Path(cache_root_dir).expanduser()
            if cache_root_dir is not None
            else default_cache_root_dir()
        )
        self._renderer_factory = renderer_factory or _make_default_renderer
        self._renderer: Renderer | None = None
        self._renderer_registry = registry

    def project_manuals_cache_dir(self) -> Path:
        """
        Return the compiled-manual cache directory for this project.
        """
        return project_manuals_cache_dir(self.registry.id.value, self.cache_root_dir)

    def project_documents_cache_dir(self) -> Path:
        """
        Return the document cache directory for this project.
        """
        return project_documents_cache_dir(self.registry.id.value, self.cache_root_dir)

    def get_default_scene_preset_id(self) -> ScenePresetId:
        """
        Return the first configured scene preset ID.
        """
        if not self.registry.asset_library.scene_presets:
            raise MissingDefaultScenePresetError(
                "No scene preset configured; pass --scene-preset "
                "or add one to the project"
            )

        if self.registry.cli_rendering is not None:
            from bricklib_workspace.project.studio import operation_scene

            return operation_scene(self.registry, "materialized_brick")
        return self.registry.asset_library.scene_presets[0].id

    def validate_project(self) -> ProjectValidationResult:
        """
        Validate the loaded project by resolving reusable render and brick data.
        """
        if self.registry.studio_error:
            raise ValueError(self.registry.studio_error)
        validate_studio(self.registry, self.registry.studio)
        errors = list(project_policy_diagnostics(self.registry, self.project_dir))
        errors.extend(model_diagnostics(self.registry, self.project_dir))
        if errors:
            raise ValueError("\n".join(error.message for error in errors))
        for occurrence in self.registry.dependency_index.unresolved_references:
            if (
                isinstance(occurrence.source, AssetRef)
                and occurrence.source.kind == "composition"
            ):
                raise ValueError(
                    f"{occurrence.source.id} {occurrence.field_path}: "
                    f"{occurrence.message}"
                )
        asset_library = self.registry.asset_library
        ProjectRenderMaterialLibraryBuilder(asset_library).build_library()
        scene_resolver = ProjectScenePresetResolver(asset_library)
        for scene_preset in asset_library.scene_presets:
            scene_resolver.resolve_scene_preset(scene_preset.id)
        manual_style_resolver = ProjectManualStyleResolver(
            self.registry,
            self.project_dir,
        )
        for manual_style in self.registry.manual_styles:
            manual_style_resolver.resolve(manual_style.id)
        for manual_animation_style in self.registry.manual_animation_styles:
            self._load_manual_animation_style(manual_animation_style.id)
        for page_format in self.registry.page_formats:
            self._load_page_format(page_format.id)
        for export_profile in self.registry.document_export_profiles:
            profile = self._load_document_export_profile(export_profile.id)
            if isinstance(profile, PdfDocumentExportProfile):
                resolve_pdf_export_profile(profile, self.project_dir)
        for export_profile in self.registry.video_export_profiles:
            self._load_video_export_profile(export_profile.id)
        video_resolver = ProjectVideoResolver(self.project_dir, self.registry)
        for video in _project_videos(self.registry):
            video_resolver.resolve_video(video.id)

        instantiator = ProjectBrickInstantiator(self.registry)
        validation_index = 0
        for project_library in self.registry.asset_libraries:
            for materialized_brick in project_library.library.materialized_bricks:
                instantiator.instantiate(
                    ResolvedMaterializedBrickReference(
                        library_reference_id=project_library.reference.id,
                        materialized_brick_id=materialized_brick.id,
                    ),
                    BrickInstanceId(f"validation-{validation_index}"),
                )
                validation_index += 1
        for set_ in self.registry.sets:
            self.validate_set(set_.id)
        for manual in self.registry.manuals:
            self.validate_manual(ValidateManualSpec(manual_id=manual.id))

        return ProjectValidationResult(
            connection_primitives=len(asset_library.connection_primitives),
            connection_ports=len(asset_library.connection_ports),
            brick_geometries=len(asset_library.brick_geometries),
            materials=len(asset_library.materials),
            materialized_bricks=len(asset_library.materialized_bricks),
            camera_presets=len(asset_library.camera_presets),
            lighting_presets=len(asset_library.lighting_presets),
            scene_presets=len(asset_library.scene_presets),
            transform_templates=len(asset_library.transform_templates),
            manual_styles=len(self.registry.manual_styles),
            manual_animation_styles=len(self.registry.manual_animation_styles),
            transition_styles=len(self.registry.transition_styles),
            page_formats=len(self.registry.page_formats),
            document_export_profiles=len(self.registry.document_export_profiles),
            video_export_profiles=len(self.registry.video_export_profiles),
            manuals=len(self.registry.manuals),
            documents=len(self.registry.documents),
            compositions=len(self.registry.all_compositions),
            videos=len(_project_videos(self.registry)),
            sets=len(self.registry.sets),
            variable_definitions=len(asset_library.variable_definitions),
        )

    def evaluate_formula(self, spec: EvaluateFormulaSpec) -> FormulaEvaluationResult:
        """
        Evaluate a formula against the loaded project's variable definitions.
        """
        result = ProjectFormulaEvaluator(
            list(self.registry.asset_library.variable_definitions)
        ).evaluate(spec.formula)
        return FormulaEvaluationResult(result.value, result.unit)

    def validate_set(self, brick_set_id: BrickSetId) -> ManualValidationResult | None:
        """
        Validate one configured brick set and its discovered manuals.
        """
        brick_set = self._get_set(brick_set_id)
        resolver = self._manual_brick_reference_resolver(
            mode=ManualBrickReferenceMode.SET,
            current_set_id=brick_set.id.value,
        )
        for brick in brick_set.bricks:
            resolver.resolve(LocalAliasReferenceExpression(brick.alias.value))

        result = None
        for manual in brick_set.manuals:
            result = self.validate_manual(
                ValidateManualSpec(
                    manual_id=manual.id,
                    brick_reference_mode=ManualBrickReferenceMode.SET,
                    current_set_id=brick_set.id,
                )
            )
        return result

    def validate_manual(self, spec: ValidateManualSpec) -> ManualValidationResult:
        """
        Validate a BAMS manual script against the loaded project.
        """
        manual = self._get_manual_definition(spec.manual_id)
        source_file = self._resolve_project_file(manual.path)
        source = source_file.read_text()
        parser = LarkManualDslParser()
        document = parser.parse(source)
        executable_document = executable_manual_document(document)
        current_set_id = _effective_manual_set_id(manual, spec.current_set_id)
        if spec.syntax_only:
            return ManualValidationResult(
                source_file=source_file,
                manual_id=manual.id,
                syntax_only=True,
                step_count=len(executable_document.steps),
            )

        interpreter = self._make_manual_interpreter(
            spec.manual_style_id,
            mode=_effective_manual_reference_mode(
                spec.brick_reference_mode,
                current_set_id,
            ),
            current_set_id=current_set_id,
        )
        plan = interpreter.interpret(document)
        runner = ManualPlanRunner(
            ManualPlanProcessor(ProjectBrickInstantiator(self.registry)),
            ValidationStepOutputRenderer(),
        )
        visible_output_count = 0
        for step_result in runner.iter_steps(plan):
            if not isinstance(step_result.processor_result.output, NoStepOutput):
                visible_output_count += 1

        return ManualValidationResult(
            source_file=source_file,
            manual_id=manual.id,
            syntax_only=False,
            step_count=len(plan.steps),
            visible_output_count=visible_output_count,
        )

    def compile_manual(self, spec: CompileManualSpec) -> ManualCompilationFileResult:
        """
        Compile a BAMS manual script into a reusable image bundle.
        """
        manual = self._get_manual_definition(spec.manual_id)
        source_file = self._resolve_project_file(manual.path)
        output_dir = Path(spec.output_dir)
        current_set_id = _effective_manual_set_id(manual, spec.current_set_id)
        runtime = ProjectManualRuntimeFactory(
            self.project_dir,
            self.registry,
            renderer_factory=self._renderer_factory,
            manual_style_id=spec.manual_style_id,
            brick_reference_resolver=self._manual_brick_reference_resolver(
                mode=_effective_manual_reference_mode(
                    spec.brick_reference_mode,
                    current_set_id,
                ),
                current_set_id=(
                    current_set_id.value if current_set_id is not None else None
                ),
            ),
        ).build_runtime()
        source = spec.content if spec.content is not None else source_file.read_text()
        document = runtime.dsl_runner.parser.parse(source)
        plan = runtime.dsl_runner.interpreter.interpret(document)
        result = ManualCompiler(
            plan_runner=runtime.runner,
            store=FileSystemCompiledManualStore(output_dir),
            parser=runtime.dsl_runner.parser,
            interpreter=runtime.dsl_runner.interpreter,
        ).compile_document(
            ManualDocumentCompilationRequest(
                document=document,
                plan=plan,
                build_info=self._make_compiled_manual_build_info(
                    source_file,
                    manual.id,
                    plan,
                    content=spec.content,
                    manual_style_id=spec.manual_style_id,
                    current_set_id=current_set_id,
                ),
                progress_reporter=spec.progress_reporter,
            )
        )
        return ManualCompilationFileResult(
            source_file=source_file,
            manual_id=manual.id,
            output_dir=output_dir,
            manifest_file=output_dir / DEFAULT_MANUAL_MANIFEST_FILENAME,
            step_count=len(result.manifest.steps),
            image_count=sum(
                1 for step in result.manifest.steps if step.image is not None
            ),
        )

    def prepare_manual_steps(
        self,
        content: str,
        path: Path,
        *,
        current_set_id: str | None = None,
        manual_style_id: ManualStyleId | None = None,
    ) -> None:
        """Assemble a draft without constructing a graphics backend."""
        factory = ProjectManualRuntimeFactory(
            self.project_dir,
            self.registry,
            manual_style_id=manual_style_id,
            brick_reference_resolver=self._manual_brick_reference_resolver(
                mode=ManualBrickReferenceMode.SET
                if current_set_id
                else ManualBrickReferenceMode.GLOBAL,
                current_set_id=current_set_id,
            ),
        )
        write_prepared(path, factory.prepare_steps(content))

    def render_manual_step_previews(
        self,
        spec: RenderManualStepPreviewsSpec,
        *,
        prepared: Path | None = None,
    ) -> ManualStepPreviewsRenderResult:
        """
        Render requested step previews from unsaved BAMS source in one playback.
        """
        outputs_by_index: dict[int, ManualStepPreviewOutputSpec] = {}
        for output_spec in spec.outputs:
            if output_spec.step_index < 0:
                raise BricklibApplicationError("Manual step index cannot be negative")
            if output_spec.step_index in outputs_by_index:
                raise BricklibApplicationError(
                    f"Duplicate manual step index {output_spec.step_index}"
                )
            outputs_by_index[output_spec.step_index] = output_spec

        base_factory = ProjectManualRuntimeFactory(
            self.project_dir,
            self.registry,
            renderer_factory=self._renderer_factory,
            manual_style_id=spec.manual_style_id,
            brick_reference_resolver=self._manual_brick_reference_resolver(
                mode=spec.brick_reference_mode,
                current_set_id=(
                    spec.current_set_id.value if spec.current_set_id else None
                ),
            ),
        )
        runtime_config = base_factory.build_runtime_config()
        output = (
            PixelRenderOutput(spec.output_size)
            if spec.output_size is not None
            else runtime_config.render_config.subassembly.output
        )
        runtime = ProjectManualRuntimeFactory(
            self.project_dir,
            self.registry,
            renderer_factory=self._renderer_factory,
            render_config=resize_step_output_render_config(
                runtime_config.render_config,
                output,
            ),
            plan_settings=runtime_config.plan_settings,
            brick_reference_resolver=self._manual_brick_reference_resolver(
                mode=spec.brick_reference_mode,
                current_set_id=(
                    spec.current_set_id.value if spec.current_set_id else None
                ),
            ),
        ).build_runtime(role="automatic")
        if prepared is None:
            plan = runtime.dsl_runner.interpreter.interpret(
                runtime.dsl_runner.parser.parse(spec.content)
            )
            last = max(outputs_by_index)
            if last >= len(plan.steps):
                raise BricklibApplicationError(
                    f"Manual step index {last} is out of range"
                )
            requests = (
                ((index, result.step_name), request)
                for index, (result, request) in enumerate(
                    runtime.runner.iter_prepared(
                        dataclasses.replace(plan, steps=plan.steps[: last + 1])
                    )
                )
                if index in outputs_by_index
            )
        else:
            requests = read_prepared(prepared, sorted(outputs_by_index))

        rendered_steps = []
        for (index, name), image in runtime.runner.render_prepared(requests):
            if image is None:
                raise BricklibApplicationError(
                    f"Manual step {name!r} has no visible output"
                )
            path = outputs_by_index[index].output_file
            with atomic_output(path) as temporary:
                temporary.write_bytes(image.image)
            rendered_steps.append(
                ManualStepPreviewRenderResult(
                    step_index=index,
                    step_name=name,
                    output_file=path,
                    mime_type=image.mime_type,
                    pixel_size=image.pixel_size,
                )
            )
        return ManualStepPreviewsRenderResult(tuple(rendered_steps))

    def build_manual_runtime_config(
        self,
        manual_style_id: ManualStyleId | None = None,
    ):
        """
        Resolve manual plan and render configuration for a project manual style.
        """
        return ProjectManualRuntimeFactory(
            self.project_dir,
            self.registry,
            renderer_factory=self._renderer_factory,
            manual_style_id=manual_style_id,
        ).build_runtime_config()

    def _make_compiled_manual_build_info(
        self,
        source_file: Path,
        manual_id: ManualId,
        plan: ManualPlan,
        *,
        manual_style_id: ManualStyleId | None = None,
        current_set_id: BrickSetId | None = None,
        content: str | None = None,
    ) -> CompiledManualBuildInfo:
        return CompiledManualBuildInfo(
            source_name=self._project_relative_name(source_file),
            source=CompiledManualSourceInfo(
                manual_id=manual_id.value,
                path=self._project_relative_name(source_file),
                hash=_hash_file(source_file)
                if content is None
                else hashlib.sha256(content.encode()).hexdigest(),
            ),
            dependencies=ProjectManualDependencyHashBuilder(
                self.project_dir,
                self.registry,
            ).build_dependencies(
                plan,
                manual_style_id=manual_style_id,
                current_set_id=current_set_id,
            ),
        )

    def validate_document(self, spec: ValidateDocumentSpec) -> DocumentValidationResult:
        """
        Validate one configured project or set document without compiled artifacts.
        """
        definition = self._get_document_definition(
            spec.document_id,
            spec.brick_set_id,
        )
        document_config = self._load_document_config(definition)
        self._validate_document_page_format(document_config.spec)
        self._validate_document_config_paths(document_config.spec)
        return DocumentValidationResult(
            document_id=document_config.id,
            source_file=definition.path,
            page_count=0,
        )

    def compile_document_manuals(
        self,
        spec: CompileDocumentManualsSpec,
    ) -> CompileDocumentManualsResult:
        """
        Compile manuals referenced by one configured document.
        """
        definition = self._get_document_definition(
            spec.document_id,
            spec.brick_set_id,
        )
        document_config = self._load_document_config(definition)
        compiler = _ApplicationManualCompilerService(
            self._for_rendering("document"), spec.brick_set_id
        )
        for section in document_config.spec.sections:
            if isinstance(section, ManualSection):
                output_dir = _compiled_manual_output_dir(
                    self._compiled_manuals_base_dir(spec.compiled_manuals_base_dir),
                    section.manual,
                )
                compiler.compile_manual(
                    section.manual,
                    output_dir,
                    manual_style=section.manual_style,
                )
                continue
        return CompileDocumentManualsResult(
            document_id=document_config.id,
            source_file=definition.path,
        )

    def render_document_images(
        self,
        spec: RenderDocumentImagesSpec,
    ) -> DocumentImagesRenderResult:
        """
        Render one configured document into a directory of page PNG files.
        """
        definition = self._get_document_definition(
            spec.document_id,
            spec.brick_set_id,
        )
        document_config = self._load_resolved_document_config(definition)
        document = self._make_paged_document_builder(
            spec.brick_set_id,
            build_options=DocumentBuildOptions(
                compiled_manuals_base_dir=self._compiled_manuals_base_dir(
                    spec.compiled_manuals_base_dir
                ),
                manual_compilation_mode=spec.manual_compilation_mode,
            ),
        ).build(
            BuildPagedDocumentRequest(
                document_config.spec,
                current_set_id=(
                    spec.brick_set_id.value if spec.brick_set_id is not None else None
                ),
                progress_reporter=spec.progress_reporter,
            )
        )
        PageImageExporter().export_to_directory(
            PageImageExportRequest(
                document=document,
                raster_image_policy=document_config.spec.raster_image_policy,
                progress_reporter=spec.progress_reporter,
            ),
            spec.output_dir,
        )
        return DocumentImagesRenderResult(
            document_id=document_config.id,
            output_dir=spec.output_dir,
            page_count=len(document.pages),
        )

    def render_document_draft_images(
        self,
        spec: RenderDocumentDraftImagesSpec,
    ) -> DocumentDraftImagesRenderResult:
        """
        Render an unsaved document configuration into page PNG images.
        """
        document_config, resolved_config, document = self._build_document_draft(
            document_id=spec.document_id,
            content=spec.content,
            brick_set_id=spec.brick_set_id,
            compiled_manuals_base_dir=spec.compiled_manuals_base_dir,
            manual_compilation_mode=spec.manual_compilation_mode,
            progress_reporter=spec.progress_reporter,
        )
        result = PageImageExporter().export(
            PageImageExportRequest(
                document=document,
                raster_image_policy=resolved_config.spec.raster_image_policy,
                progress_reporter=spec.progress_reporter,
            )
        )
        return DocumentDraftImagesRenderResult(
            document_id=document_config.id,
            pages=result.pages,
        )

    def export_document_draft(
        self,
        spec: ExportDocumentDraftSpec,
    ) -> DocumentDraftExportResult:
        """
        Export an unsaved document configuration as a single-file artifact.
        """
        if spec.document_format == DocumentOutputFormat.IMAGES:
            raise BricklibApplicationError(
                "Draft file export only supports single-file document formats"
            )
        document_config, resolved_config, document = self._build_document_draft(
            document_id=spec.document_id,
            content=spec.content,
            brick_set_id=spec.brick_set_id,
            compiled_manuals_base_dir=spec.compiled_manuals_base_dir,
            manual_compilation_mode=spec.manual_compilation_mode,
            progress_reporter=spec.progress_reporter,
        )
        document_format, pdf_profile = self._resolve_document_export_choice(
            document_format=spec.document_format,
            export_profile_id=spec.export_profile_id,
        )
        if document_format == DocumentOutputFormat.DOCX:
            result = DocxDocumentExporter().export(
                DocxExportRequest(
                    document=document,
                    raster_image_policy=resolved_config.spec.raster_image_policy,
                    progress_reporter=spec.progress_reporter,
                )
            )
        elif document_format == DocumentOutputFormat.PDF:
            result = PdfDocumentExporter().export(
                PdfExportRequest(
                    document=document,
                    raster_image_policy=resolved_config.spec.raster_image_policy,
                    profile=pdf_profile or ResolvedPdfExportProfile(),
                    progress_reporter=spec.progress_reporter,
                )
            )
        else:
            raise BricklibApplicationError(
                f"Unsupported document output format {document_format.value!r}"
            )
        return DocumentDraftExportResult(
            document_id=document_config.id,
            document=result.document,
            document_format=document_format,
            mime_type=result.mime_type,
            filename=f"{document_config.id.value}.{document_format.value}",
            page_count=len(document.pages),
        )

    def render_video(
        self,
        spec: RenderVideoSpec,
    ) -> RenderVideoResult:
        """
        Render one configured project video.
        """
        try:
            return self._make_video_build_service().render_video(spec)
        except VideoApplicationError as exc:
            raise BricklibApplicationError(str(exc)) from exc

    def export_video_draft(
        self,
        spec: ExportVideoDraftSpec,
    ) -> VideoDraftExportResult:
        """
        Export an unsaved video configuration as a single-file artifact.
        """
        try:
            return self._make_video_build_service().export_video_draft(spec)
        except VideoApplicationError as exc:
            raise BricklibApplicationError(str(exc)) from exc

    def export_video(
        self,
        spec: ExportVideoSpec,
    ) -> VideoExportResult:
        """
        Export one saved project video as a single-file artifact.
        """
        try:
            return self._make_video_build_service().export_video(spec)
        except VideoApplicationError as exc:
            raise BricklibApplicationError(str(exc)) from exc

    def plan_video_frame_ranges(
        self,
        spec: ExportVideoSpec | ExportVideoDraftSpec,
        frames_directory: Path,
    ) -> VideoFrameRangePlan:
        """
        Plan process-rendered frame ranges for a saved or draft video export.
        """
        try:
            return self._make_video_build_service().plan_video_frame_ranges(
                spec,
                frames_directory,
            )
        except VideoApplicationError as exc:
            raise BricklibApplicationError(str(exc)) from exc

    def render_video_frame_range(
        self,
        spec: RenderVideoFrameRangeSpec | RenderVideoDraftFrameRangeSpec,
    ):
        """
        Render one process-assigned video frame range.
        """
        try:
            return self._make_video_build_service().render_video_frame_range(spec)
        except VideoApplicationError as exc:
            raise BricklibApplicationError(str(exc)) from exc

    def encode_rendered_video_frames(
        self,
        spec: EncodeRenderedVideoFramesSpec | EncodeRenderedVideoDraftFramesSpec,
    ) -> VideoExportResult | VideoDraftExportResult:
        """
        Encode frames already rendered by process workers.
        """
        try:
            return self._make_video_build_service().encode_rendered_video_frames(spec)
        except VideoApplicationError as exc:
            raise BricklibApplicationError(str(exc)) from exc

    def render_document(
        self,
        spec: RenderDocumentSpec,
    ) -> DocumentRenderResult:
        """
        Render one configured document into the requested output format.
        """
        definition = self._get_document_definition(
            spec.document_id,
            spec.brick_set_id,
        )
        document_config = self._load_resolved_document_config(definition)
        document = self._make_paged_document_builder(
            spec.brick_set_id,
            build_options=DocumentBuildOptions(
                compiled_manuals_base_dir=self._compiled_manuals_base_dir(
                    spec.compiled_manuals_base_dir
                ),
                manual_compilation_mode=spec.manual_compilation_mode,
            ),
        ).build(
            BuildPagedDocumentRequest(
                document_config.spec,
                current_set_id=(
                    spec.brick_set_id.value if spec.brick_set_id is not None else None
                ),
            )
        )
        document_format, pdf_profile = self._resolve_document_export(spec)
        output_path = _document_render_output_path(
            spec.output_dir,
            spec.document_id,
            document_format,
        )
        if document_format == DocumentOutputFormat.IMAGES:
            PageImageExporter().export_to_directory(
                PageImageExportRequest(
                    document=document,
                    raster_image_policy=document_config.spec.raster_image_policy,
                ),
                output_path,
            )
        elif document_format == DocumentOutputFormat.DOCX:
            DocxDocumentExporter().export_to_file(
                DocxExportRequest(
                    document=document,
                    raster_image_policy=document_config.spec.raster_image_policy,
                ),
                output_path,
            )
        elif document_format == DocumentOutputFormat.PDF:
            PdfDocumentExporter().export_to_file(
                PdfExportRequest(
                    document=document,
                    raster_image_policy=document_config.spec.raster_image_policy,
                    profile=pdf_profile or ResolvedPdfExportProfile(),
                ),
                output_path,
            )
        else:
            raise BricklibApplicationError(
                f"Unsupported document output format {document_format.value!r}"
            )
        return DocumentRenderResult(
            document_id=document_config.id,
            output_path=output_path,
            document_format=document_format,
            page_count=len(document.pages),
        )

    def export_document_docx(
        self,
        spec: ExportDocumentDocxSpec,
    ) -> DocumentDocxExportResult:
        """
        Export one configured document as a DOCX file.
        """
        definition = self._get_document_definition(
            spec.document_id,
            spec.brick_set_id,
        )
        document_config = self._load_resolved_document_config(definition)
        document = self._make_paged_document_builder(
            spec.brick_set_id,
            build_options=DocumentBuildOptions(
                compiled_manuals_base_dir=self._compiled_manuals_base_dir(
                    spec.compiled_manuals_base_dir
                ),
                manual_compilation_mode=spec.manual_compilation_mode,
            ),
        ).build(
            BuildPagedDocumentRequest(
                document_config.spec,
                current_set_id=(
                    spec.brick_set_id.value if spec.brick_set_id is not None else None
                ),
            )
        )
        DocxDocumentExporter().export_to_file(
            DocxExportRequest(
                document=document,
                raster_image_policy=document_config.spec.raster_image_policy,
            ),
            spec.output_file,
        )
        return DocumentDocxExportResult(
            document_id=document_config.id,
            output_file=spec.output_file,
            page_count=len(document.pages),
        )

    def export_document_pdf(
        self,
        spec: ExportDocumentPdfSpec,
    ) -> DocumentPdfExportResult:
        """
        Export one configured document as a PDF file.
        """
        definition = self._get_document_definition(
            spec.document_id,
            spec.brick_set_id,
        )
        document_config = self._load_resolved_document_config(definition)
        document = self._make_paged_document_builder(
            spec.brick_set_id,
            build_options=DocumentBuildOptions(
                compiled_manuals_base_dir=self._compiled_manuals_base_dir(
                    spec.compiled_manuals_base_dir
                ),
                manual_compilation_mode=spec.manual_compilation_mode,
            ),
        ).build(
            BuildPagedDocumentRequest(
                document_config.spec,
                current_set_id=(
                    spec.brick_set_id.value if spec.brick_set_id is not None else None
                ),
            )
        )
        PdfDocumentExporter().export_to_file(
            PdfExportRequest(
                document=document,
                raster_image_policy=document_config.spec.raster_image_policy,
            ),
            spec.output_file,
        )
        return DocumentPdfExportResult(
            document_id=document_config.id,
            output_file=spec.output_file,
            page_count=len(document.pages),
        )

    def render_brick(self, spec: RenderBrickSpec) -> RenderFileResult:
        """
        Render one materialized brick in its initial orientation.
        """
        state, instantiator = self._make_processor_with_brick(
            self._resolve_materialized_brick(spec.materialized_brick_id),
            _BRICK_INSTANCE_ID,
        )
        scene = self._build_scene(state, instantiator, spec.options)
        from bricklib_application.engines import resolve

        selection = spec.renderer_config or resolve(
            self,
            "materialized_brick",
            role=spec.render_role,
            preset=spec.renderer_preset_id,
        )
        return self._render_scene_to_file(
            scene, spec.options, spec.output_file, selection
        )

    def render_brick_geometry(self, spec: RenderBrickGeometrySpec) -> RenderFileResult:
        """
        Render one brick geometry with a synthetic preview material.
        """
        preview_app, brick_id = self.geometry_preview_subject(
            spec.library_id, spec.brick_geometry_id, spec.preview_color
        )
        return preview_app.render_brick(
            RenderBrickSpec(
                materialized_brick_id=brick_id,
                output_file=spec.output_file,
                options=spec.options,
                renderer_config=spec.renderer_config,
            )
        )

    def geometry_preview_subject(self, library_id, geometry_id, color):
        """Use the same synthetic material for every geometry preview."""
        library_id = _asset_library_reference_id(library_id)
        brick_geometry_id = _brick_geometry_id(geometry_id)
        project_library = _get_project_library(self.registry, library_id)
        geometry = next(
            (
                g
                for g in project_library.library.brick_geometries
                if g.id == brick_geometry_id
            ),
            None,
        )
        if geometry is None:
            raise BricklibApplicationError(
                f"Unknown brick geometry {brick_geometry_id.value!r} "
                f"in asset library {library_id.value!r}"
            )

        ids = _preview_ids(self.registry)
        brick_id = MaterializedBrickId(next(ids))
        preview_material = _preview_geometry_material(
            color,
            material_id=MaterialId(next(ids)),
            print_layers=PrintLayers(strength=0.35)
            if geometry.print_direction
            else None,
        )
        preview_brick = MaterializedBrick(
            id=brick_id,
            geometry_id=brick_geometry_id,
            materialization=SingleMaterial(preview_material.id),
        )
        preview_registry = _with_geometry_preview_assets(
            self.registry,
            library_id,
            preview_material,
            preview_brick,
        )
        preview_app = BricklibApplication(
            self.project_dir,
            preview_registry,
            renderer_factory=self._renderer_factory,
            cache_root_dir=self.cache_root_dir,
        )
        return preview_app, f"{library_id.value}.{brick_id.value}"

    def render_brick_geometry_port_preview(
        self,
        spec: RenderBrickGeometryPortPreviewSpec,
    ) -> RenderFileResult:
        """
        Render a brick geometry with compatible geometries connected to its ports.
        """
        library_id = _asset_library_reference_id(spec.library_id)
        brick_geometry_id = _brick_geometry_id(spec.brick_geometry_id)
        project_library = _get_project_library(self.registry, library_id)
        _find_library_asset(
            project_library.library.brick_geometries,
            brick_geometry_id.value,
            "brick-geometry",
            library_id,
        )
        for match in spec.matches:
            _find_library_asset(
                project_library.library.brick_geometries,
                _brick_geometry_id(match.matching_brick_geometry_id).value,
                "brick-geometry",
                library_id,
            )

        ids = _preview_ids(self.registry)
        brick_id = MaterializedBrickId(next(ids))
        match_ids = [MaterializedBrickId(next(ids)) for _ in spec.matches]
        preview_material = _preview_geometry_material(
            spec.preview_color,
            material_id=MaterialId(next(ids)),
            opacity=spec.main_opacity,
        )
        matching_material = _preview_geometry_material(
            spec.matching_preview_color,
            material_id=MaterialId(next(ids)),
            opacity=spec.matching_opacity,
        )
        preview_registry = _with_geometry_port_preview_assets(
            self.registry,
            library_id,
            (preview_material, matching_material),
            _port_preview_bricks(
                brick_geometry_id,
                spec.matches,
                brick_id,
                match_ids,
                preview_material,
                matching_material,
            ),
        )
        preview_app = BricklibApplication(
            self.project_dir,
            preview_registry,
            renderer_factory=self._renderer_factory,
            cache_root_dir=self.cache_root_dir,
        )
        state = AssemblyState.empty()
        processor = AssemblyGeometryProcessor(state)
        processor.initialize_subassembly(_MAIN_SUBASSEMBLY_ID)
        instantiator = ProjectBrickInstantiator(preview_registry)
        base = instantiator.instantiate(
            f"{library_id.value}.{brick_id.value}",
            _BASE_INSTANCE_ID,
        )
        processor.register_brick(base)
        processor.place_brick(
            _BASE_INSTANCE_ID,
            AbsolutePlacement(_MAIN_SUBASSEMBLY_ID, _identity_transform()),
        )
        for index, match in enumerate(spec.matches):
            instance_id = BrickInstanceId(f"match-{index}")
            match_brick_id = match_ids[index]
            matching = instantiator.instantiate(
                f"{library_id.value}.{match_brick_id.value}",
                instance_id,
            )
            processor.register_brick(matching)
            reference = BrickConnectionReference(
                _BASE_INSTANCE_ID,
                match.target_connection_name,
            )
            if spec.enact:
                enactment_id = _preview_match_enactment_id(index)
                processor.place_brick(
                    instance_id,
                    EnactedConnectedPlacement(
                        enactment_id=enactment_id,
                        moving_connection_name=match.matching_connection_name,
                        reference=reference,
                        rotation=None,
                    ),
                )
                remaining_steps = len(
                    state.active_connection_enactments[enactment_id].remaining_steps
                )
                for _ in range(max(0, remaining_steps - 1)):
                    processor.continue_enactment(enactment_id)
            else:
                processor.place_brick(
                    instance_id,
                    ConnectedPlacement(
                        moving_connection_name=match.matching_connection_name,
                        reference=reference,
                        rotation=None,
                    ),
                )

        scene = preview_app._build_scene(state, instantiator, spec.options)
        from bricklib_application.engines import resolve

        return preview_app._render_scene_to_file(
            scene,
            spec.options,
            spec.output_file,
            resolve(self, "connection_port", role="automatic"),
        )

    def render_generated_object_asset_preview(
        self,
        spec: RenderGeneratedObjectAssetPreviewSpec,
    ) -> RenderFileResult:
        """
        Render a library asset preview using a generated regular object.
        """
        library_id = _asset_library_reference_id(spec.library_id)
        project_library = _get_project_library(self.registry, library_id)
        model_reference = GeneratedRegularObjectModelReference(
            shape=spec.generated_object_shape,
            dimension=Distance(
                decimal.Decimal(str(spec.generated_object_size)),
                DistanceUnit.MILLIMETERS,
            ),
        )
        options = spec.options
        render_app = self
        material_id = MaterialId(next(_preview_ids(self.registry)))

        if spec.asset_type == "material":
            material = _find_library_asset(
                project_library.library.materials,
                spec.asset_id,
                spec.asset_type,
                library_id,
            )
            material_id = material.id
        else:
            preview_registry = dataclasses.replace(
                self.registry,
                asset_library=_with_preview_material(
                    self.registry.asset_library,
                    _preview_geometry_material(
                        spec.preview_color, material_id=material_id
                    ),
                ),
            )
            render_app = BricklibApplication(
                self.project_dir,
                preview_registry,
                renderer_factory=self._renderer_factory,
                cache_root_dir=self.cache_root_dir,
            )

        if spec.asset_type == "transform-template":
            transform_template = _find_library_asset(
                project_library.library.transform_templates,
                spec.asset_id,
                spec.asset_type,
                library_id,
            )
            scene = _generated_transform_template_scene(
                model_reference,
                material_id,
                _evaluate_raw_transformation(
                    self.registry.asset_library,
                    transform_template.transformation,
                ),
                options,
            )
        elif spec.asset_type in ("material", "renderer-preset"):
            scene = _generated_single_object_scene(
                model_reference,
                material_id,
                options,
            )
        elif spec.asset_type == "camera-preset":
            _find_library_asset(
                project_library.library.camera_presets,
                spec.asset_id,
                spec.asset_type,
                library_id,
            )
            options = dataclasses.replace(
                options,
                camera_preset_id=CameraPresetId(spec.asset_id),
            )
            scene = _generated_single_object_scene(
                model_reference,
                material_id,
                options,
            )
        elif spec.asset_type == "lighting-preset":
            _find_library_asset(
                project_library.library.lighting_presets,
                spec.asset_id,
                spec.asset_type,
                library_id,
            )
            options = dataclasses.replace(
                options,
                lighting_preset_id=LightingPresetId(spec.asset_id),
            )
            scene = _generated_single_object_scene(
                model_reference,
                material_id,
                options,
            )
        elif spec.asset_type == "scene-preset":
            _find_library_asset(
                project_library.library.scene_presets,
                spec.asset_id,
                spec.asset_type,
                library_id,
            )
            options = dataclasses.replace(
                options,
                scene_preset_id=ScenePresetId(spec.asset_id),
                camera_preset_id=None,
                lighting_preset_id=None,
                camera_override=None,
            )
            scene = _generated_single_object_scene(
                model_reference,
                material_id,
                options,
            )
        else:
            raise BricklibApplicationError(
                f"Generated-object preview is not supported for {spec.asset_type!r}"
            )

        return render_app._render_scene_to_file(
            scene, options, spec.output_file, spec.renderer_config
        )

    def inspect_brick_geometry_parts(
        self,
        library_id: str | AssetLibraryReferenceId,
        brick_geometry_id: str | BrickGeometryId,
    ):
        """
        Inspect the model parts exposed by one brick geometry asset.
        """
        library_id = _asset_library_reference_id(library_id)
        brick_geometry_id = _brick_geometry_id(brick_geometry_id)
        project_library = _get_project_library(self.registry, library_id)
        brick_geometry = next(
            (
                item
                for item in project_library.library.brick_geometries
                if item.id == brick_geometry_id
            ),
            None,
        )
        if brick_geometry is None:
            raise BricklibApplicationError(
                f"Unknown brick geometry {brick_geometry_id.value!r} "
                f"in asset library {library_id.value!r}"
            )

        from bricklib_core.models.reference import FileModelReference  # noqa: PLC0415
        from bricklib_rendering_pyrender.model_inspection.trimesh import (  # noqa: PLC0415
            TrimeshModelInspector,
        )

        return TrimeshModelInspector(self.project_dir).inspect(
            FileModelReference(brick_geometry.filename)
        )

    def render_connection(self, spec: RenderConnectionSpec) -> RenderFileResult:
        """
        Render two materialized bricks in their connected placement.
        """
        state, instantiator = self._make_connected_state(spec)
        scene = self._build_scene(state, instantiator, spec.options)
        from bricklib_application.engines import resolve

        return self._render_scene_to_file(
            scene,
            spec.options,
            spec.output_file,
            resolve(self, "connection", role="export"),
        )

    def render_enactment(self, spec: RenderEnactmentSpec) -> RenderFileResult:
        """
        Render a selected step of an explicit connection enactment.
        """
        state, instantiator = self._make_enacted_state(spec)
        scene = self._build_scene(state, instantiator, spec.options)
        from bricklib_application.engines import resolve

        return self._render_scene_to_file(
            scene,
            spec.options,
            spec.output_file,
            resolve(self, "enactment", role="export"),
        )

    def render_all(self, spec: RenderAllSpec) -> tuple[RenderFileResult, ...]:
        """
        Render every materialized brick in the project.
        """
        materialized_counts: dict[MaterializedBrickId, int] = {}
        for project_library in self.registry.asset_libraries:
            for materialized_brick in project_library.library.materialized_bricks:
                materialized_counts[materialized_brick.id] = (
                    materialized_counts.get(materialized_brick.id, 0) + 1
                )

        results = []
        for project_library in self.registry.asset_libraries:
            for materialized_brick in project_library.library.materialized_bricks:
                reference = ResolvedMaterializedBrickReference(
                    library_reference_id=project_library.reference.id,
                    materialized_brick_id=materialized_brick.id,
                )
                reference_name = materialized_brick_reference_name(reference)
                output_stem = _render_all_output_stem(
                    reference,
                    materialized_counts,
                )
                results.append(
                    self.render_brick(
                        RenderBrickSpec(
                            materialized_brick_id=reference_name,
                            output_file=spec.output_dir / f"{output_stem}.png",
                            options=spec.options,
                        )
                    )
                )

        return tuple(results)

    def _make_processor_with_brick(
        self,
        materialized_brick_id,
        brick_instance_id: BrickInstanceId,
    ) -> tuple[AssemblyState, ProjectBrickInstantiator]:
        state = AssemblyState.empty()
        processor = AssemblyGeometryProcessor(state)
        processor.initialize_subassembly(_MAIN_SUBASSEMBLY_ID)
        instantiator = ProjectBrickInstantiator(self.registry)
        instance = instantiator.instantiate(materialized_brick_id, brick_instance_id)
        processor.register_brick(instance)
        processor.place_brick(
            brick_instance_id,
            AbsolutePlacement(_MAIN_SUBASSEMBLY_ID, _identity_transform()),
        )
        return state, instantiator

    def _make_connected_state(
        self,
        spec: RenderConnectionSpec,
    ) -> tuple[AssemblyState, ProjectBrickInstantiator]:
        state, processor, instantiator = self._make_pair_processor(spec)
        processor.place_brick(
            _MOVING_INSTANCE_ID,
            ConnectedPlacement(
                moving_connection_name=spec.moving.connection_name,
                reference=BrickConnectionReference(
                    _BASE_INSTANCE_ID,
                    spec.base.connection_name,
                ),
                rotation=spec.rotation,
            ),
        )
        return state, instantiator

    def _make_enacted_state(
        self,
        spec: RenderEnactmentSpec,
    ) -> tuple[AssemblyState, ProjectBrickInstantiator]:
        state, processor, instantiator = self._make_pair_processor(spec)
        processor.place_brick(
            _MOVING_INSTANCE_ID,
            EnactedConnectedPlacement(
                enactment_id=_ENACTMENT_ID,
                moving_connection_name=spec.moving.connection_name,
                reference=BrickConnectionReference(
                    _BASE_INSTANCE_ID,
                    spec.base.connection_name,
                ),
                rotation=spec.rotation,
            ),
        )
        for _ in range(spec.step_index):
            processor.continue_enactment(_ENACTMENT_ID)

        return state, instantiator

    def _make_pair_processor(
        self,
        spec: RenderConnectionSpec | RenderEnactmentSpec,
    ) -> tuple[
        AssemblyState,
        AssemblyGeometryProcessor,
        ProjectBrickInstantiator,
    ]:
        state = AssemblyState.empty()
        processor = AssemblyGeometryProcessor(state)
        processor.initialize_subassembly(_MAIN_SUBASSEMBLY_ID)
        instantiator = ProjectBrickInstantiator(self.registry)

        base = instantiator.instantiate(
            self._resolve_materialized_brick(spec.base.materialized_brick_id),
            _BASE_INSTANCE_ID,
        )
        moving = instantiator.instantiate(
            self._resolve_materialized_brick(spec.moving.materialized_brick_id),
            _MOVING_INSTANCE_ID,
        )
        processor.register_brick(base)
        processor.register_brick(moving)
        processor.place_brick(
            _BASE_INSTANCE_ID,
            AbsolutePlacement(_MAIN_SUBASSEMBLY_ID, _identity_transform()),
        )
        return state, processor, instantiator

    def _resolve_materialized_brick(
        self,
        materialized_brick_id: str | MaterializedBrickId,
    ) -> ResolvedMaterializedBrickReference:
        return ProjectAssetResolver(self.registry).resolve_materialized_brick(
            materialized_brick_id
        )

    def _build_scene(
        self,
        state: AssemblyState,
        instantiator: ProjectBrickInstantiator,
        options: ApplicationRenderOptions,
    ) -> RenderScene:
        scene = AssemblyRenderSceneBuilder().build_scene(
            state,
            AssemblyRenderSceneSpec(
                background=options.background,
                render_references=instantiator.get_render_references(),
            ),
        )
        if options.object_transform is None:
            return scene

        preprocessor = TransformationPreprocessor()
        return dataclasses.replace(
            scene,
            objects=tuple(
                dataclasses.replace(
                    render_object,
                    transform=preprocessor.compose(
                        render_object.transform,
                        options.object_transform,
                    ),
                )
                for render_object in scene.objects
            ),
        )

    def _render_scene_to_file(
        self,
        scene: RenderScene,
        options: ApplicationRenderOptions,
        output_file: Path,
        config: Configuration = DEFAULT_RENDERER,
    ) -> RenderFileResult:
        request = self._build_request(scene, options)
        result = self.renderer_for_config(config).render(request)
        output_file.parent.mkdir(parents=True, exist_ok=True)
        output_file.write_bytes(result.image)
        return RenderFileResult(
            output_file=output_file,
            mime_type=result.mime_type,
            pixel_size=result.pixel_size,
            physical_size=result.physical_size,
            resolution=result.resolution,
        )

    def _build_request(
        self,
        scene: RenderScene,
        options: ApplicationRenderOptions,
    ) -> RenderRequest:
        return ProjectRenderRequestBuilder(
            ProjectScenePresetFactory(
                ProjectScenePresetResolver(self.registry.asset_library)
            )
        ).build_request(
            ProjectRenderRequestSpec(
                scene=scene,
                scene_preset=ProjectScenePresetSpec(
                    scene_preset_id=options.scene_preset_id,
                    camera_preset_id=options.camera_preset_id,
                    lighting_preset_id=options.lighting_preset_id,
                    camera_override=options.camera_override,
                ),
                output=options.output,
                framing=options.framing,
            )
        )

    def renderer_for_config(self, config: Configuration) -> Renderer:
        """Choose a still renderer per request without changing interactive sessions."""
        from bricklib_application.engines import create_renderer

        return create_renderer(self._renderer_instance(), config)

    def _renderer_instance(self) -> Renderer:
        # A draft swaps in a registry with its own material library.
        if self._renderer is None or self.registry is not self._renderer_registry:
            self._renderer = self._renderer_factory(self.project_dir, self.registry)
            self._renderer_registry = self.registry

        return self._renderer

    def _make_manual_interpreter(
        self,
        manual_style_id=None,
        *,
        mode: ManualBrickReferenceMode = ManualBrickReferenceMode.GLOBAL,
        current_set_id: BrickSetId | None = None,
    ) -> ManualDslInterpreter:
        settings = (
            ProjectManualStyleResolver(self.registry, self.project_dir)
            .resolve(manual_style_id)
            .plan_settings
            if manual_style_id is not None or self.registry.manual_styles
            else None
        )
        return ManualDslInterpreter(
            policies=self.registry.policies,
            formula_evaluator=ProjectFormulaEvaluator(
                list(self.registry.asset_library.variable_definitions)
            ),
            brick_reference_resolver=self._manual_brick_reference_resolver(
                mode=mode,
                current_set_id=current_set_id.value if current_set_id else None,
            ),
            **({"settings": settings} if settings is not None else {}),
        )

    def _manual_brick_reference_resolver(
        self,
        *,
        mode: ManualBrickReferenceMode,
        current_set_id: str | None = None,
    ) -> ManualBrickReferenceResolver:
        return ManualBrickReferenceResolver(
            asset_resolver=ProjectAssetResolver(self.registry),
            mode=mode,
            current_set_id=current_set_id,
            sets={
                set_.id.value: ManualSetBrickReferences(
                    set_id=set_.id.value,
                    aliases={
                        brick.alias.value: brick.materialized_brick_id
                        for brick in set_.bricks
                    },
                )
                for set_ in self.registry.sets
            },
        )

    def _get_set(self, brick_set_id: BrickSetId):
        for set_ in self.registry.sets:
            if set_.id == brick_set_id:
                return set_

        raise BricklibApplicationError(f"Unknown brick set {brick_set_id.value!r}")

    def _get_manual_definition(self, manual_id: ManualId) -> ManualDefinition:
        for manual in self.registry.manuals:
            if manual.id == manual_id:
                return manual
        for set_ in self.registry.sets:
            for manual in set_.manuals:
                if manual.id == manual_id:
                    return manual
        raise BricklibApplicationError(f"Unknown manual {manual_id.value!r}")

    def _get_manual_style_definition(self, manual_style_id: ManualStyleId):
        for manual_style in self.registry.manual_styles:
            if manual_style.id == manual_style_id:
                return manual_style
        raise BricklibApplicationError(
            f"Unknown manual style {manual_style_id.value!r}"
        )

    def _load_manual_animation_style(
        self,
        style_id: ManualAnimationStyleId,
    ):
        definition = self._get_manual_animation_style_definition(style_id)
        source_file = self._resolve_project_file(definition.path)
        style = ManualAnimationStyleLoader().load(source_file)
        if style.id != definition.id:
            raise BricklibApplicationError(
                f"Manual animation style file {definition.path} declares ID "
                f"{style.id.value!r}, expected {definition.id.value!r}"
            )
        if style.manual_style_id is not None:
            self._get_manual_style_definition(style.manual_style_id)
        return style

    def _get_manual_animation_style_definition(
        self,
        style_id: ManualAnimationStyleId,
    ):
        for style in self.registry.manual_animation_styles:
            if style.id == style_id:
                return style
        raise BricklibApplicationError(
            f"Unknown manual animation style {style_id.value!r}"
        )

    def _get_document_definition(
        self,
        document_id: DocumentId,
        brick_set_id: BrickSetId | None,
    ):
        if brick_set_id is not None:
            documents = self._get_set(brick_set_id).documents
        else:
            documents = self.registry.documents

        for document in documents:
            if document.id == document_id:
                return document

        raise BricklibApplicationError(f"Unknown document {document_id.value!r}")

    def _load_document_config(self, definition):
        source_file = self._resolve_project_file(definition.path)
        document_config = DocumentConfigLoader().load(source_file)
        if document_config.id != definition.id:
            raise BricklibApplicationError(
                f"Document file {definition.path} declares ID "
                f"{document_config.id.value!r}, expected {definition.id.value!r}"
            )
        return document_config

    def _load_resolved_document_config(self, definition):
        document_config = self._load_document_config(definition)
        return dataclasses.replace(
            document_config,
            spec=self._resolve_document_page_setup(document_config.spec),
        )

    def _load_document_draft_config(self, document_id: DocumentId, content: str):
        data = yaml.safe_load(content)
        if not isinstance(data, dict):
            raise BricklibApplicationError("Document YAML must contain a mapping")
        document_config = DocumentConfigSchema().load(data)
        if document_config.id != document_id:
            raise BricklibApplicationError(
                f"Document draft declares ID {document_config.id.value!r}, "
                f"expected {document_id.value!r}"
            )
        return document_config

    def _build_document_draft(
        self,
        *,
        document_id: DocumentId,
        content: str,
        brick_set_id: BrickSetId | None,
        compiled_manuals_base_dir: Path | None,
        manual_compilation_mode: ManualCompilationMode,
        progress_reporter: DocumentProgressReporter,
    ):
        document_config = self._load_document_draft_config(document_id, content)
        resolved_config = dataclasses.replace(
            document_config,
            spec=self._resolve_document_page_setup(document_config.spec),
        )
        document = self._make_paged_document_builder(
            brick_set_id,
            build_options=DocumentBuildOptions(
                compiled_manuals_base_dir=self._compiled_manuals_base_dir(
                    compiled_manuals_base_dir
                ),
                manual_compilation_mode=manual_compilation_mode,
            ),
        ).build(
            BuildPagedDocumentRequest(
                resolved_config.spec,
                current_set_id=(
                    brick_set_id.value if brick_set_id is not None else None
                ),
                progress_reporter=progress_reporter,
            )
        )
        return document_config, resolved_config, document

    def _resolve_document_page_setup(self, spec):
        if spec.page_setup is not None:
            return spec
        page_format = self._load_page_format(spec.page_format_id)
        return dataclasses.replace(
            spec,
            page_setup=page_format.to_page_setup(),
            page_format_id=None,
        )

    def _validate_document_page_format(self, spec) -> None:
        if spec.page_setup is not None:
            return
        self._load_page_format(spec.page_format_id)

    def _load_page_format(self, page_format_id):
        definition = self._get_page_format_definition(page_format_id)
        source_file = self._resolve_project_file(definition.path)
        page_format = PageFormatConfigLoader().load(source_file)
        if page_format.id != definition.id:
            raise BricklibApplicationError(
                f"Page format file {definition.path} declares ID "
                f"{page_format.id.value!r}, expected {definition.id.value!r}"
            )
        return page_format

    def _get_page_format_definition(self, page_format_id):
        for page_format in self.registry.page_formats:
            if page_format.id == page_format_id:
                return page_format

        raise BricklibApplicationError(f"Unknown page format {page_format_id.value!r}")

    def _resolve_document_export(
        self,
        spec: RenderDocumentSpec,
    ) -> tuple[DocumentOutputFormat, ResolvedPdfExportProfile | None]:
        return self._resolve_document_export_choice(
            document_format=spec.document_format,
            export_profile_id=spec.export_profile_id,
        )

    def _resolve_document_export_choice(
        self,
        *,
        document_format: DocumentOutputFormat | None,
        export_profile_id: DocumentExportProfileId | None,
    ) -> tuple[DocumentOutputFormat, ResolvedPdfExportProfile | None]:
        if export_profile_id is None:
            if document_format is None:
                raise BricklibApplicationError(
                    "Document render requires a document format or export profile"
                )
            return document_format, None

        profile = self._load_document_export_profile(export_profile_id)
        profile_format = DocumentOutputFormat(profile.format.value)
        if document_format is not None and document_format != profile_format:
            raise BricklibApplicationError(
                f"Export profile {profile.id.value!r} produces "
                f"{profile_format.value!r}, not {document_format.value!r}"
            )
        if isinstance(profile, PdfDocumentExportProfile):
            return profile_format, resolve_pdf_export_profile(
                profile,
                self.project_dir,
            )
        raise BricklibApplicationError(
            f"Unsupported document export-profile format {profile.format.value!r}"
        )

    def _load_document_export_profile(self, profile_id):
        definition = self._get_document_export_profile_definition(profile_id)
        source_file = self._resolve_project_file(definition.path)
        profile = DocumentExportProfileLoader().load(source_file)
        if profile.id != definition.id:
            raise BricklibApplicationError(
                f"Document export-profile file {definition.path} declares ID "
                f"{profile.id.value!r}, expected {definition.id.value!r}"
            )
        return profile

    def _get_document_export_profile_definition(self, profile_id):
        for profile in self.registry.document_export_profiles:
            if profile.id == profile_id:
                return profile
        raise BricklibApplicationError(
            f"Unknown document export profile {profile_id.value!r}"
        )

    def _load_video_export_profile(
        self,
        profile_id: VideoExportProfileId,
    ):
        definition = self._get_video_export_profile_definition(profile_id)
        source_file = self._resolve_project_file(definition.path)
        profile = VideoExportProfileLoader().load(source_file)
        if profile.id != definition.id:
            raise BricklibApplicationError(
                f"Video export-profile file {definition.path} declares ID "
                f"{profile.id.value!r}, expected {definition.id.value!r}"
            )
        return profile

    def _get_video_export_profile_definition(
        self,
        profile_id: VideoExportProfileId,
    ):
        for profile in self.registry.video_export_profiles:
            if profile.id == profile_id:
                return profile
        raise BricklibApplicationError(
            f"Unknown video export profile {profile_id.value!r}"
        )

    def _for_rendering(self, context):
        """Keep an incoming selection or establish one for direct application use."""
        from bricklib_application.engines import operation

        return self if self.registry.render_operation else operation(self, context)

    def _make_paged_document_builder(
        self,
        brick_set_id: BrickSetId | None,
        build_options: DocumentBuildOptions | None = None,
    ) -> PagedDocumentBuilder:
        app = self._for_rendering("document")
        return PagedDocumentBuilder(
            DocumentSourceResolver(
                project_dir=self.project_dir,
                manual_compiler=_ApplicationManualCompilerService(
                    app,
                    brick_set_id,
                ),
                freshness_checker=_ProjectManualFreshnessChecker(
                    app,
                    brick_set_id,
                ),
                build_options=build_options,
            ),
            inventory_resolver=_ApplicationInventoryContentResolver(app),
        )

    def _make_video_build_service(self) -> ProjectVideoBuildService:
        return ProjectVideoBuildService(
            self.project_dir,
            self._for_rendering("video").registry,
            renderer_factory=self._renderer_factory,
            cache_root_dir=self.cache_root_dir,
        )

    def _validate_document_config_paths(self, spec) -> None:
        for section in spec.sections:
            if isinstance(section, LayeredPageSection):
                for layer in section.layers:
                    if isinstance(layer, ImageLayerSpec):
                        self._resolve_safe_project_file(layer.path).read_bytes()
                continue

            if not isinstance(section, GallerySection):
                continue

            source = section.source
            if isinstance(source, ImageDirectorySource):
                path = self._resolve_safe_project_file(source.path)
                if not path.is_dir():
                    raise BricklibApplicationError(f"Image directory not found: {path}")
            elif isinstance(source, ImageListSource):
                for path in source.paths:
                    self._resolve_safe_project_file(path).read_bytes()

    def _compiled_manuals_base_dir(self, override: Path | None) -> Path:
        if override is not None:
            return Path(override)
        return self.project_manuals_cache_dir()

    def _resolve_project_file(self, path: Path) -> Path:
        if path.is_absolute():
            return path

        return self.project_dir / path

    def _resolve_safe_project_file(self, path: Path) -> Path:
        if path.is_absolute() or ".." in path.parts:
            raise BricklibApplicationError(
                f"Document paths must be project-relative and cannot escape: {path}"
            )
        resolved = self.project_dir / path
        if not resolved.exists():
            raise BricklibApplicationError(f"Document path does not exist: {path}")
        return resolved

    def _project_relative_name(self, path: Path) -> str:
        try:
            return str(path.resolve().relative_to(self.project_dir.resolve()))
        except ValueError:
            return str(path)


def _asset_library_reference_id(
    value: str | AssetLibraryReferenceId,
) -> AssetLibraryReferenceId:
    if isinstance(value, AssetLibraryReferenceId):
        return value
    return AssetLibraryReferenceId(value)


def _brick_geometry_id(value: str | BrickGeometryId) -> BrickGeometryId:
    if isinstance(value, BrickGeometryId):
        return value
    return BrickGeometryId(value)


def _get_project_library(
    registry: Project,
    library_id: AssetLibraryReferenceId,
) -> ProjectAssetLibrary:
    for project_library in registry.asset_libraries:
        if project_library.reference.id == library_id:
            return project_library
    raise BricklibApplicationError(f"Unknown asset library {library_id.value!r}")


def _find_library_asset(items, asset_id: str, asset_type: str, library_id):
    for item in items:
        if item.id.value == asset_id:
            return item
    raise BricklibApplicationError(
        f"Unknown {asset_type} {asset_id!r} in asset library {library_id.value!r}"
    )


def _evaluate_raw_transformation(
    asset_library: AssetLibrary,
    transformation: RawTransformation,
) -> Transformation:
    return GeometryEvaluator(
        ProjectFormulaEvaluator(list(asset_library.variable_definitions))
    ).evaluate_transformation(transformation)


def _generated_single_object_scene(
    model_reference: GeneratedRegularObjectModelReference,
    material_id: MaterialId,
    options: ApplicationRenderOptions,
) -> RenderScene:
    return RenderScene(
        objects=(
            RenderObject(
                id="preview-object",
                model=model_reference,
                materialization=SingleRenderMaterial(material_id),
                transform=_generated_preview_transform(_identity_transform(), options),
            ),
        ),
        background=options.background,
    )


def _generated_transform_template_scene(
    model_reference: GeneratedRegularObjectModelReference,
    material_id: MaterialId,
    transformation: Transformation,
    options: ApplicationRenderOptions,
) -> RenderScene:
    return RenderScene(
        objects=(
            RenderObject(
                id="original-object",
                model=model_reference,
                materialization=SingleRenderMaterial(material_id),
                transform=_generated_preview_transform(_identity_transform(), options),
                style=RenderStyle(emphasis=Transparent(0.5)),
            ),
            RenderObject(
                id="transformed-object",
                model=model_reference,
                materialization=SingleRenderMaterial(material_id),
                transform=_generated_preview_transform(transformation, options),
            ),
        ),
        background=options.background,
    )


def _generated_preview_transform(
    transform: Transformation,
    options: ApplicationRenderOptions,
) -> Transformation:
    if options.object_transform is None:
        return transform
    return TransformationPreprocessor().compose(transform, options.object_transform)


def _preview_geometry_material(
    color: RgbColor,
    *,
    material_id: MaterialId,
    print_layers: PrintLayers | None = None,
    opacity: float = 1.0,
) -> Material:
    return Material(
        id=material_id,
        type=MaterialType("preview"),
        vendor_info=MaterialVendorInfo(
            vendor_name=None,
            vendor_material_id=None,
            vendor_material_name=None,
        ),
        representation=MaterialRepresentation(
            color=color,
            print_layers=print_layers,
            opacity=opacity,
        ),
    )


def _port_preview_bricks(
    brick_geometry_id: BrickGeometryId,
    matches: tuple[BrickGeometryPortPreviewMatch, ...],
    brick_id: MaterializedBrickId,
    match_ids: list[MaterializedBrickId],
    preview_material: Material,
    matching_material: Material,
) -> tuple[MaterializedBrick, ...]:
    return (
        MaterializedBrick(
            id=brick_id,
            geometry_id=brick_geometry_id,
            materialization=SingleMaterial(preview_material.id),
        ),
        *(
            MaterializedBrick(
                id=match_ids[index],
                geometry_id=_brick_geometry_id(match.matching_brick_geometry_id),
                materialization=SingleMaterial(matching_material.id),
            )
            for index, match in enumerate(matches)
        ),
    )


def _preview_match_enactment_id(index: int) -> AssemblyEnactmentId:
    return AssemblyEnactmentId(f"port-preview-match-{index}")


def _with_geometry_preview_assets(
    registry: Project,
    library_id: AssetLibraryReferenceId,
    preview_material: Material,
    preview_brick: MaterializedBrick,
) -> Project:
    project_libraries = tuple(
        dataclasses.replace(
            project_library,
            library=_with_preview_brick(project_library.library, preview_brick),
        )
        if project_library.reference.id == library_id
        else project_library
        for project_library in registry.asset_libraries
    )
    return dataclasses.replace(
        registry,
        asset_library=_with_preview_material(registry.asset_library, preview_material),
        asset_libraries=project_libraries,
    )


def _with_geometry_port_preview_assets(
    registry: Project,
    library_id: AssetLibraryReferenceId,
    preview_materials: tuple[Material, ...],
    preview_bricks: tuple[MaterializedBrick, ...],
) -> Project:
    project_libraries = tuple(
        dataclasses.replace(
            project_library,
            library=_with_preview_bricks(project_library.library, preview_bricks),
        )
        if project_library.reference.id == library_id
        else project_library
        for project_library in registry.asset_libraries
    )
    asset_library = registry.asset_library
    for preview_material in preview_materials:
        asset_library = _with_preview_material(asset_library, preview_material)
    return dataclasses.replace(
        registry,
        asset_library=asset_library,
        asset_libraries=project_libraries,
    )


def _with_preview_material(asset_library, preview_material: Material):
    return dataclasses.replace(
        asset_library,
        materials=(
            *(
                material
                for material in asset_library.materials
                if material.id != preview_material.id
            ),
            preview_material,
        ),
    )


def _with_preview_bricks(
    asset_library,
    preview_bricks: tuple[MaterializedBrick, ...],
):
    preview_ids = {brick.id for brick in preview_bricks}
    return dataclasses.replace(
        asset_library,
        materialized_bricks=(
            *(
                brick
                for brick in asset_library.materialized_bricks
                if brick.id not in preview_ids
            ),
            *preview_bricks,
        ),
    )


def _with_preview_brick(asset_library, preview_brick: MaterializedBrick):
    return _with_preview_bricks(asset_library, (preview_brick,))


def _color_to_hex(color: RgbColor) -> str:
    red = _color_channel_to_hex(color.red)
    green = _color_channel_to_hex(color.green)
    blue = _color_channel_to_hex(color.blue)
    return f"#{red}{green}{blue}"


def _color_channel_to_hex(value: float) -> str:
    channel = round(max(0.0, min(1.0, value)) * 255)
    return f"{channel:02X}"


def _effective_manual_set_id(
    manual: ManualDefinition,
    requested_set_id: BrickSetId | None,
) -> BrickSetId | None:
    if requested_set_id is not None:
        return requested_set_id
    return manual.owner_set_id


def _effective_manual_reference_mode(
    requested_mode: ManualBrickReferenceMode,
    current_set_id: BrickSetId | None,
) -> ManualBrickReferenceMode:
    if requested_mode == ManualBrickReferenceMode.GLOBAL and current_set_id is not None:
        return ManualBrickReferenceMode.SET
    return requested_mode


def _make_default_renderer(project_dir: Path, registry: Project) -> Renderer:
    material_library = ProjectRenderMaterialLibraryBuilder(
        registry.asset_library
    ).build_library()

    from bricklib_rendering_pyrender.renderer import TrimeshPyrenderRenderer

    return TrimeshPyrenderRenderer(
        model_base_path=project_dir,
        material_library=material_library,
    )


def _render_all_output_stem(
    reference: ResolvedMaterializedBrickReference,
    materialized_counts: dict[MaterializedBrickId, int],
) -> str:
    if materialized_counts[reference.materialized_brick_id] > 1:
        return materialized_brick_reference_name(reference)

    return reference.materialized_brick_id.value


def _document_render_output_path(
    output_dir: Path,
    document_id: DocumentId,
    document_format: DocumentOutputFormat,
) -> Path:
    if document_format == DocumentOutputFormat.IMAGES:
        return output_dir / document_id.value
    return output_dir / f"{document_id.value}.{document_format.value}"


def _load_raster_image(path: Path) -> RasterImage:
    dependencies = import_pillow_image_composer_dependencies()
    image = dependencies.image.open(path)
    mime_type = "image/jpeg" if image.format == "JPEG" else "image/png"
    return RasterImage(
        image=path.read_bytes(),
        mime_type=mime_type,
        pixel_size=ImageSize(width_px=image.width, height_px=image.height),
    )


def _default_inventory_preview_output() -> PixelRenderOutput:
    return PixelRenderOutput(ImageSize(width_px=256, height_px=256))


def _inventory_rendering_cache_payload(options: ApplicationRenderOptions):
    return {
        "scene_preset_id": options.scene_preset_id.value,
        "output": _cache_payload_value(options.output),
        "background": _cache_payload_value(options.background),
        "framing": _cache_payload_value(options.framing),
    }


def _cache_payload_value(value):
    if value is None:
        return None
    if isinstance(value, enum.Enum):
        return value.value
    if isinstance(value, decimal.Decimal):
        return str(value)
    if isinstance(value, Path):
        return str(value)
    if dataclasses.is_dataclass(value):
        return {
            field.name: _cache_payload_value(getattr(value, field.name))
            for field in dataclasses.fields(value)
        }
    if isinstance(value, (tuple, list)):
        return [_cache_payload_value(item) for item in value]
    if isinstance(value, dict):
        return {
            str(key): _cache_payload_value(item)
            for key, item in sorted(value.items(), key=lambda entry: str(entry[0]))
        }
    return value


@dataclasses.dataclass(frozen=True)
class _ApplicationManualCompilerService(ManualCompilerService):
    """
    Manual compiler adapter used by document source resolution.
    """

    app: BricklibApplication
    brick_set_id: BrickSetId | None = None

    def compile_manual(
        self,
        reference: ManualReference,
        output_dir: Path,
        *,
        manual_style: ManualStyleReference | None = None,
        progress_reporter: ManualProgressReporter | None = None,
    ) -> None:
        """
        Compile the referenced manual through the application service.
        """
        self.app.compile_manual(
            CompileManualSpec(
                manual_id=reference.id,
                output_dir=output_dir,
                manual_style_id=(manual_style.id if manual_style is not None else None),
                brick_reference_mode=(
                    ManualBrickReferenceMode.SET
                    if self.brick_set_id is not None
                    else ManualBrickReferenceMode.GLOBAL
                ),
                current_set_id=self.brick_set_id,
                progress_reporter=(progress_reporter or NullManualProgressReporter()),
            )
        )


@dataclasses.dataclass(frozen=True)
class _ApplicationInventoryContentResolver(InventoryContentResolver):
    """
    Resolves set inventory sections through application project services.
    """

    app: BricklibApplication

    def resolve_inventory(
        self,
        section,
        *,
        current_set_id: str | None = None,
    ) -> ResolvedSectionContent:
        """
        Resolve one inventory section into rendered materialized brick previews.
        """
        if not isinstance(section, SetInventorySection):
            raise BricklibApplicationError(
                f"Unsupported inventory section {type(section).__name__}"
            )
        set_id = section.set_id or current_set_id
        if set_id is None:
            raise BricklibApplicationError(
                "Set inventory section requires set_id or a current set context"
            )
        brick_set = self.app._get_set(BrickSetId(set_id))
        counts: dict[str, int] = {}
        resolver = ProjectAssetResolver(self.app.registry)
        references: dict[str, str] = {}
        for brick in brick_set.bricks:
            key = resolver.resolve_materialized_brick(
                brick.materialized_brick_id
            ).qualified_name
            reference = references.setdefault(key, brick.materialized_brick_id)
            quantity = brick.count + (
                brick.extra_count if section.include_extras else 0
            )
            counts[reference] = counts.get(reference, 0) + quantity

        return ResolvedSectionContent(
            inventory_items=tuple(
                ResolvedInventoryItem(
                    materialized_brick_id=materialized_brick_id,
                    count=counts[materialized_brick_id],
                    image=self._render_inventory_preview(
                        section,
                        materialized_brick_id,
                    ),
                    label=materialized_brick_id,
                )
                for materialized_brick_id, quantity in counts.items()
                if quantity
            )
        )

    def _render_inventory_preview(
        self,
        section: SetInventorySection,
        materialized_brick_id: str,
    ) -> RasterImage:
        options = self._preview_render_options(section)
        output_file = self._preview_output_file(materialized_brick_id, options)
        if not output_file.is_file():
            self.app.render_brick(
                RenderBrickSpec(
                    materialized_brick_id=materialized_brick_id,
                    renderer_config=self._inventory_renderer(),
                    output_file=output_file,
                    options=options,
                )
            )
        return _load_raster_image(output_file)

    def _inventory_renderer(self):
        from bricklib_application.engines import resolve

        return resolve(self.app, "document", role="export")

    def _preview_render_options(
        self,
        section: SetInventorySection,
    ) -> ApplicationRenderOptions:
        from bricklib_workspace.project.studio import operation_scene

        rendering = section.rendering
        return ApplicationRenderOptions(
            scene_preset_id=rendering.scene_preset_id
            or operation_scene(self.app.registry, "document")
            or self.app.get_default_scene_preset_id(),
            output=rendering.output or _default_inventory_preview_output(),
            background=rendering.background or RgbaColor(1.0, 1.0, 1.0, 0.0),
            framing=rendering.framing
            or FitCameraFraming(
                target=FrameVisibleObjects(),
                margin_ratio=0.08,
            ),
        )

    def _preview_output_file(
        self,
        materialized_brick_id: str,
        options: ApplicationRenderOptions,
    ) -> Path:
        payload = {
            "version": 3,
            "materialized_brick_id": materialized_brick_id,
            "renderer": self._inventory_renderer().payload(),
            "rendering": _inventory_rendering_cache_payload(options),
        }
        digest = hashlib.sha256(
            json.dumps(payload, sort_keys=True).encode("utf-8")
        ).hexdigest()
        cache_dir = self.app.project_documents_cache_dir()
        return cache_dir / "inventory-previews" / f"{digest}.png"


@dataclasses.dataclass(frozen=True)
class _ProjectManualFreshnessChecker(ManualFreshnessChecker):
    """
    Checks compiled manuals against source and project dependency hashes.
    """

    app: BricklibApplication
    brick_set_id: BrickSetId | None = None

    def is_fresh(
        self,
        reference: ManualReference,
        manifest: CompiledManualManifest,
        *,
        manual_style: ManualStyleReference | None = None,
    ) -> bool:
        """
        Return whether source and project dependency metadata still match.
        """
        try:
            expected = self._expected_build_info(reference, manual_style=manual_style)
        except Exception:
            return False

        actual = manifest.build_info
        return (
            actual.source_name == expected.source_name
            and actual.source == expected.source
            and actual.dependencies == expected.dependencies
        )

    def _expected_build_info(
        self,
        reference: ManualReference,
        *,
        manual_style: ManualStyleReference | None = None,
    ) -> CompiledManualBuildInfo:
        manual = self.app._get_manual_definition(reference.id)
        current_set_id = _effective_manual_set_id(manual, self.brick_set_id)
        source_file = self.app._resolve_project_file(manual.path)
        source = source_file.read_text()
        document = LarkManualDslParser().parse(source)
        interpreter = self.app._make_manual_interpreter(
            manual_style.id if manual_style is not None else None,
            mode=(
                ManualBrickReferenceMode.SET
                if current_set_id is not None
                else ManualBrickReferenceMode.GLOBAL
            ),
            current_set_id=current_set_id,
        )
        plan = interpreter.interpret(document)
        return self.app._make_compiled_manual_build_info(
            source_file,
            manual.id,
            plan,
            manual_style_id=(manual_style.id if manual_style is not None else None),
            current_set_id=current_set_id,
        )


def _hash_file(path: Path) -> str:
    digest = hashlib.sha256()
    digest.update(path.read_bytes())
    return digest.hexdigest()


def _project_videos(project):
    return (
        *project.videos,
        *(video for set_ in project.sets for video in set_.videos),
    )


def _compiled_manual_output_dir(base_dir: Path, reference: ManualReference) -> Path:
    return base_dir / reference.id.value


def _identity_transform() -> Transformation:
    return Transformation(())
