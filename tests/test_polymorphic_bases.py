import unittest

from bricklib.assembly.connection import AssemblyRotationSymmetry
from bricklib.assembly.connection_rotation import ConnectionRotation
from bricklib.assembly.placement import BrickPlacement
from bricklib.asset_library.connection import RotationSymmetry
from bricklib.asset_library.geometry.geometry import RawGeometry
from bricklib.asset_library.geometry.transformation import (
    RawTransformation,
    RawTransformationStep,
)
from bricklib.asset_library.materialization import Materialization
from bricklib.asset_library.rendering import CameraDefinition, LightDefinition
from bricklib.evaluation.nodes import FormulaNode
from bricklib.geometry.primitives.geometry import Geometry
from bricklib.geometry.primitives.transformation import (
    Transformation,
    TransformationStep,
)
from bricklib.manual.compilation.store import (
    CompiledManualStore,
    CompiledManualWriteSession,
)
from bricklib.manual.dsl.ast import (
    Expression,
    FunctionArgument,
    ManualDslNode,
    Statement,
)
from bricklib.manual.dsl.parser.base import ManualDslParser
from bricklib.manual.id_generation import (
    ManualHandleGenerator,
)
from bricklib.manual.interpreter.values import ManualDslValue
from bricklib.manual.output import BufferLayout, BufferView, StepOutput
from bricklib.manual.plan.actions import ManualStepAction
from bricklib.manual.plan.output import ManualStepOutputSpec
from bricklib.manual.references import BrickReference
from bricklib.manual.rendering.assets import StepRenderAssetResolver
from bricklib.manual.rendering.renderer import StepOutputRenderer
from bricklib.manual.requests import ManualProcessorRequest, StepOutputRequest
from bricklib.project.manual_style import (
    ManualBufferLayoutDefinition,
    ManualFramedTileLayoutDefinition,
)
from bricklib.rendering.composition.composer import ImageComposer
from bricklib.rendering.composition.model import (
    CollageLayout,
    FontSelector,
    ImageAnchor,
    ImageAnnotation,
    TextAnchor,
)
from bricklib.rendering.materialization import RenderMaterialization
from bricklib.rendering.scene import Emphasis
from bricklib.videos.build import VideoFrameFileWriter
from bricklib.videos.encoding import VideoEncoder
from bricklib.videos.ffmpeg import FfmpegCommandRunner
from bricklib.videos.model import VideoClip, VideoLayer
from bricklib.videos.rendering import (
    VideoFrameComposer,
    VideoFrameLayer,
    VideoFramePreRenderer,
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
