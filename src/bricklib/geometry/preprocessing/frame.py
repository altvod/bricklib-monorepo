from __future__ import annotations

import dataclasses
import decimal
import math
from typing import TypeAlias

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
    BasicTransformation,
    ComplexTransformation,
    NullTransformation,
    Rotation,
    Transformation,
    Translation,
)
from bricklib.geometry.primitives.vector import DirectionVector, DistanceVector

Vector3: TypeAlias = tuple[float, float, float]
Matrix4: TypeAlias = tuple[
    tuple[float, float, float, float],
    tuple[float, float, float, float],
    tuple[float, float, float, float],
    tuple[float, float, float, float],
]


class UnsupportedFrameTransformationError(Exception):
    """
    Raised when a transformation cannot be lifted through a coordinate frame.
    """


@dataclasses.dataclass(frozen=True)
class FrameTransformationPreprocessor:
    """
    Converts local-frame basic transformations into scene-space transformations.
    """

    def transform_basic_to_frame(
        self,
        transformation: BasicTransformation,
        frame: Transformation,
    ) -> BasicTransformation:
        """
        Return a scene-space basic transformation equivalent to a frame-local one.
        """
        if isinstance(transformation, NullTransformation):
            return transformation

        frame_matrix = _transformation_to_matrix(frame)
        if isinstance(transformation, Translation):
            return Translation(
                _distance_vector_from_tuple(
                    _transform_direction(
                        frame_matrix,
                        _distance_vector_to_tuple(transformation.vector),
                    )
                )
            )

        if isinstance(transformation, Rotation):
            return Rotation(
                Axis(
                    _point_from_tuple(
                        _transform_point(
                            frame_matrix,
                            _point_to_tuple(transformation.axis.origin),
                        )
                    ),
                    _direction_vector_from_tuple(
                        _transform_direction(
                            frame_matrix,
                            _direction_vector_to_tuple(transformation.axis.direction),
                        )
                    ),
                ),
                transformation.angle,
            )

        raise UnsupportedFrameTransformationError(
            f"Unsupported transformation type {type(transformation).__name__}"
        )


def _transformation_to_matrix(transformation: Transformation) -> Matrix4:
    if isinstance(transformation, NullTransformation):
        return _identity_matrix()

    if isinstance(transformation, ComplexTransformation):
        matrix = _identity_matrix()
        for step in transformation.steps:
            matrix = _multiply_matrices(_basic_transformation_to_matrix(step), matrix)
        return matrix

    if isinstance(transformation, BasicTransformation):
        return _basic_transformation_to_matrix(transformation)

    raise UnsupportedFrameTransformationError(
        f"Unsupported transformation type {type(transformation).__name__}"
    )


def _basic_transformation_to_matrix(transformation: BasicTransformation) -> Matrix4:
    if isinstance(transformation, NullTransformation):
        return _identity_matrix()

    if isinstance(transformation, Translation):
        return _translation_matrix(_distance_vector_to_tuple(transformation.vector))

    if isinstance(transformation, Rotation):
        return _rotation_around_axis_matrix(transformation.axis, transformation.angle)

    raise UnsupportedFrameTransformationError(
        f"Unsupported basic transformation type {type(transformation).__name__}"
    )


def _identity_matrix() -> Matrix4:
    return (
        (1.0, 0.0, 0.0, 0.0),
        (0.0, 1.0, 0.0, 0.0),
        (0.0, 0.0, 1.0, 0.0),
        (0.0, 0.0, 0.0, 1.0),
    )


def _translation_matrix(vector: Vector3) -> Matrix4:
    return (
        (1.0, 0.0, 0.0, vector[0]),
        (0.0, 1.0, 0.0, vector[1]),
        (0.0, 0.0, 1.0, vector[2]),
        (0.0, 0.0, 0.0, 1.0),
    )


def _rotation_around_axis_matrix(axis: Axis, angle: Angle) -> Matrix4:
    origin = _point_to_tuple(axis.origin)
    direction = _normalize(_direction_vector_to_tuple(axis.direction))
    rotation = _rotation_matrix(direction, _angle_to_radians(angle))
    return _multiply_matrices(
        _translation_matrix(origin),
        _multiply_matrices(rotation, _translation_matrix(_negate_vector(origin))),
    )


def _rotation_matrix(direction: Vector3, angle_radians: float) -> Matrix4:
    x, y, z = direction
    cos_value = math.cos(angle_radians)
    sin_value = math.sin(angle_radians)
    inverse_cos = 1 - cos_value
    return (
        (
            cos_value + x * x * inverse_cos,
            x * y * inverse_cos - z * sin_value,
            x * z * inverse_cos + y * sin_value,
            0.0,
        ),
        (
            y * x * inverse_cos + z * sin_value,
            cos_value + y * y * inverse_cos,
            y * z * inverse_cos - x * sin_value,
            0.0,
        ),
        (
            z * x * inverse_cos - y * sin_value,
            z * y * inverse_cos + x * sin_value,
            cos_value + z * z * inverse_cos,
            0.0,
        ),
        (0.0, 0.0, 0.0, 1.0),
    )


def _multiply_matrices(left: Matrix4, right: Matrix4) -> Matrix4:
    return tuple(
        tuple(
            sum(left[row][index] * right[index][column] for index in range(4))
            for column in range(4)
        )
        for row in range(4)
    )


def _transform_point(matrix: Matrix4, point: Vector3) -> Vector3:
    x, y, z = point
    return (
        matrix[0][0] * x + matrix[0][1] * y + matrix[0][2] * z + matrix[0][3],
        matrix[1][0] * x + matrix[1][1] * y + matrix[1][2] * z + matrix[1][3],
        matrix[2][0] * x + matrix[2][1] * y + matrix[2][2] * z + matrix[2][3],
    )


def _transform_direction(matrix: Matrix4, direction: Vector3) -> Vector3:
    x, y, z = direction
    return (
        matrix[0][0] * x + matrix[0][1] * y + matrix[0][2] * z,
        matrix[1][0] * x + matrix[1][1] * y + matrix[1][2] * z,
        matrix[2][0] * x + matrix[2][1] * y + matrix[2][2] * z,
    )


def _distance_vector_to_tuple(vector: DistanceVector) -> Vector3:
    return (
        _distance_to_millimeters(vector.dx),
        _distance_to_millimeters(vector.dy),
        _distance_to_millimeters(vector.dz),
    )


def _direction_vector_to_tuple(vector: DirectionVector) -> Vector3:
    return (
        float(vector.dx.value),
        float(vector.dy.value),
        float(vector.dz.value),
    )


def _point_to_tuple(point: Point) -> Vector3:
    return (
        _distance_to_millimeters(point.x),
        _distance_to_millimeters(point.y),
        _distance_to_millimeters(point.z),
    )


def _distance_vector_from_tuple(vector: Vector3) -> DistanceVector:
    return DistanceVector(
        Distance(_decimal_from_float(vector[0]), DistanceUnit.MILLIMETERS),
        Distance(_decimal_from_float(vector[1]), DistanceUnit.MILLIMETERS),
        Distance(_decimal_from_float(vector[2]), DistanceUnit.MILLIMETERS),
    )


def _direction_vector_from_tuple(vector: Vector3) -> DirectionVector:
    return DirectionVector(
        Number(_decimal_from_float(vector[0])),
        Number(_decimal_from_float(vector[1])),
        Number(_decimal_from_float(vector[2])),
    )


def _point_from_tuple(point: Vector3) -> Point:
    return Point(
        Distance(_decimal_from_float(point[0]), DistanceUnit.MILLIMETERS),
        Distance(_decimal_from_float(point[1]), DistanceUnit.MILLIMETERS),
        Distance(_decimal_from_float(point[2]), DistanceUnit.MILLIMETERS),
    )


def _distance_to_millimeters(distance: Distance) -> float:
    if distance.unit == DistanceUnit.MILLIMETERS:
        return float(distance.value)

    if distance.unit == DistanceUnit.METERS:
        return float(distance.value * decimal.Decimal("1000"))

    raise UnsupportedFrameTransformationError(
        f"Expected distance unit, got {distance.unit.name}"
    )


def _angle_to_radians(angle: Angle) -> float:
    if angle.unit == AngleUnit.RADIANS:
        return float(angle.value)

    if angle.unit == AngleUnit.DEGREES:
        return math.radians(float(angle.value))

    raise UnsupportedFrameTransformationError(
        f"Expected angle unit, got {angle.unit.name}"
    )


def _decimal_from_float(value: float) -> decimal.Decimal:
    if math.isclose(value, 0.0, abs_tol=1e-12):
        return decimal.Decimal("0")

    return decimal.Decimal(str(value))


def _normalize(vector: Vector3) -> Vector3:
    length = math.sqrt(sum(component * component for component in vector))
    if math.isclose(length, 0.0, abs_tol=1e-12):
        raise UnsupportedFrameTransformationError("Cannot normalize a zero vector")

    return (vector[0] / length, vector[1] / length, vector[2] / length)


def _negate_vector(vector: Vector3) -> Vector3:
    return (-vector[0], -vector[1], -vector[2])
