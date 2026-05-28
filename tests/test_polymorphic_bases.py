import unittest

from bricklib.assembly.connection import AssemblyRotationSymmetry
from bricklib.assembly.connection_rotation import ConnectionRotation
from bricklib.assembly.placement import BrickPlacement
from bricklib.evaluation.nodes import FormulaNode
from bricklib.geometry.primitives.geometry import Geometry
from bricklib.geometry.primitives.transformation import (
    BasicTransformation,
    Transformation,
)
from bricklib.manual.id_generation import (
    AssemblyEnactmentIdGenerator,
    AssemblyPartIdGenerator,
    BrickInstanceIdGenerator,
)
from bricklib.manual.output import BufferLayout, BufferView, StepOutput
from bricklib.manual.references import BrickReference
from bricklib.manual.rendering.assets import StepRenderAssetResolver
from bricklib.manual.rendering.renderer import StepOutputRenderer
from bricklib.manual.requests import ManualProcessorRequest, StepOutputRequest
from bricklib.manual.script.actions import ManualAction
from bricklib.manual.script.output import ManualStepOutputSpec
from bricklib.registry.connection import RotationSymmetry
from bricklib.registry.geometry.geometry import RawGeometry
from bricklib.registry.geometry.transformation import (
    RawBasicTransformation,
    RawTransformation,
)
from bricklib.registry.materialization import Materialization
from bricklib.registry.rendering import CameraDefinition, LightDefinition
from bricklib.rendering.composition.composer import ImageComposer
from bricklib.rendering.composition.model import (
    CollageLayout,
    ImageAnchor,
    ImageAnnotation,
    TextAnchor,
)
from bricklib.rendering.materialization import RenderMaterialization
from bricklib.rendering.scene import Emphasis


class PolymorphicBasesTest(unittest.TestCase):
    def test_marker_base_classes_are_abstract(self) -> None:
        for base_type in (
            BrickPlacement,
            ConnectionRotation,
            FormulaNode,
            Geometry,
            RawGeometry,
            RawTransformation,
            RawBasicTransformation,
            Materialization,
            RotationSymmetry,
            CameraDefinition,
            LightDefinition,
            Transformation,
            BasicTransformation,
            AssemblyRotationSymmetry,
            RenderMaterialization,
            Emphasis,
            BrickReference,
            StepOutput,
            BufferLayout,
            BufferView,
            ManualProcessorRequest,
            StepOutputRequest,
            BrickInstanceIdGenerator,
            AssemblyPartIdGenerator,
            AssemblyEnactmentIdGenerator,
            ImageComposer,
            ImageAnchor,
            TextAnchor,
            ImageAnnotation,
            CollageLayout,
            StepRenderAssetResolver,
            StepOutputRenderer,
            ManualAction,
            ManualStepOutputSpec,
        ):
            with self.subTest(base_type=base_type.__name__):
                with self.assertRaises(TypeError):
                    base_type()
