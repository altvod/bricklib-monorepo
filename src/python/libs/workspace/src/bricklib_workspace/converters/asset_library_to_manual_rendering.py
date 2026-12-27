from __future__ import annotations

import dataclasses
from pathlib import Path

from bricklib_assets.asset_library.brick_geometry import BrickGeometry
from bricklib_assets.asset_library.materialized_brick import MaterializedBrick
from bricklib_assets.asset_library.model import AssetLibrary
from bricklib_assets.converters.asset_library_to_rendering import (
    convert_materialization,
)
from bricklib_assets.evaluation.geometry_evaluator import GeometryEvaluator
from bricklib_core.ids.asset_library import BrickGeometryId, MaterializedBrickId
from bricklib_core.ids.project import ManualStyleId
from bricklib_core.models.asset_reference import (
    MaterializedBrickAssetReference,
    materialized_brick_reference_id,
)
from bricklib_manuals.output import (
    CountedBrickTypeBufferView,
    GridBufferLayout,
    HorizontalBufferLayout,
    LooseBrickBufferView,
    VerticalBufferLayout,
)
from bricklib_manuals.plan.settings import ManualPlanSettings
from bricklib_manuals.rendering.assets import StepRenderAsset, StepRenderAssetResolver
from bricklib_manuals.rendering.config import (
    AdditionSymbolConfig,
    BufferOutputRenderConfig,
    BufferTileHorizontalAlignment,
    BufferTileScaleMode,
    BufferTileStyleConfig,
    BufferTileVerticalAlignment,
    CollageBufferPresentationConfig,
    ComplexStepOutputRenderConfig,
    ComplexStepOverlayConfig,
    CountLabelConfig,
    CountLabelMode,
    FramedTilesBufferPresentationConfig,
    GridFramedTileLayoutConfig,
    HorizontalFramedTileLayoutConfig,
    StepOutputRendererConfig,
    SubassemblyOutputRenderConfig,
    SubassemblyRepetitionOutputRenderConfig,
    SubassemblyRepetitionPresentation,
    VerticalFramedTileLayoutConfig,
)
from bricklib_rendering.composition.model import (
    CollageContentFitMode,
    FontFile,
    FontSelector,
    TextStyle,
)
from bricklib_rendering.errors import RenderingError
from bricklib_workspace.project.asset_resolver import (
    MaterializedBrickReference,
    ProjectAssetResolver,
)
from bricklib_workspace.project.formula_evaluator import ProjectFormulaEvaluator
from bricklib_workspace.project.manual_style import (
    CollageManualBufferPresentation,
    FramedTilesManualBufferPresentation,
    GridManualBufferLayout,
    GridManualFramedTileLayout,
    HorizontalManualBufferLayout,
    HorizontalManualFramedTileLayout,
    ManualBufferStyle,
    ManualBufferTileHorizontalAlignment,
    ManualBufferTileScaleMode,
    ManualBufferTileVerticalAlignment,
    ManualBufferViewDefinition,
    ManualBufferViewKind,
    ManualCollageContentFitMode,
    ManualCountLabel,
    ManualCountLabelMode,
    ManualEnvironmentOverride,
    ManualStyle,
    ManualSubassemblyRepetitionPresentation,
    ManualSubassemblyRepetitionStyle,
    VerticalManualBufferLayout,
    VerticalManualFramedTileLayout,
)
from bricklib_workspace.project.model.project import Project
from bricklib_workspace.project.scene_preset_resolver import ProjectScenePresetResolver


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
            model=self._geometry_evaluator.model_reference(brick_geometry),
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
        if style.subassembly.scene_preset_id is None:
            from bricklib_workspace.project.studio import operation_scene

            scene = operation_scene(self._registry, "manual")
            if scene is None:
                raise ValueError("No scene available for manual subassembly")
            style = dataclasses.replace(
                style,
                subassembly=dataclasses.replace(
                    style.subassembly, scene_preset_id=scene
                ),
            )
        complex_buffer_style = style.complex.buffer or style.buffer
        complex_repetition_style = style.complex.repetition or style.repetition
        subassembly_scene_preset = self._scene_resolver.resolve_scene_preset(
            style.subassembly.scene_preset_id
        )
        subassembly_environment = self._scene_resolver.resolve_environment(
            style.subassembly.scene_preset_id,
            style.subassembly.background,
            _floor_color_override(style.subassembly.environment),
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
                buffer=self._convert_buffer_style(
                    style.buffer,
                    style,
                ),
                complex_buffer=self._convert_buffer_style(
                    complex_buffer_style,
                    style,
                ),
                subassembly_repetition=self._convert_repetition_style(
                    style.repetition,
                    style,
                ),
                complex_subassembly_repetition=self._convert_repetition_style(
                    complex_repetition_style,
                    style,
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
                complex_buffer_view=_convert_buffer_view(complex_buffer_style.view),
                new_brick_style=style.render_style.new,
                old_brick_style=style.render_style.old,
                enactment_base_style=style.render_style.enactment_base,
                enactment_moving_style=style.render_style.enactment_moving,
                allow_complex_step_results=style.complex.allow,
                repetition_with_subassembly=style.complex.repetition_with_subassembly,
            ),
        )

    def _convert_buffer_style(
        self,
        buffer_style: ManualBufferStyle,
        style: ManualStyle,
    ) -> BufferOutputRenderConfig:
        scene_preset_id = (
            buffer_style.scene_preset_id or style.subassembly.scene_preset_id
        )
        scene_preset = self._scene_resolver.resolve_scene_preset(scene_preset_id)
        tile_background = buffer_style.tile_background or style.subassembly.background
        environment_override = buffer_style.environment or style.subassembly.environment
        environment = self._scene_resolver.resolve_environment(
            scene_preset_id,
            tile_background,
            _floor_color_override(environment_override),
        )
        return BufferOutputRenderConfig(
            scene_preset=scene_preset,
            tile_output=buffer_style.tile_output,
            tile_background=tile_background,
            tile_framing=(
                buffer_style.tile_framing
                if buffer_style.tile_framing is not None
                else style.subassembly.framing
            ),
            environment=environment,
            tile_scale_mode=_convert_tile_scale_mode(buffer_style.tile_scale_mode),
            presentation=_convert_buffer_presentation(
                buffer_style.presentation,
                style.subassembly.output,
                style.subassembly.background,
                self._project_dir,
            ),
        )

    def _convert_repetition_style(
        self,
        repetition_style: ManualSubassemblyRepetitionStyle,
        style: ManualStyle,
    ) -> SubassemblyRepetitionOutputRenderConfig:
        scene_preset_id = (
            repetition_style.scene_preset_id or style.subassembly.scene_preset_id
        )
        scene_preset = self._scene_resolver.resolve_scene_preset(scene_preset_id)
        tile_background = (
            repetition_style.tile_background or style.subassembly.background
        )
        collage_background = (
            repetition_style.collage_background or style.subassembly.background
        )
        environment_override = (
            repetition_style.environment or style.subassembly.environment
        )
        environment = self._scene_resolver.resolve_environment(
            scene_preset_id,
            tile_background,
            _floor_color_override(environment_override),
        )
        return SubassemblyRepetitionOutputRenderConfig(
            scene_preset=scene_preset,
            tile_output=repetition_style.tile_output or style.subassembly.output,
            tile_background=tile_background,
            presentation=_convert_repetition_presentation(
                repetition_style.presentation
            ),
            hide_original=repetition_style.hide_original,
            tile_framing=(
                repetition_style.tile_framing
                if repetition_style.tile_framing is not None
                else style.subassembly.framing
            ),
            frame=repetition_style.frame,
            environment=environment,
            collage_output=repetition_style.collage_output or style.subassembly.output,
            collage_content_fit=_convert_collage_content_fit(
                repetition_style.collage_content_fit
            ),
            collage_background=collage_background,
            collage_padding=repetition_style.collage_padding,
            count_label=_convert_count_label(
                repetition_style.count_label,
                self._project_dir,
            ),
            addition_symbol=AdditionSymbolConfig(
                text=repetition_style.addition_symbol.text,
                style=_convert_text_style(
                    repetition_style.addition_symbol.style,
                    self._project_dir,
                ),
            ),
        )

    def _get_manual_style(self, manual_style_id: ManualStyleId | None) -> ManualStyle:
        if manual_style_id is None:
            if not self._registry.manual_styles:
                raise ManualStyleResolutionError("No manual styles are configured")
            return self._registry.manual_styles[0].style

        try:
            return self._manual_styles[manual_style_id].style
        except KeyError:
            raise ManualStyleResolutionError(
                f"Unknown manual style {manual_style_id.value!r}"
            ) from None


def _convert_buffer_view(view: ManualBufferViewDefinition):
    if view.kind == ManualBufferViewKind.LOOSE:
        return LooseBrickBufferView()

    if view.kind == ManualBufferViewKind.COUNTED:
        return CountedBrickTypeBufferView()

    raise ManualStyleResolutionError(f"Unsupported buffer view kind {view.kind!r}")


def _floor_color_override(
    environment: ManualEnvironmentOverride | None,
):
    if environment is None or environment.floor is None:
        return None

    return environment.floor.color


def _convert_buffer_layout(layout):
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
            layout=_convert_buffer_layout(presentation.layout),
            frame=presentation.frame,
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
            tile=BufferTileStyleConfig(
                frame=presentation.tile.frame,
            ),
            layout=_convert_framed_tile_layout(presentation.layout),
            frame=presentation.frame,
            collage_output=presentation.collage_output,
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


def _convert_framed_tile_layout(layout):
    if isinstance(layout, HorizontalManualFramedTileLayout):
        return HorizontalFramedTileLayoutConfig(
            spacing_px=layout.spacing_px,
            horizontal_alignment=_convert_tile_horizontal_alignment(
                layout.horizontal_alignment
            ),
            vertical_alignment=_convert_tile_vertical_alignment(
                layout.vertical_alignment
            ),
        )
    if isinstance(layout, VerticalManualFramedTileLayout):
        return VerticalFramedTileLayoutConfig(
            spacing_px=layout.spacing_px,
            horizontal_alignment=_convert_tile_horizontal_alignment(
                layout.horizontal_alignment
            ),
            vertical_alignment=_convert_tile_vertical_alignment(
                layout.vertical_alignment
            ),
        )
    if isinstance(layout, GridManualFramedTileLayout):
        return GridFramedTileLayoutConfig(
            spacing_px=layout.spacing_px,
            horizontal_alignment=_convert_tile_horizontal_alignment(
                layout.horizontal_alignment
            ),
            vertical_alignment=_convert_tile_vertical_alignment(
                layout.vertical_alignment
            ),
        )
    raise ManualStyleResolutionError(
        f"Unsupported framed tile layout {type(layout).__name__}"
    )


def _convert_tile_horizontal_alignment(
    alignment: ManualBufferTileHorizontalAlignment,
) -> BufferTileHorizontalAlignment:
    return BufferTileHorizontalAlignment(alignment.value)


def _convert_tile_vertical_alignment(
    alignment: ManualBufferTileVerticalAlignment,
) -> BufferTileVerticalAlignment:
    return BufferTileVerticalAlignment(alignment.value)


def _convert_complex_overlay(overlay) -> ComplexStepOverlayConfig:
    return ComplexStepOverlayConfig(
        placement=overlay.placement,
        scale=overlay.scale,
        aspect_ratio=overlay.aspect_ratio,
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
