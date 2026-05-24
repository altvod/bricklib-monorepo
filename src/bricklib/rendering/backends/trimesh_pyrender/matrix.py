from __future__ import annotations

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
from bricklib.rendering.errors import (
    UnsupportedRenderGeometryError,
)

Vector3: TypeAlias = tuple[float, float, float]
Matrix4: TypeAlias = tuple[
    tuple[float, float, float, float],
    tuple[float, float, float, float],
    tuple[float, float, float, float],
    tuple[float, float, float, float],
]
Bounds: TypeAlias = tuple[Vector3, Vector3]


def transformation_to_matrix(transformation: Transformation) -> Matrix4:
    """
    Convert an evaluated bricklib transformation to a 4x4 column-vector matrix.
    """
    if isinstance(transformation, NullTransformation):
        return identity_matrix()

    if isinstance(transformation, ComplexTransformation):
        matrix = identity_matrix()
        for step in transformation.steps:
            matrix = multiply_matrices(
                _basic_transformation_to_matrix(step),
                matrix,
            )
        return matrix

    if isinstance(transformation, BasicTransformation):
        return _basic_transformation_to_matrix(transformation)

    raise UnsupportedRenderGeometryError(
        f"Unsupported transformation type {type(transformation).__name__}"
    )


def point_to_tuple(point: Point) -> Vector3:
    """
    Convert an evaluated point to renderer units.
    """
    return (
        distance_to_length(point.x),
        distance_to_length(point.y),
        distance_to_length(point.z),
    )


def vector_to_tuple(vector: DistanceVector) -> Vector3:
    """
    Convert an evaluated vector to renderer units.
    """
    return (
        distance_to_length(vector.dx),
        distance_to_length(vector.dy),
        distance_to_length(vector.dz),
    )


def direction_to_tuple(vector: DirectionVector) -> Vector3:
    """
    Convert an evaluated direction vector to unitless scalar components.
    """
    return (
        number_to_scalar(vector.dx),
        number_to_scalar(vector.dy),
        number_to_scalar(vector.dz),
    )


def distance_to_length(distance: Distance) -> float:
    """
    Convert a distance to millimeters, the renderer's model-space unit.
    """
    if distance.unit == DistanceUnit.METERS:
        return float(distance.value * 1000)

    if distance.unit == DistanceUnit.MILLIMETERS:
        return float(distance.value)

    raise UnsupportedRenderGeometryError(
        f"Expected distance unit, got {distance.unit.name}"
    )


def number_to_angle_radians(angle: Angle) -> float:
    """
    Convert an angle to radians.
    """
    if angle.unit == AngleUnit.RADIANS:
        return float(angle.value)

    if angle.unit == AngleUnit.DEGREES:
        return math.radians(float(angle.value))

    raise UnsupportedRenderGeometryError(
        f"Expected angular unit, got {angle.unit.name}"
    )


def number_to_scalar(number: Number) -> float:
    """
    Convert a unitless number to a scalar value.
    """
    return float(number.value)


def identity_matrix() -> Matrix4:
    """
    Create a 4x4 identity matrix.
    """
    return (
        (1.0, 0.0, 0.0, 0.0),
        (0.0, 1.0, 0.0, 0.0),
        (0.0, 0.0, 1.0, 0.0),
        (0.0, 0.0, 0.0, 1.0),
    )


def multiply_matrices(left: Matrix4, right: Matrix4) -> Matrix4:
    """
    Multiply two 4x4 matrices.
    """
    return tuple(
        tuple(
            sum(left[row][index] * right[index][column] for index in range(4))
            for column in range(4)
        )
        for row in range(4)
    )


def apply_matrix_to_point(matrix: Matrix4, point: Vector3) -> Vector3:
    """
    Transform a point by a 4x4 matrix.
    """
    x, y, z = point
    return (
        matrix[0][0] * x + matrix[0][1] * y + matrix[0][2] * z + matrix[0][3],
        matrix[1][0] * x + matrix[1][1] * y + matrix[1][2] * z + matrix[1][3],
        matrix[2][0] * x + matrix[2][1] * y + matrix[2][2] * z + matrix[2][3],
    )


def transform_bounds(bounds: Bounds, matrix: Matrix4) -> Bounds:
    """
    Transform an axis-aligned bounding box and return a new axis-aligned box.
    """
    corners = [
        apply_matrix_to_point(matrix, corner) for corner in _bounds_corners(bounds)
    ]
    return bounds_from_points(corners)


def bounds_from_points(points: list[Vector3]) -> Bounds:
    """
    Build bounds from at least one point.
    """
    if not points:
        raise UnsupportedRenderGeometryError("Cannot create bounds from no points")

    return (
        (
            min(point[0] for point in points),
            min(point[1] for point in points),
            min(point[2] for point in points),
        ),
        (
            max(point[0] for point in points),
            max(point[1] for point in points),
            max(point[2] for point in points),
        ),
    )


def combine_bounds(bounds_items: list[Bounds]) -> Bounds:
    """
    Combine several axis-aligned bounding boxes.
    """
    if not bounds_items:
        raise UnsupportedRenderGeometryError("Cannot fit camera to an empty scene")

    return (
        (
            min(bounds[0][0] for bounds in bounds_items),
            min(bounds[0][1] for bounds in bounds_items),
            min(bounds[0][2] for bounds in bounds_items),
        ),
        (
            max(bounds[1][0] for bounds in bounds_items),
            max(bounds[1][1] for bounds in bounds_items),
            max(bounds[1][2] for bounds in bounds_items),
        ),
    )


def bounds_center(bounds: Bounds) -> Vector3:
    """
    Return the center point of bounds.
    """
    return (
        (bounds[0][0] + bounds[1][0]) / 2,
        (bounds[0][1] + bounds[1][1]) / 2,
        (bounds[0][2] + bounds[1][2]) / 2,
    )


def bounds_size(bounds: Bounds) -> Vector3:
    """
    Return the width, depth, and height of bounds.
    """
    return (
        bounds[1][0] - bounds[0][0],
        bounds[1][1] - bounds[0][1],
        bounds[1][2] - bounds[0][2],
    )


def make_look_at_pose(eye: Vector3, target: Vector3, up: Vector3) -> Matrix4:
    """
    Create a pyrender-compatible camera pose looking from eye to target.
    """
    forward = normalize(subtract_vectors(target, eye))
    right = normalize(cross_vectors(forward, normalize(up)))
    true_up = normalize(cross_vectors(right, forward))
    backward = negate_vector(forward)
    return (
        (right[0], true_up[0], backward[0], eye[0]),
        (right[1], true_up[1], backward[1], eye[1]),
        (right[2], true_up[2], backward[2], eye[2]),
        (0.0, 0.0, 0.0, 1.0),
    )


def add_vectors(left: Vector3, right: Vector3) -> Vector3:
    """
    Add two 3D vectors.
    """
    return (left[0] + right[0], left[1] + right[1], left[2] + right[2])


def subtract_vectors(left: Vector3, right: Vector3) -> Vector3:
    """
    Subtract two 3D vectors.
    """
    return (left[0] - right[0], left[1] - right[1], left[2] - right[2])


def scale_vector(vector: Vector3, scalar: float) -> Vector3:
    """
    Scale a 3D vector.
    """
    return (vector[0] * scalar, vector[1] * scalar, vector[2] * scalar)


def negate_vector(vector: Vector3) -> Vector3:
    """
    Negate a 3D vector.
    """
    return scale_vector(vector, -1.0)


def dot_vectors(left: Vector3, right: Vector3) -> float:
    """
    Compute the dot product of two 3D vectors.
    """
    return left[0] * right[0] + left[1] * right[1] + left[2] * right[2]


def cross_vectors(left: Vector3, right: Vector3) -> Vector3:
    """
    Compute the cross product of two 3D vectors.
    """
    return (
        left[1] * right[2] - left[2] * right[1],
        left[2] * right[0] - left[0] * right[2],
        left[0] * right[1] - left[1] * right[0],
    )


def normalize(vector: Vector3) -> Vector3:
    """
    Normalize a 3D vector.
    """
    length = math.sqrt(dot_vectors(vector, vector))
    if math.isclose(length, 0.0, abs_tol=1e-12):
        raise UnsupportedRenderGeometryError("Cannot normalize a zero-length vector")

    return (vector[0] / length, vector[1] / length, vector[2] / length)


def _basic_transformation_to_matrix(transformation: BasicTransformation) -> Matrix4:
    if isinstance(transformation, NullTransformation):
        return identity_matrix()

    if isinstance(transformation, Translation):
        return _translation_matrix(vector_to_tuple(transformation.vector))

    if isinstance(transformation, Rotation):
        return _rotation_around_axis_matrix(
            transformation.axis,
            transformation.angle,
        )

    raise UnsupportedRenderGeometryError(
        f"Unsupported basic transformation type {type(transformation).__name__}"
    )


def _translation_matrix(vector: Vector3) -> Matrix4:
    return (
        (1.0, 0.0, 0.0, vector[0]),
        (0.0, 1.0, 0.0, vector[1]),
        (0.0, 0.0, 1.0, vector[2]),
        (0.0, 0.0, 0.0, 1.0),
    )


def _rotation_around_axis_matrix(axis: Axis, angle: Angle) -> Matrix4:
    origin = point_to_tuple(axis.origin)
    direction = normalize(direction_to_tuple(axis.direction))
    rotation = _rotation_matrix(direction, number_to_angle_radians(angle))
    return multiply_matrices(
        _translation_matrix(origin),
        multiply_matrices(rotation, _translation_matrix(negate_vector(origin))),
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


def _bounds_corners(bounds: Bounds) -> list[Vector3]:
    return [
        (x, y, z)
        for x in (bounds[0][0], bounds[1][0])
        for y in (bounds[0][1], bounds[1][1])
        for z in (bounds[0][2], bounds[1][2])
    ]
