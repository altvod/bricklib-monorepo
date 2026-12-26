"""Seeded placement strategy. The simulation owns no project or asset state."""

import math
import random
from collections.abc import Callable
from typing import Protocol

from bricklib_application.scattering import Pose, Shape, Vec3
from bricklib_core.orchestration.cancellation import raise_if_cancelled


class World(Protocol):
    """Rigid bodies in mm, angles in radians and time in seconds."""

    def box(self, center: Vec3, half_size: Vec3) -> int: ...
    def remove_box(self, index: int) -> None: ...
    def drop(self, shape: Shape, center: Vec3, angles: Vec3, spin: Vec3) -> int: ...
    def advance(self, seconds: float, gravity: float) -> None: ...
    def pose(self, index: int) -> Pose: ...


def footprint(shapes):
    """Estimate a dense pile from the largest face of each bounding box."""
    area = sum(math.prod(sorted(shape.size)[1:]) for shape in shapes)
    return math.sqrt(area / 1.6 * 4 / 3)


class GravityScatterer:
    def __init__(self, world_factory: Callable[[float], World]):
        self.world_factory = world_factory

    def scatter(self, shapes: list[Shape], seed: int) -> list[Pose]:
        rng = random.Random(seed)
        # One cell encloses any rotation. Normalize time and length for sets
        # at different scales and never spawn two intersecting pieces.
        cell = max(math.hypot(*s.size) for s in shapes) * 1.04
        world = self.world_factory(cell / 4)
        width = max(footprint(shapes), cell * 1.6)
        height = width * 0.75
        nx, ny = int(width / cell), int(height / cell)
        cells = [
            ((i + 0.5) * width / nx - width / 2, (j + 0.5) * height / ny - height / 2)
            for i in range(nx)
            for j in range(ny)
        ]
        world.box((0, 0, -cell), (width * 5, width * 5, cell))
        walls = []
        for sign in (-1, 1):
            walls.append(
                world.box(
                    (sign * (width / 2 + cell), 0, 3 * cell), (cell, height, 4 * cell)
                )
            )
            walls.append(
                world.box(
                    (0, sign * (height / 2 + cell), 3 * cell), (width, cell, 4 * cell)
                )
            )
        # Give thin panels a chance to remain visible above bulkier pieces.
        order = list(range(len(shapes)))
        rng.shuffle(order)
        order.sort(
            key=lambda i: (
                rng.random() + 0.3 * (min(shapes[i].size) / max(shapes[i].size) < 0.3)
            )
        )
        handles = {}
        gravity = 6.25 * cell
        for n, i in enumerate(order):
            k = n % len(cells)
            if not k:
                if n:
                    world.advance(0.7, gravity)
                rng.shuffle(cells)
            x, y = cells[k] if len(shapes) > 1 else (0, 0)
            angles = tuple(rng.uniform(-math.pi, math.pi) for _ in range(3))
            spin = tuple(rng.uniform(-4, 4) for _ in range(3))
            handles[i] = world.drop(shapes[i], (x, y, 3.4 * cell), angles, spin)
        world.advance(1.5, gravity)
        for wall in walls:
            world.remove_box(wall)
        # Let the edges spread, then reduce residual contact jitter on a
        # fixed schedule. Wall-clock time must never affect saved poses.
        world.advance(4.5, gravity)
        for step in range(1, 31):
            raise_if_cancelled()
            world.advance(0.1, gravity * 0.004 ** (step / 30))
        world.advance(2, gravity * 0.004)
        return [world.pose(handles[i]) for i in range(len(shapes))]
