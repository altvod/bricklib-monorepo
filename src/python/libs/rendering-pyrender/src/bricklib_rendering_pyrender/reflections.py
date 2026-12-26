"""Shared finite reflection panels for OpenGL and Cycles."""

from itertools import product


def _frame(scene, np):
    # Avoid pyrender Mesh.bounds (np.infty on NumPy 2). Transform each local
    # box, excluding the floor, line overlays and camera from the rig scale.
    corners = {}
    lo, hi = np.full(3, np.inf), np.full(3, -np.inf)
    for node in scene.mesh_nodes:
        if not getattr(node.mesh, "_bricklib_surface", False):
            continue
        key = id(node.mesh)
        if key not in corners:
            points = [p.positions for p in node.mesh.primitives]
            lower = np.min([v.min(axis=0) for v in points], axis=0)
            upper = np.max([v.max(axis=0) for v in points], axis=0)
            corners[key] = np.array(list(product(*zip(lower, upper, strict=True))))
        pose = scene.get_pose(node)
        xyz = corners[key] @ pose[:3, :3].T + pose[:3, 3]
        lo = np.minimum(lo, xyz.min(axis=0))
        hi = np.maximum(hi, xyz.max(axis=0))
    if not corners or max(hi - lo) <= 0:
        return None
    return np.array([*((hi + lo) / 2), max(hi - lo)], dtype=np.float32)


def reflection_rig(scene, np):
    """Return center/scale, environment multiplier and packed panel rows."""
    settings = getattr(scene, "_bricklib_reflections", None)
    if settings is None or settings.mode == "current":
        return None
    ambient = scene._bricklib_ambient
    if not ambient[4].any():
        return None
    frame = _frame(scene, np)
    if frame is None:
        return None
    exposure = 2.0**settings.exposure_ev
    strength = max(ambient[4]) / (0.65 * max(ambient[0]))
    basis = np.eye(3)
    if settings.orientation == "camera":
        # Local X faces the viewer, Y points right and Z points up.
        basis = scene.get_pose(scene.main_camera_node)[:3, [2, 0, 1]]
    panels = []

    def add(azimuth, elevation, width, height, power, distance, roll, cool=0):
        az, el, tilt = np.radians(
            [azimuth + settings.rotation_degrees, elevation, roll]
        )
        normal = basis @ np.array(
            [np.cos(el) * np.cos(az), np.cos(el) * np.sin(az), np.sin(el)]
        )
        axis = basis @ np.array([-np.sin(az), np.cos(az), 0])
        right = axis * np.cos(tilt) + np.cross(normal, axis) * np.sin(tilt)
        up = np.cross(normal, right)
        level = 0.25 + (power - 0.25) * settings.contrast
        color = (
            np.array([1 - 0.08 * cool, 1, 1 + 0.1 * cool]) * level * exposure * strength
        )
        panels.append(
            [[*normal, distance], [*right, width / 2], [*up, height / 2], [*color, 0]]
        )

    def strip(azimuth, elevation, width, height, power, distance, roll, cool):
        if settings.strip_intensity:
            add(
                azimuth,
                elevation,
                width,
                height,
                power * settings.strip_intensity,
                distance,
                roll,
                cool,
            )

    # Rectangles use full extents in units of the longest scene dimension.
    # Narrow lights carry the highlights. Moderate the broad fill on matte parts.
    if settings.mode in ("soft-studio", "product-studio"):
        add(140, 46, 1.85, 1.2, 3.0, 1.7, -14, -1)
        add(-60, 16, 1.18, 1.9, 2.1, 1.7, 7, 1)
        add(21, -16, 0.69, 1.65, 2.45, 1.7, -12, 1)
        add(-163, -14, 0.72, 1.75, 2.1, 1.7, 12, -1)
        add(107, -8, 1.0, 1.4, 2.15, 1.7, 0, 1)
    if settings.mode == "product-studio":
        for a in [35, 126, -145, -55]:
            add(a, -12, 0.27, 2.1, 0.003, 1.42, 8)
            strip(a + 7, -12, 0.085, 2, 10, 1.36, 8, 1)
        strip(-120, -25, 0.14, 1.8, 7.2, 1.41, 23, 1)
        add(-127, -25, 0.19, 1.75, 0.003, 1.45, 23)
        strip(-20, -8, 0.14, 2.1, 7.6, 1.36, -11, 1)
        add(-28, -8, 0.2, 2.1, 0.003, 1.39, -11)
        strip(171, 15, 0.13, 2.0, 8, 1.38, -9, -1)
        strip(-5, 12, 0.14, 1.9, 9, 1.38, 0, 1)
        add(140, 31, 2.0, 0.22, 0.006, 1.4, -12)
    if settings.mode == "high-contrast":
        add(125, 52, 2.05, 0.65, 9, 1.65, 22, -1)
        add(-50, 65, 1.7, 0.45, 6, 1.7, 0, 1)
        for a in [33, 123, -147, -57]:
            add(a, -8, 1.7, 2.4, 0.007, 1.62, -13)
            strip(a - 12, -12, 0.32, 2.25, 8.5, 1.42, -13, 1)
            strip(a - 2, -12, 0.054, 2.25, 13, 1.38, -13, -1)
            strip(a + 17, 4, 0.14, 1.66, 6, 1.43, 7, -1)
        strip(1, 20, 0.36, 1.25, 6.8, 1.4, 3, 1)

    # Approximate far-to-near compositing for the interactive filter.
    panels.sort(key=lambda rows: -rows[0][3])
    background = 1 - 0.87 * settings.contrast if settings.mode == "high-contrast" else 1
    return frame, exposure * background, np.array(panels, dtype=np.float32)
