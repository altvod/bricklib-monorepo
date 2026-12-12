import unittest

from bricklib_assembly.connection import AssemblyRotationSymmetry
from bricklib_assembly.connection_rotation import ConnectionRotation
from bricklib_assembly.placement import BrickPlacement
from bricklib_assets.asset_library.connection import RotationSymmetry
from bricklib_assets.asset_library.geometry.geometry import RawGeometry
from bricklib_assets.asset_library.geometry.transformation import (
    RawTransformation,
    RawTransformationStep,
)
from bricklib_assets.asset_library.materialization import Materialization
from bricklib_assets.asset_library.rendering import CameraDefinition, LightDefinition
from bricklib_core.geometry.primitives.geometry import Geometry
from bricklib_core.geometry.primitives.transformation import (
    Transformation,
    TransformationStep,
)
from bricklib_expressions.evaluation.nodes import FormulaNode
from bricklib_manuals.compilation.store import (
    CompiledManualStore,
    CompiledManualWriteSession,
)
from bricklib_manuals.dsl.ast import (
    Expression,
    FunctionArgument,
    ManualDslNode,
    Statement,
)
from bricklib_manuals.dsl.parser.base import ManualDslParser
from bricklib_manuals.id_generation import (
    ManualHandleGenerator,
)
from bricklib_manuals.interpreter.values import ManualDslValue
from bricklib_manuals.output import BufferLayout, BufferView, StepOutput
from bricklib_manuals.plan.output import ManualStepOutputSpec
from bricklib_manuals.references import BrickReference
from bricklib_manuals.rendering.assets import StepRenderAssetResolver
from bricklib_manuals.rendering.renderer import StepOutputRenderer
from bricklib_manuals.requests import ManualProcessorRequest, StepOutputRequest
from bricklib_rendering.composition.composer import ImageComposer
from bricklib_rendering.composition.model import (
    CollageLayout,
    FontSelector,
    ImageAnchor,
    ImageAnnotation,
    TextAnchor,
)
from bricklib_rendering.materialization import RenderMaterialization
from bricklib_rendering.scene import Emphasis
from bricklib_video.build import VideoFrameFileWriter
from bricklib_video.encoding import VideoEncoder
from bricklib_video.ffmpeg import FfmpegCommandRunner
from bricklib_video.model import VideoClip, VideoLayer
from bricklib_video.rendering import (
    VideoFrameComposer,
    VideoFrameLayer,
    VideoFramePreRenderer,
)
from bricklib_workspace.manual.plan.actions import ManualStepAction
from bricklib_workspace.project.manual_style import (
    ManualBufferLayoutDefinition,
    ManualFramedTileLayoutDefinition,
)


class PolymorphicBasesTest(unittest.TestCase):
    def test_marker_base_classes_are_abstract(self) -> None:
        for base_type in (
            BrickPlacement,
            ConnectionRotation,
            FormulaNode,
            Geometry,
            RawGeometry,
            RawTransformation,
            RawTransformationStep,
            Materialization,
            RotationSymmetry,
            CameraDefinition,
            LightDefinition,
            Transformation,
            TransformationStep,
            AssemblyRotationSymmetry,
            RenderMaterialization,
            Emphasis,
            BrickReference,
            StepOutput,
            BufferLayout,
            BufferView,
            ManualProcessorRequest,
            StepOutputRequest,
            ManualHandleGenerator,
            ImageComposer,
            ImageAnchor,
            TextAnchor,
            FontSelector,
            ImageAnnotation,
            CollageLayout,
            StepRenderAssetResolver,
            StepOutputRenderer,
            ManualStepAction,
            ManualStepOutputSpec,
            ManualDslNode,
            Statement,
            Expression,
            FunctionArgument,
            ManualDslParser,
            ManualDslValue,
            CompiledManualStore,
            CompiledManualWriteSession,
            ManualBufferLayoutDefinition,
            ManualFramedTileLayoutDefinition,
            VideoEncoder,
            FfmpegCommandRunner,
            VideoFrameLayer,
            VideoFramePreRenderer,
            VideoFrameComposer,
            VideoFrameFileWriter,
            VideoClip,
            VideoLayer,
        ):
            with self.subTest(base_type=base_type.__name__):
                with self.assertRaises(TypeError):
                    base_type()
