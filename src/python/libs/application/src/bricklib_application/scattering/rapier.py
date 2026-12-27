"""Optional single-threaded rigid body adapter. Native handles stay here."""

import math

from bricklib_application.scattering import Pose
from bricklib_core.orchestration.cancellation import raise_if_cancelled


class RapierWorld:
    hz = 240

    def __init__(self, mm_per_unit):
        try:
            import rapier3d
        except (ImportError, OSError) as exc:
            raise ValueError(
                "Scattering support is unavailable. For Docker, rebuild with "
                "BRICKLIB_SCATTERING=1 just docker-up. For native use, enable the "
                "scattering extra with BRICKLIB_SCATTERING=1 just native-up, "
                "just scatter-server or just scatter-cli."
            ) from exc
        self.api = rapier3d
        self.scale = mm_per_unit
        self.world = rapier3d.PhysicsWorld()
        self.world.set_num_threads(1)
        params = self.world.integration_parameters
        params.dt = 1 / self.hz
        params.num_solver_iterations = 10
        self.boxes = []
        self.bodies = []
        self.shapes = {}

    def _units(self, vector):
        return tuple(v / self.scale for v in vector)

    def box(self, center, half_size):
        collider = (
            self.api.Collider.cuboid(*self._units(half_size))
            .translation(self._units(center))
            .friction(0.52)
        )
        self.boxes.append(self.world.colliders.insert(collider))
        return len(self.boxes) - 1

    def remove_box(self, index):
        self.world.remove_collider(self.boxes[index])
        self.world.wake_up_all()

    def drop(self, shape, center, angles, spin):
        api = self.api
        if id(shape) not in self.shapes:
            self.shapes[id(shape)] = (
                api.SharedShape.convex_hull([self._units(p) for p in shape.hull])
                if shape.hull
                else api.SharedShape.cuboid(*(v / 2 for v in self._units(shape.size)))
            )
        pose = api.Isometry3(
            self._units(center), api.Rotation3.from_euler_angles(*angles)
        )
        body = (
            api.RigidBody.dynamic()
            .position(pose)
            .angvel(spin)
            .linear_damping(0.65)
            .angular_damping(1.7)
            .ccd_enabled(True)
        )
        handle = self.world.rigid_bodies.insert(body)
        collider = (
            api.Collider.new(self.shapes[id(shape)])
            .mass(max(0.12, shape.volume / self.scale**3))
            .friction(0.48)
            .restitution(0.04)
        )
        self.world.colliders.insert_with_parent(
            collider, handle, self.world.rigid_bodies
        )
        self.bodies.append((handle, shape))
        return len(self.bodies) - 1

    def advance(self, seconds, gravity):
        self.world.gravity = (0, 0, -gravity / self.scale)
        for i in range(round(seconds * self.hz)):
            if i % 60 == 0:
                raise_if_cancelled()
            self.world.step()

    def pose(self, index):
        handle, shape = self.bodies[index]
        body = self.world.rigid_bodies[handle]
        rotation = body.rotation
        offset = rotation.transform_vector(shape.center).to_tuple()
        position = tuple(
            round(v * self.scale - c, 7)
            for v, c in zip(body.translation.to_tuple(), offset, strict=True)
        )
        angles = tuple(round(math.degrees(a), 7) for a in rotation.euler_angles)
        if not all(map(math.isfinite, (*position, *angles))):
            raise ValueError("Simulation produced a non-finite placement.")
        return Pose(position, angles)
