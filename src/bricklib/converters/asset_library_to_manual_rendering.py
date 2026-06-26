from __future__ import annotations

import dataclasses
from pathlib import Path

from bricklib.asset_library.brick_geometry import BrickGeometry
from bricklib.asset_library.materialized_brick import MaterializedBrick
from bricklib.asset_library.model import AssetLibrary
from bricklib.converters.asset_library_to_rendering import convert_materialization
from bricklib.evaluation.geometry_evaluator import GeometryEvaluator
from bricklib.ids.asset_library import BrickGeometryId, MaterializedBrickId
from bricklib.ids.project import ManualStyleId
from bricklib.manual.output import (
    CountedBrickTypeBufferView,
    GridBufferLayout,
    HorizontalBufferLayout,
    LooseBrickBufferView,
    VerticalBufferLayout,
)
from bricklib.manual.plan.settings import ManualPlanSettings
from bricklib.manual.rendering.assets import StepRenderAsset, StepRenderAssetResolver
from bricklib.manual.rendering.config import (
    AdditionSymbolConfig,
    BufferOutputRenderConfig,
    BufferTileScaleMode,
    BufferTileStyleConfig,
    CollageBufferPresentationConfig,
    ComplexStepOutputRenderConfig,
    ComplexStepOverlayConfig,
    CountLabelConfig,
    CountLabelMode,
    FramedTilesBufferPresentationConfig,
    StepOutputRendererConfig,
    SubassemblyOutputRenderConfig,
    SubassemblyRepetitionOutputRenderConfig,
    SubassemblyRepetitionPresentation,
)
from bricklib.models.asset_reference import (
    MaterializedBrickAssetReference,
    materialized_brick_reference_id,
)
from bricklib.models.reference import FileModelReference
from bricklib.project.asset_resolver import (
    MaterializedBrickReference,
    ProjectAssetResolver,
)
from bricklib.project.formula_evaluator import ProjectFormulaEvaluator
from bricklib.project.manual_style import (
    CollageManualBufferPresentation,
    FramedTilesManualBufferPresentation,
    GridManualBufferLayout,
    HorizontalManualBufferLayout,
    ManualBufferTileScaleMode,
    ManualBufferViewDefinition,
    ManualBufferViewKind,
    ManualCollageContentFitMode,
    ManualCountLabel,
    ManualCountLabelMode,
    ManualEnvironmentOverride,
    ManualStyle,
    ManualSubassemblyRepetitionPresentation,
    VerticalManualBufferLayout,
)
from bricklib.project.model.project import Project
from bricklib.project.scene_preset_resolver import ProjectScenePresetResolver
from bricklib.rendering.composition.model import (
    CollageContentFitMode,
    FontFile,
    FontSelector,
    TextStyle,
)
from bricklib.rendering.errors import RenderingError


class StepRenderAssetResolutionError(RenderingError):
    """
    Raised when script step rendering cannot resolve a materialized brick asset.
    """


class ManualStyleResolutionError(RenderingError):
    """
    Raised when a project manual style cannot be resolved for rendering.
    """


@dataclasses.dataclass(frozen=True)
class ProjectManualStyleRuntimeConfig:
    """
    Runtime configuration resolved from one project manual style.
    """

    render_config: StepOutputRendererConfig
    plan_settings: ManualPlanSettings


class AssetLibraryStepRenderAssetResolver(StepRenderAssetResolver):
    """
    Resolves manual step render assets from a project.
    """

    def __init__(self, asset_library: AssetLibrary) -> None:
        self._geometry_evaluator = GeometryEvaluator(
            ProjectFormulaEvaluator(asset_library.variable_definitions)
        )
        self._materialized_bricks = {
            item.id: item for item in asset_library.materialized_bricks
        }
        self._brick_geometries = {
            item.id: item for item in asset_library.brick_geometries
        }

    def resolve_asset(
        self,
        materialized_brick_id: MaterializedBrickAssetReference,
    ) -> StepRenderAsset:
        """
        Resolve renderer-facing assets for one materialized brick ID.
        """
        materialized_brick_id = materialized_brick_reference_id(materialized_brick_id)
        materialized_brick = self._get_materialized_brick(materialized_brick_id)
        brick_geometry = self._get_brick_geometry(materialized_brick.geometry_id)
        return StepRenderAsset(
            model=FileModelReference(brick_geometry.filename),
            materialization=convert_materialization(materialized_brick.materialization),
            model_offset=self._geometry_evaluator.evaluate_transformation(
                brick_geometry.offset
            ),
        )

    def _get_materialized_brick(
        self,
        materialized_brick_id: MaterializedBrickId,
    ) -> MaterializedBrick:
        try:
            return self._materialized_bricks[materialized_brick_id]
        except KeyError:
            raise StepRenderAssetResolutionError(
                f"Unknown materialized brick {materialized_brick_id.value!r}"
            ) from None

    def _get_brick_geometry(self, brick_geometry_id: BrickGeometryId) -> BrickGeometry:
        try:
            return self._brick_geometries[brick_geometry_id]
        except KeyError:
            raise StepRenderAssetResolutionError(
                f"Unknown brick geometry {brick_geometry_id.value!r}"
            ) from None


class ProjectStepRenderAssetResolver(StepRenderAssetResolver):
    """
    Resolves manual step render assets from project-qualified references.
    """

    def __init__(self, registry: Project) -> None:
        self._asset_resolver = ProjectAssetResolver(registry)
        self._resolvers = {
            project_library.reference.id: AssetLibraryStepRenderAssetResolver(
                project_library.library
            )
            for project_library in registry.asset_libraries
        }

    def resolve_asset(
        self,
        materialized_brick_id: str
        | MaterializedBrickReference
        | MaterializedBrickAssetReference,
    ) -> StepRenderAsset:
        """
        Resolve renderer-facing assets for one project materialized brick reference.
        """
        reference = self._asset_resolver.resolve_materialized_brick(
            materialized_brick_id
        )
        try:
            resolver = self._resolvers[reference.library_reference_id]
        except KeyError:
            raise StepRenderAssetResolutionError(
                f"Unknown asset library {reference.library_reference_id.value!r}"
            ) from None

        return resolver.resolve_asset(reference.materialized_brick_id)


class ProjectManualStyleResolver:
    """
    Resolves project manual styles into manual runtime configuration.
    """

    def __init__(
        self,
        registry: Project,
        project_dir: str | Path | None = None,
    ) -> None:
        self._registry = registry
        self._project_dir = Path(project_dir) if project_dir is not None else None
        self._manual_styles = {item.id: item for item in registry.manual_styles}
        self._scene_resolver = ProjectScenePresetResolver(registry.asset_library)

    def resolve(
        self,
        manual_style_id: ManualStyleId | None = None,
    ) -> ProjectManualStyleRuntimeConfig:
        """
        Resolve a selected manual style, or the first configured style.
        """
        style = self._get_manual_style(manual_style_id)
        subassembly_scene_preset = self._scene_resolver.resolve_scene_preset(
            style.subassembly.scene_preset_id
        )
        buffer_scene_preset = self._scene_resolver.resolve_scene_preset(
            style.buffer.scene_preset_id or style.subassembly.scene_preset_id
        )
        repetition_scene_preset = self._scene_resolver.resolve_scene_preset(
            style.repetition.scene_preset_id or style.subassembly.scene_preset_id
        )
        buffer_background = style.buffer.tile_background or style.subassembly.background
        repetition_background = (
            style.repetition.tile_background or style.subassembly.background
        )
        repetition_collage_background = (
            style.repetition.collage_background or style.subassembly.background
        )
        subassembly_environment = self._scene_resolver.resolve_environment(
            style.subassembly.scene_preset_id,
            style.subassembly.background,
            _floor_color_override(style.subassembly.environment),
        )
        buffer_environment_override = (
            style.buffer.environment or style.subassembly.environment
        )
        buffer_environment = self._scene_resolver.resolve_environment(
            style.buffer.scene_preset_id or style.subassembly.scene_preset_id,
            buffer_background,
            _floor_color_override(buffer_environment_override),
        )
        repetition_environment_override = (
            style.repetition.environment or style.subassembly.environment
        )
        repetition_environment = self._scene_resolver.resolve_environment(
            style.repetition.scene_preset_id or style.subassembly.scene_preset_id,
            repetition_background,
            _floor_color_override(repetition_environment_override),
        )

        return ProjectManualStyleRuntimeConfig(
            render_config=StepOutputRendererConfig(
                subassembly=SubassemblyOutputRenderConfig(
                    scene_preset=subassembly_scene_preset,
                    output=style.subassembly.output,
                    background=style.subassembly.background,
                    framing=style.subassembly.framing,
                    environment=subassembly_environment,
                ),
                buffer=BufferOutputRenderConfig(
                    scene_preset=buffer_scene_preset,
                    tile_output=style.buffer.tile_output,
                    tile_background=buffer_background,
                    tile_framing=(
                        style.buffer.tile_framing
                        if style.buffer.tile_framing is not None
                        else style.subassembly.framing
                    ),
                    environment=buffer_environment,
                    tile_scale_mode=_convert_tile_scale_mode(
                        style.buffer.tile_scale_mode
                    ),
                    presentation=_convert_buffer_presentation(
                        style.buffer.presentation,
                        style.subassembly.output,
                        style.subassembly.background,
                        self._project_dir,
                    ),
                ),
                subassembly_repetition=(
                    SubassemblyRepetitionOutputRenderConfig(
                        scene_preset=repetition_scene_preset,
                        tile_output=(
                            style.repetition.tile_output or style.subassembly.output
                        ),
                        tile_background=(repetition_background),
                        presentation=_convert_repetition_presentation(
                            style.repetition.presentation
                        ),
                        hide_original=style.repetition.hide_original,
                        tile_framing=(
                            style.repetition.tile_framing
                            if style.repetition.tile_framing is not None
                            else style.subassembly.framing
                        ),
                        environment=repetition_environment,
                        collage_output=(
                            style.repetition.collage_output or style.subassembly.output
                        ),
                        collage_content_fit=_convert_collage_content_fit(
                            style.repetition.collage_content_fit
                        ),
                        collage_background=repetition_collage_background,
                        collage_padding=style.repetition.collage_padding,
                        count_label=_convert_count_label(
                            style.repetition.count_label,
                            self._project_dir,
                        ),
                        addition_symbol=AdditionSymbolConfig(
                            text=style.repetition.addition_symbol.text,
                            style=_convert_text_style(
                                style.repetition.addition_symbol.style,
                                self._project_dir,
                            ),
                        ),
                    )
                ),
                complex=ComplexStepOutputRenderConfig(
                    base_margin_ratio=style.complex.base_margin_ratio,
                    buffer_overlay=_convert_complex_overlay(
                        style.complex.buffer_overlay
                    ),
                    repetition_overlay=_convert_complex_overlay(
                        style.complex.repetition_overlay
                    ),
                ),
                default_style=style.render_style.default,
            ),
            plan_settings=ManualPlanSettings(
                default_buffer_view=_convert_buffer_view(style.buffer.view),
                new_brick_style=style.render_style.new,
                old_brick_style=style.render_style.old,
                enactment_base_style=style.render_style.enactment_base,
                enactment_moving_style=style.render_style.enactment_moving,
                allow_complex_step_results=style.complex.allow,
            ),
        )

    def _get_manual_style(self, manual_style_id: ManualStyleId | None) -> ManualStyle:
        if manual_style_id is None:
            if not self._registry.manual_styles:
                raise ManualStyleResolutionError("No manual styles are configured")
            return self._registry.manual_styles[0]

        try:
            return self._manual_styles[manual_style_id]
        except KeyError:
            raise ManualStyleResolutionError(
                f"Unknown manual style {manual_style_id.value!r}"
            ) from None


def _convert_buffer_view(view: ManualBufferViewDefinition):
    layout = _convert_buffer_layout(view)
    if view.kind == ManualBufferViewKind.LOOSE:
        return LooseBrickBufferView(layout)

    if view.kind == ManualBufferViewKind.COUNTED:
        return CountedBrickTypeBufferView(layout=layout)

    raise ManualStyleResolutionError(f"Unsupported buffer view kind {view.kind!r}")


def _floor_color_override(
    environment: ManualEnvironmentOverride | None,
):
    if environment is None or environment.floor is None:
        return None

    return environment.floor.color


def _convert_buffer_layout(view: ManualBufferViewDefinition):
    layout = view.layout
    if isinstance(layout, HorizontalManualBufferLayout):
        return HorizontalBufferLayout(spacing_px=layout.spacing_px)

    if isinstance(layout, VerticalManualBufferLayout):
        return VerticalBufferLayout(spacing_px=layout.spacing_px)

    if isinstance(layout, GridManualBufferLayout):
        return GridBufferLayout(
            columns=layout.columns,
            spacing_px=layout.spacing_px,
        )

    raise ManualStyleResolutionError(
        f"Unsupported buffer layout {type(layout).__name__}"
    )


def _convert_count_label_mode(mode: ManualCountLabelMode) -> CountLabelMode:
    if mode == ManualCountLabelMode.ALWAYS:
        return CountLabelMode.ALWAYS
    if mode == ManualCountLabelMode.ONLY_MULTIPLE:
        return CountLabelMode.ONLY_MULTIPLE

    raise ManualStyleResolutionError(f"Unsupported count label mode {mode!r}")


def _convert_repetition_presentation(
    presentation: ManualSubassemblyRepetitionPresentation,
) -> SubassemblyRepetitionPresentation:
    return SubassemblyRepetitionPresentation(presentation.value)


def _convert_count_label(
    count_label: ManualCountLabel,
    project_dir: Path | None,
) -> CountLabelConfig:
    return CountLabelConfig(
        mode=_convert_count_label_mode(count_label.mode),
        style=_convert_text_style(count_label.style, project_dir),
        placement=count_label.placement,
    )


def _convert_buffer_presentation(
    presentation,
    default_output,
    default_background,
    project_dir: Path | None,
):
    if isinstance(presentation, CollageManualBufferPresentation):
        return CollageBufferPresentationConfig(
            collage_output=presentation.collage_output or default_output,
            collage_content_fit=_convert_collage_content_fit(
                presentation.collage_content_fit
            ),
            collage_background=presentation.collage_background or default_background,
            collage_padding=presentation.collage_padding,
            count_label=_convert_count_label(presentation.count_label, project_dir),
        )

    if isinstance(presentation, FramedTilesManualBufferPresentation):
        return FramedTilesBufferPresentationConfig(
            tile=BufferTileStyleConfig(frame=presentation.tile.frame),
            collage_output=presentation.collage_output or default_output,
            collage_content_fit=_convert_collage_content_fit(
                presentation.collage_content_fit
            ),
            collage_background=presentation.collage_background or default_background,
            collage_padding=presentation.collage_padding,
            count_label=_convert_count_label(presentation.count_label, project_dir),
        )

    raise ManualStyleResolutionError(
        f"Unsupported buffer presentation {type(presentation).__name__}"
    )


def _convert_complex_overlay(overlay) -> ComplexStepOverlayConfig:
    return ComplexStepOverlayConfig(
        placement=overlay.placement,
        scale=overlay.scale,
        aspect_ratio=overlay.aspect_ratio,
        frame=overlay.frame,
    )


def _convert_text_style(style: TextStyle, project_dir: Path | None) -> TextStyle:
    return TextStyle(
        color=style.color,
        font_size_px=style.font_size_px,
        font=_resolve_font(style.font, project_dir),
    )


def _resolve_font(font: FontSelector, project_dir: Path | None) -> FontSelector:
    if not isinstance(font, FontFile):
        return font

    font_path = Path(font.path).expanduser()
    if font_path.is_absolute() or project_dir is None:
        return FontFile(str(font_path))

    return FontFile(str((project_dir / font_path).resolve()))


def _convert_tile_scale_mode(mode: ManualBufferTileScaleMode) -> BufferTileScaleMode:
    if mode == ManualBufferTileScaleMode.FIT_EACH:
        return BufferTileScaleMode.FIT_EACH
    if mode == ManualBufferTileScaleMode.SAME_SCALE_STEP:
        return BufferTileScaleMode.SAME_SCALE_STEP

    raise ManualStyleResolutionError(f"Unsupported buffer tile scale mode {mode!r}")


def _convert_collage_content_fit(
    mode: ManualCollageContentFitMode,
) -> CollageContentFitMode:
    if mode == ManualCollageContentFitMode.NONE:
        return CollageContentFitMode.NONE
    if mode == ManualCollageContentFitMode.SHRINK_TO_FIT:
        return CollageContentFitMode.SHRINK_TO_FIT
    if mode == ManualCollageContentFitMode.FIT_TO_CANVAS:
        return CollageContentFitMode.FIT_TO_CANVAS

    raise ManualStyleResolutionError(f"Unsupported collage content fit mode {mode!r}")
