import dataclasses

from bricklib.asset_library.geometry.axis import RawAxis
from bricklib.asset_library.geometry.geometry import RawGeometry
from bricklib.asset_library.geometry.point import RawPoint
from bricklib.asset_library.geometry.transformation import (
    RawBasicTransformation,
    RawComplexTransformation,
    RawNullTransformation,
    RawRotation,
    RawTransformation,
    RawTranslation,
)
from bricklib.asset_library.geometry.vector import RawDirectionVector, RawDistanceVector
from bricklib.evaluation.formula_evaluator import FormulaEvaluator
from bricklib.evaluation.quantity_resolver import QuantityResolver
from bricklib.geometry.primitives.axis import Axis
from bricklib.geometry.primitives.geometry import Geometry
from bricklib.geometry.primitives.point import Point
from bricklib.geometry.primitives.transformation import (
    BasicTransformation,
    ComplexTransformation,
    NullTransformation,
    Rotation,
    Transformation,
    Translation,
)
from bricklib.geometry.primitives.vector import DirectionVector, DistanceVector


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

    def evaluate_axis(self, axis: RawAxis) -> Axis:
        """
        Evaluate a raw axis.
        """
        return Axis(
            origin=self.evaluate_point(axis.origin),
            direction=self.evaluate_direction_vector(axis.direction),
        )

    def evaluate_transformation(
        self,
        transformation: RawTransformation,
    ) -> Transformation:
        """
        Evaluate a raw transformation.
        """
        if isinstance(transformation, RawNullTransformation):
            return NullTransformation()

        if isinstance(transformation, RawTranslation):
            return Translation(self.evaluate_distance_vector(transformation.vector))

        if isinstance(transformation, RawRotation):
            return Rotation(
                self.evaluate_axis(transformation.axis),
                self._evaluate_angle(transformation.angle),
            )

        if isinstance(transformation, RawComplexTransformation):
            return ComplexTransformation(
                tuple(
                    self.evaluate_basic_transformation(step)
                    for step in transformation.steps
                )
            )

        raise TypeError(
            f"Unsupported raw transformation type {type(transformation).__name__}"
        )

    def evaluate_basic_transformation(
        self,
        transformation: RawBasicTransformation,
    ) -> BasicTransformation:
        """
        Evaluate a raw basic transformation.
        """
        evaluated = self.evaluate_transformation(transformation)
        if not isinstance(evaluated, BasicTransformation):
            raise TypeError(
                "Expected raw basic transformation, got "
                f"{type(transformation).__name__}"
            )

        return evaluated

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
