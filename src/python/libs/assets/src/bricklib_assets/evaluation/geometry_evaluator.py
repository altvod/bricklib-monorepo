import dataclasses

from bricklib_assets.asset_library.brick_geometry import BrickGeometry
from bricklib_assets.asset_library.geometry.axis import RawAxis
from bricklib_assets.asset_library.geometry.frame import RawFrame
from bricklib_assets.asset_library.geometry.geometry import RawGeometry
from bricklib_assets.asset_library.geometry.point import RawPoint
from bricklib_assets.asset_library.geometry.transformation import (
    RawIdentityStep,
    RawRotationStep,
    RawTransformation,
    RawTransformationStep,
    RawTranslationStep,
)
from bricklib_assets.asset_library.geometry.vector import (
    RawDirectionVector,
    RawDistanceVector,
)
from bricklib_core.geometry.primitives.axis import Axis
from bricklib_core.geometry.primitives.frame import Frame
from bricklib_core.geometry.primitives.geometry import Geometry
from bricklib_core.geometry.primitives.point import Point
from bricklib_core.geometry.primitives.transformation import (
    IdentityStep,
    RotationStep,
    Transformation,
    TransformationStep,
    TranslationStep,
)
from bricklib_core.geometry.primitives.vector import (
    DirectionVector,
    DistanceVector,
    unit_direction,
)
from bricklib_core.models.reference import FileModelReference
from bricklib_expressions.evaluation.formula_evaluator import FormulaEvaluator
from bricklib_expressions.evaluation.quantity_resolver import QuantityResolver


@dataclasses.dataclass(frozen=True)
class GeometryEvaluator:
    """
    Converts formula-based raw geometry into evaluated geometry.
    """

    formula_evaluator: FormulaEvaluator
    quantity_resolver: QuantityResolver = dataclasses.field(
        default_factory=QuantityResolver
    )

    def evaluate(self, geometry: RawGeometry) -> Geometry:
        """
        Evaluate a raw geometry object.
        """
        if isinstance(geometry, RawPoint):
            return self.evaluate_point(geometry)

        if isinstance(geometry, RawDistanceVector):
            return self.evaluate_distance_vector(geometry)

        if isinstance(geometry, RawDirectionVector):
            return self.evaluate_direction_vector(geometry)

        if isinstance(geometry, RawAxis):
            return self.evaluate_axis(geometry)

        if isinstance(geometry, RawFrame):
            return self.evaluate_frame(geometry)

        if isinstance(geometry, RawTransformation):
            return self.evaluate_transformation(geometry)

        raise TypeError(f"Unsupported raw geometry type {type(geometry).__name__}")

    def evaluate_point(self, point: RawPoint) -> Point:
        """
        Evaluate a raw point.
        """
        return Point(
            self._evaluate_distance(point.x),
            self._evaluate_distance(point.y),
            self._evaluate_distance(point.z),
        )

    def evaluate_distance_vector(self, vector: RawDistanceVector) -> DistanceVector:
        """
        Evaluate a raw distance vector.
        """
        return DistanceVector(
            self._evaluate_distance(vector.dx),
            self._evaluate_distance(vector.dy),
            self._evaluate_distance(vector.dz),
        )

    def evaluate_direction_vector(self, vector: RawDirectionVector) -> DirectionVector:
        """
        Evaluate a raw direction vector.
        """
        return DirectionVector(
            self._evaluate_number(vector.dx),
            self._evaluate_number(vector.dy),
            self._evaluate_number(vector.dz),
        )

    def model_reference(self, geometry: BrickGeometry) -> FileModelReference:
        """Keep the build direction in file space, before the geometry offset."""
        if geometry.print_direction is None:
            return FileModelReference(
                geometry.filename, bevel_radius_mm=geometry.bevel_radius_mm
            )
        vector = self.evaluate_direction_vector(geometry.print_direction)
        direction = unit_direction(
            float(vector.dx.value), float(vector.dy.value), float(vector.dz.value)
        )
        return FileModelReference(
            geometry.filename, direction, geometry.bevel_radius_mm
        )

    def evaluate_axis(self, axis: RawAxis) -> Axis:
        """
        Evaluate a raw axis.
        """
        return Axis(
            origin=self.evaluate_point(axis.origin),
            direction=self.evaluate_direction_vector(axis.direction),
        )

    def evaluate_frame(self, frame: RawFrame) -> Frame:
        """
        Evaluate a raw frame.
        """
        return Frame(
            origin=self.evaluate_point(frame.origin),
            direction=self.evaluate_direction_vector(frame.direction),
            reference_direction=self.evaluate_direction_vector(
                frame.reference_direction
            ),
        )

    def evaluate_transformation(
        self,
        transformation: RawTransformation,
    ) -> Transformation:
        """
        Evaluate a raw transformation.
        """
        return Transformation(
            tuple(
                self.evaluate_transformation_step(step) for step in transformation.steps
            )
        )

    def evaluate_transformation_step(
        self,
        transformation: RawTransformationStep,
    ) -> TransformationStep:
        """
        Evaluate a raw transformation step.
        """
        if isinstance(transformation, RawIdentityStep):
            return IdentityStep()

        if isinstance(transformation, RawTranslationStep):
            return TranslationStep(self.evaluate_distance_vector(transformation.vector))

        if isinstance(transformation, RawRotationStep):
            return RotationStep(
                self.evaluate_axis(transformation.axis),
                self._evaluate_angle(transformation.angle),
            )

        raise TypeError(
            f"Unsupported raw transformation step type {type(transformation).__name__}"
        )

    def _evaluate_number(self, formula):
        return self.quantity_resolver.resolve_number(
            self.formula_evaluator.evaluate(formula)
        )

    def _evaluate_angle(self, formula):
        return self.quantity_resolver.resolve_angle(
            self.formula_evaluator.evaluate(formula)
        )

    def _evaluate_distance(self, formula):
        return self.quantity_resolver.resolve_distance(
            self.formula_evaluator.evaluate(formula)
        )
