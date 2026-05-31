import decimal
import unittest

from bricklib.asset_library.geometry.axis import RawAxis
from bricklib.asset_library.geometry.point import RawPoint
from bricklib.asset_library.geometry.transformation import (
    RawComplexTransformation,
    RawNullTransformation,
    RawRotation,
    RawTranslation,
)
from bricklib.asset_library.geometry.vector import RawDirectionVector, RawDistanceVector
from bricklib.formula.formula import Formula
from bricklib.geometry.preprocessing.frame import FrameTransformationPreprocessor
from bricklib.geometry.preprocessing.transformation import TransformationPreprocessor
from bricklib.geometry.primitives.axis import Axis
from bricklib.geometry.primitives.point import Point
from bricklib.geometry.primitives.quantity import (
    Angle,
    AngleUnit,
    Distance,
    DistanceUnit,
    Number,
)
from bricklib.geometry.primitives.transformation import (
    ComplexTransformation,
    NullTransformation,
    Rotation,
    Translation,
)
from bricklib.geometry.primitives.vector import DirectionVector, DistanceVector


class GeometryTest(unittest.TestCase):
    def setUp(self) -> None:
        self.distance = Distance(decimal.Decimal("1"), DistanceUnit.MILLIMETERS)
        self.number = Number(decimal.Decimal("1"))
        self.angle = Angle(decimal.Decimal("90"), AngleUnit.DEGREES)
        self.point = Point(self.distance, self.distance, self.distance)
        self.distance_vector = DistanceVector(
            self.distance, self.distance, self.distance
        )
        self.direction_vector = DirectionVector(self.number, self.number, self.number)

    def test_get_nested_geometries_finds_nested_dataclass_fields(self) -> None:
        axis = Axis(self.point, self.direction_vector)
        rotation = Rotation(axis, self.angle)

        self.assertEqual(
            rotation.get_nested_geometries(),
            [axis],
        )

    def test_get_nested_geometries_finds_sequence_items(self) -> None:
        translation = Translation(self.distance_vector)
        rotation = Rotation(
            Axis(self.point, self.direction_vector),
            self.angle,
        )

        self.assertEqual(
            ComplexTransformation([translation, rotation]).get_nested_geometries(),
            [translation, rotation],
        )

    def test_apply_to_nested_geometries(self) -> None:
        replacement = NullTransformation()
        translation = Translation(self.distance_vector)
        rotation = Rotation(
            Axis(self.point, self.direction_vector),
            self.angle,
        )

        self.assertEqual(
            ComplexTransformation([translation, rotation]).apply_to_nested_geometries(
                lambda _geometry: replacement
            ),
            ComplexTransformation([replacement, replacement]),
        )

    def test_copy_replaces_requested_fields(self) -> None:
        replacement = Point(
            Distance(decimal.Decimal("2"), DistanceUnit.MILLIMETERS),
            self.distance,
            self.distance,
        )

        self.assertEqual(
            self.point.copy(x=replacement.x),
            replacement,
        )

    def test_raw_geometry_get_nested_geometries(self) -> None:
        point = RawPoint(Formula("0 mm"), Formula("0 mm"), Formula("0 mm"))
        direction = RawDirectionVector(Formula("0"), Formula("0"), Formula("1"))
        axis = RawAxis(point, direction)
        rotation = RawRotation(axis, Formula("90 deg"))

        self.assertEqual(rotation.get_nested_geometries(), [axis])

    def test_raw_geometry_apply_to_nested_geometries(self) -> None:
        translation = RawTranslation(
            RawDistanceVector(
                Formula("1 mm"),
                Formula("2 mm"),
                Formula("3 mm"),
            )
        )
        rotation = RawRotation(
            RawAxis(
                RawPoint(Formula("0 mm"), Formula("0 mm"), Formula("0 mm")),
                RawDirectionVector(Formula("0"), Formula("0"), Formula("1")),
            ),
            Formula("90 deg"),
        )
        replacement = RawNullTransformation()

        transformation = RawComplexTransformation([translation, rotation])

        self.assertEqual(
            transformation.apply_to_nested_geometries(lambda _geometry: replacement),
            RawComplexTransformation([replacement, replacement]),
        )

    def test_invert_transformation_negates_quantities(self) -> None:
        translation = Translation(
            DistanceVector(
                Distance(decimal.Decimal("2"), DistanceUnit.MILLIMETERS),
                Distance(decimal.Decimal("3"), DistanceUnit.MILLIMETERS),
                Distance(decimal.Decimal("4"), DistanceUnit.MILLIMETERS),
            )
        )
        rotation = Rotation(
            Axis(self.point, self.direction_vector),
            Angle(decimal.Decimal("90"), AngleUnit.DEGREES),
        )

        self.assertEqual(
            translation.invert(),
            Translation(
                DistanceVector(
                    Distance(decimal.Decimal("-2"), DistanceUnit.MILLIMETERS),
                    Distance(decimal.Decimal("-3"), DistanceUnit.MILLIMETERS),
                    Distance(decimal.Decimal("-4"), DistanceUnit.MILLIMETERS),
                )
            ),
        )
        self.assertEqual(
            rotation.invert(),
            Rotation(
                Axis(self.point, self.direction_vector),
                Angle(decimal.Decimal("-90"), AngleUnit.DEGREES),
            ),
        )

    def test_invert_complex_transformation_reverses_steps(self) -> None:
        translation = Translation(self.distance_vector)
        rotation = Rotation(Axis(self.point, self.direction_vector), self.angle)

        self.assertEqual(
            ComplexTransformation([translation, rotation]).invert(),
            ComplexTransformation([rotation.invert(), translation.invert()]),
        )

    def test_transformation_preprocessor_composes_and_flattens_steps(self) -> None:
        translation = Translation(self.distance_vector)
        rotation = Rotation(Axis(self.point, self.direction_vector), self.angle)
        preprocessor = TransformationPreprocessor()

        self.assertEqual(preprocessor.flatten(NullTransformation()), ())
        self.assertEqual(
            preprocessor.compose(NullTransformation(), translation),
            translation,
        )
        self.assertEqual(
            preprocessor.compose(
                translation,
                ComplexTransformation([NullTransformation(), rotation]),
            ),
            ComplexTransformation([translation, rotation]),
        )

    def test_frame_transformation_preprocessor_lifts_local_steps(self) -> None:
        zero_distance = Distance(decimal.Decimal("0"), DistanceUnit.MILLIMETERS)
        zero_number = Number(decimal.Decimal("0"))
        frame = Rotation(
            Axis(
                Point(zero_distance, zero_distance, zero_distance),
                DirectionVector(zero_number, Number(decimal.Decimal("1")), zero_number),
            ),
            self.angle,
        )
        local_translation = Translation(
            DistanceVector(zero_distance, zero_distance, self.distance)
        )
        local_rotation = Rotation(
            Axis(
                Point(zero_distance, zero_distance, self.distance),
                DirectionVector(zero_number, zero_number, self.number),
            ),
            self.angle,
        )
        preprocessor = FrameTransformationPreprocessor()

        self.assertEqual(
            preprocessor.transform_basic_to_frame(local_translation, frame),
            Translation(DistanceVector(self.distance, zero_distance, zero_distance)),
        )
        self.assertEqual(
            preprocessor.transform_basic_to_frame(local_rotation, frame),
            Rotation(
                Axis(
                    Point(self.distance, zero_distance, zero_distance),
                    DirectionVector(self.number, zero_number, zero_number),
                ),
                self.angle,
            ),
        )
