from __future__ import annotations

import dataclasses
import math
from typing import TypeAlias

from bricklib_core.geometry.primitives.axis import Axis
from bricklib_core.geometry.primitives.quantity import Angle, AngleUnit, DistanceUnit
from bricklib_core.geometry.primitives.transformation import (
    IdentityStep,
    RotationStep,
    Transformation,
    TransformationStep,
    TranslationStep,
)

Matrix4: TypeAlias = tuple[
    tuple[float, float, float, float],
    tuple[float, float, float, float],
    tuple[float, float, float, float],
    tuple[float, float, float, float],
]

DEFAULT_TRANSFORMATION_ABS_TOLERANCE = 1e-9


class UnsupportedTransformationError(Exception):
    """
    Raised when a transformation preprocessor cannot handle a transformation type.
    """


@dataclasses.dataclass(frozen=True)
class TransformationPreprocessor:
    """
    Combines flat transformation sequences.
    """

    def flatten(
        self,
        transformation: Transformation,
    ) -> tuple[TransformationStep, ...]:
        """
        Return the transformation's flat step list.
        """
        if isinstance(transformation, Transformation):
            return transformation.steps

        raise UnsupportedTransformationError(
            f"Unsupported transformation type {type(transformation).__name__}"
        )

    def compose(self, *transformations: Transformation) -> Transformation:
        """
        Compose transformations by concatenating their step lists.
        """
        return Transformation(
            tuple(
                step
                for transformation in transformations
                for step in self.flatten(transformation)
            )
        )

    def normalize(self, transformation: Transformation) -> Transformation:
        """
        Return the flat transformation sequence.
        """
        return Transformation(self.flatten(transformation))

    def normalize_steps(
        self,
        steps: tuple[TransformationStep, ...],
    ) -> Transformation:
        """
        Wrap an already flat sequence of transformation steps.
        """
        return Transformation(steps)


def transformations_are_close(
    left: Transformation,
    right: Transformation,
    *,
    abs_tol: float = DEFAULT_TRANSFORMATION_ABS_TOLERANCE,
) -> bool:
    """
    Return whether two transformations have the same evaluated matrix.
    """
    return transformation_matrix_max_delta(left, right) <= abs_tol


def transformation_matrix_max_delta(
    left: Transformation,
    right: Transformation,
) -> float:
    """
    Return the largest absolute difference between evaluated matrix cells.
    """
    left_matrix = _transformation_to_matrix(left)
    right_matrix = _transformation_to_matrix(right)
    return max(
        abs(left_matrix[row][column] - right_matrix[row][column])
        for row in range(4)
        for column in range(4)
    )


def _transformation_to_matrix(transformation: Transformation) -> Matrix4:
    if isinstance(transformation, Transformation):
        matrix = _identity_matrix()
        for step in transformation.steps:
            matrix = _multiply_matrices(_transformation_step_to_matrix(step), matrix)
        return matrix

    raise UnsupportedTransformationError(
        f"Unsupported transformation type {type(transformation).__name__}"
    )


def _transformation_step_to_matrix(transformation: TransformationStep) -> Matrix4:
    if isinstance(transformation, IdentityStep):
        return _identity_matrix()

    if isinstance(transformation, TranslationStep):
        return _translation_matrix(
            (
                _distance_to_millimeters(transformation.vector.dx),
                _distance_to_millimeters(transformation.vector.dy),
                _distance_to_millimeters(transformation.vector.dz),
            )
        )

    if isinstance(transformation, RotationStep):
        return _rotation_around_axis_matrix(transformation.axis, transformation.angle)

    raise UnsupportedTransformationError(
        f"Unsupported transformation step type {type(transformation).__name__}"
    )


def _identity_matrix() -> Matrix4:
    return (
        (1.0, 0.0, 0.0, 0.0),
        (0.0, 1.0, 0.0, 0.0),
        (0.0, 0.0, 1.0, 0.0),
        (0.0, 0.0, 0.0, 1.0),
    )


def _translation_matrix(vector: tuple[float, float, float]) -> Matrix4:
    return (
        (1.0, 0.0, 0.0, vector[0]),
        (0.0, 1.0, 0.0, vector[1]),
        (0.0, 0.0, 1.0, vector[2]),
        (0.0, 0.0, 0.0, 1.0),
    )


def _rotation_around_axis_matrix(axis: Axis, angle: Angle) -> Matrix4:
    origin = (
        _distance_to_millimeters(axis.origin.x),
        _distance_to_millimeters(axis.origin.y),
        _distance_to_millimeters(axis.origin.z),
    )
    direction = _normalize(
        (
            float(axis.direction.dx.value),
            float(axis.direction.dy.value),
            float(axis.direction.dz.value),
        )
    )
    rotation = _rotation_matrix(direction, _angle_to_radians(angle))
    return _multiply_matrices(
        _translation_matrix(origin),
        _multiply_matrices(rotation, _translation_matrix(_negate_vector(origin))),
    )


def _rotation_matrix(
    direction: tuple[float, float, float],
    angle_radians: float,
) -> Matrix4:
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


def _distance_to_millimeters(distance) -> float:
    if distance.unit == DistanceUnit.MILLIMETERS:
        return float(distance.value)

    if distance.unit == DistanceUnit.METERS:
        return float(distance.value * 1000)

    raise UnsupportedTransformationError(
        f"Expected distance unit, got {distance.unit.name}"
    )


def _angle_to_radians(angle: Angle) -> float:
    if angle.unit == AngleUnit.RADIANS:
        return float(angle.value)

    if angle.unit == AngleUnit.DEGREES:
        return math.radians(float(angle.value))

    raise UnsupportedTransformationError(f"Expected angle unit, got {angle.unit.name}")


def _normalize(vector: tuple[float, float, float]) -> tuple[float, float, float]:
    length = math.sqrt(sum(component * component for component in vector))
    if math.isclose(length, 0.0, abs_tol=1e-12):
        raise UnsupportedTransformationError("Cannot normalize a zero vector")

    return (vector[0] / length, vector[1] / length, vector[2] / length)


def _negate_vector(vector: tuple[float, float, float]) -> tuple[float, float, float]:
    return (-vector[0], -vector[1], -vector[2])
