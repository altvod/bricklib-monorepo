import decimal
import unittest

from bricklib_assets.asset_library.geometry.axis import RawAxis
from bricklib_assets.asset_library.geometry.point import RawPoint
from bricklib_assets.asset_library.geometry.transformation import (
    RawIdentityStep,
    RawRotationStep,
    RawTransformation,
    RawTranslationStep,
)
from bricklib_assets.asset_library.geometry.vector import (
    RawDirectionVector,
    RawDistanceVector,
)
from bricklib_core.formula.formula import Formula
from bricklib_core.geometry.preprocessing.frame import FrameTransformationPreprocessor
from bricklib_core.geometry.preprocessing.transformation import (
    TransformationPreprocessor,
    transformations_are_close,
)
from bricklib_core.geometry.primitives.axis import Axis
from bricklib_core.geometry.primitives.frame import Frame
from bricklib_core.geometry.primitives.point import Point
from bricklib_core.geometry.primitives.quantity import (
    Angle,
    AngleUnit,
    Distance,
    DistanceUnit,
    Number,
)
from bricklib_core.geometry.primitives.transformation import (
    IdentityStep,
    RotationStep,
    Transformation,
    TranslationStep,
)
from bricklib_core.geometry.primitives.vector import DirectionVector, DistanceVector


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
        rotation = RotationStep(axis, self.angle)

        self.assertEqual(
            rotation.get_nested_geometries(),
            [axis],
        )

    def test_get_nested_geometries_finds_sequence_items(self) -> None:
        translation = TranslationStep(self.distance_vector)
        rotation = RotationStep(
            Axis(self.point, self.direction_vector),
            self.angle,
        )

        self.assertEqual(
            Transformation([translation, rotation]).get_nested_geometries(),
            [translation, rotation],
        )

    def test_apply_to_nested_geometries(self) -> None:
        replacement = IdentityStep()
        translation = TranslationStep(self.distance_vector)
        rotation = RotationStep(
            Axis(self.point, self.direction_vector),
            self.angle,
        )

        self.assertEqual(
            Transformation([translation, rotation]).apply_to_nested_geometries(
                lambda _geometry: replacement
            ),
            Transformation([replacement, replacement]),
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

    def test_frame_rejects_parallel_reference_direction(self) -> None:
        direction = DirectionVector(
            Number(decimal.Decimal("0")),
            Number(decimal.Decimal("0")),
            Number(decimal.Decimal("1")),
        )

        with self.assertRaises(ValueError):
            Frame(self.point, direction, direction)

    def test_raw_geometry_get_nested_geometries(self) -> None:
        point = RawPoint(Formula("0 mm"), Formula("0 mm"), Formula("0 mm"))
        direction = RawDirectionVector(Formula("0"), Formula("0"), Formula("1"))
        axis = RawAxis(point, direction)
        rotation = RawRotationStep(axis, Formula("90 deg"))

        self.assertEqual(rotation.get_nested_geometries(), [axis])

    def test_raw_geometry_apply_to_nested_geometries(self) -> None:
        translation = RawTranslationStep(
            RawDistanceVector(
                Formula("1 mm"),
                Formula("2 mm"),
                Formula("3 mm"),
            )
        )
        rotation = RawRotationStep(
            RawAxis(
                RawPoint(Formula("0 mm"), Formula("0 mm"), Formula("0 mm")),
                RawDirectionVector(Formula("0"), Formula("0"), Formula("1")),
            ),
            Formula("90 deg"),
        )
        replacement = RawIdentityStep()

        transformation = RawTransformation([translation, rotation])

        self.assertEqual(
            transformation.apply_to_nested_geometries(lambda _geometry: replacement),
            RawTransformation([replacement, replacement]),
        )

    def test_invert_transformation_negates_quantities(self) -> None:
        translation = TranslationStep(
            DistanceVector(
                Distance(decimal.Decimal("2"), DistanceUnit.MILLIMETERS),
                Distance(decimal.Decimal("3"), DistanceUnit.MILLIMETERS),
                Distance(decimal.Decimal("4"), DistanceUnit.MILLIMETERS),
            )
        )
        rotation = RotationStep(
            Axis(self.point, self.direction_vector),
            Angle(decimal.Decimal("90"), AngleUnit.DEGREES),
        )

        self.assertEqual(
            translation.invert(),
            TranslationStep(
                DistanceVector(
                    Distance(decimal.Decimal("-2"), DistanceUnit.MILLIMETERS),
                    Distance(decimal.Decimal("-3"), DistanceUnit.MILLIMETERS),
                    Distance(decimal.Decimal("-4"), DistanceUnit.MILLIMETERS),
                )
            ),
        )
        self.assertEqual(
            rotation.invert(),
            RotationStep(
                Axis(self.point, self.direction_vector),
                Angle(decimal.Decimal("-90"), AngleUnit.DEGREES),
            ),
        )

    def test_invert_complex_transformation_reverses_steps(self) -> None:
        translation = TranslationStep(self.distance_vector)
        rotation = RotationStep(Axis(self.point, self.direction_vector), self.angle)

        self.assertEqual(
            Transformation([translation, rotation]).invert(),
            Transformation([rotation.invert(), translation.invert()]),
        )

    def test_transformation_preprocessor_composes_transformations(self) -> None:
        translation = TranslationStep(self.distance_vector)
        rotation = RotationStep(Axis(self.point, self.direction_vector), self.angle)
        preprocessor = TransformationPreprocessor()

        self.assertEqual(preprocessor.flatten(Transformation(())), ())
        self.assertEqual(
            preprocessor.compose(Transformation(()), Transformation((translation,))),
            Transformation((translation,)),
        )
        self.assertEqual(
            preprocessor.compose(
                Transformation((translation,)),
                Transformation((rotation,)),
            ),
            Transformation([translation, rotation]),
        )

    def test_transformations_are_close_compares_evaluated_geometry(self) -> None:
        zero_distance = Distance(decimal.Decimal("0"), DistanceUnit.MILLIMETERS)
        translation_x = TranslationStep(
            DistanceVector(self.distance, zero_distance, zero_distance)
        )
        translation_y = TranslationStep(
            DistanceVector(zero_distance, self.distance, zero_distance)
        )
        combined_translation = TranslationStep(
            DistanceVector(self.distance, self.distance, zero_distance)
        )
        rotation = RotationStep(
            Axis(
                Point(zero_distance, zero_distance, zero_distance),
                DirectionVector(
                    Number(decimal.Decimal("0")),
                    Number(decimal.Decimal("0")),
                    self.number,
                ),
            ),
            self.angle,
        )

        self.assertNotEqual(
            Transformation((translation_x, translation_y)),
            Transformation((combined_translation,)),
        )
        self.assertTrue(
            transformations_are_close(
                Transformation((translation_x, translation_y)),
                Transformation((combined_translation,)),
            )
        )
        self.assertTrue(
            transformations_are_close(
                Transformation((rotation, rotation.invert())),
                Transformation(()),
            )
        )

    def test_frame_transformation_preprocessor_lifts_local_steps(self) -> None:
        zero_distance = Distance(decimal.Decimal("0"), DistanceUnit.MILLIMETERS)
        zero_number = Number(decimal.Decimal("0"))
        frame = Transformation(
            (
                RotationStep(
                    Axis(
                        Point(zero_distance, zero_distance, zero_distance),
                        DirectionVector(
                            zero_number,
                            Number(decimal.Decimal("1")),
                            zero_number,
                        ),
                    ),
                    self.angle,
                ),
            ),
        )
        local_translation = TranslationStep(
            DistanceVector(zero_distance, zero_distance, self.distance)
        )
        local_rotation = RotationStep(
            Axis(
                Point(zero_distance, zero_distance, self.distance),
                DirectionVector(zero_number, zero_number, self.number),
            ),
            self.angle,
        )
        preprocessor = FrameTransformationPreprocessor()

        self.assertEqual(
            preprocessor.transform_step_to_frame(local_translation, frame),
            TranslationStep(
                DistanceVector(self.distance, zero_distance, zero_distance)
            ),
        )
        self.assertEqual(
            preprocessor.transform_step_to_frame(local_rotation, frame),
            RotationStep(
                Axis(
                    Point(self.distance, zero_distance, zero_distance),
                    DirectionVector(self.number, zero_number, zero_number),
                ),
                self.angle,
            ),
        )
