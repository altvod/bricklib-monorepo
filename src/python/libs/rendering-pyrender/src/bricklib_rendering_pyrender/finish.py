"""Smooth connected face corners while preserving sharp creases."""

import math
from pathlib import Path

from bricklib_rendering_pyrender.surface import _insert

# Smaller than the default 30 degree outline threshold. A change to an
# illustration's line style must not alter the underlying surface lighting.
_SMOOTH_LIMIT = math.radians(20)


def _corner_indices(mesh, np):
    """Match both ends of each shared edge to the two incident triangles."""
    faces = mesh.face_adjacency
    vertices = mesh.faces[faces]
    endpoints = mesh.face_adjacency_edges[:, None, :, None]
    local = np.argmax(vertices[:, :, None, :] == endpoints, axis=-1)
    return 3 * faces[:, :, None] + local


def finish_geometry(mesh, np):
    """Generate per-corner shading data in pyrender's unindexed triangle order."""
    corners = _corner_indices(mesh, np)
    smooth = mesh.face_adjacency_angles < _SMOOTH_LIMIT
    normals = np.repeat(mesh.face_normals, 3, axis=0)
    # Each connected fan at a vertex gets its own angle-weighted normal.
    # Joining whole faces instead would smooth across a crease ending mid-fan.
    pairs = corners[smooth].transpose(0, 2, 1).reshape(-1, 2)
    if len(pairs):
        groups = np.arange(len(normals))
        while True:
            a, b = groups[pairs].T
            if np.array_equal(a, b):
                break
            np.minimum.at(groups, np.maximum(a, b), np.minimum(a, b))
            groups = groups[groups]
        sums = np.zeros_like(normals)
        np.add.at(sums, groups, normals * mesh.face_angles.reshape(-1, 1))
        weighted = sums[groups]
        lengths = np.linalg.norm(weighted, axis=1, keepdims=True)
        np.divide(weighted, lengths, out=normals, where=lengths > 1e-10)
    return normals, _edge_distances(mesh, corners, smooth, np)


def _edge_distances(mesh, corners, smooth, np):
    """Interpolate distance from each convex crease in units of bevel radius."""
    angles = mesh.face_adjacency_angles
    active = ~smooth & mesh.face_adjacency_convex & (angles < math.radians(155))
    faces = mesh.face_adjacency[active].reshape(-1)
    opposite = (3 - (corners[active] % 3).sum(axis=-1)).reshape(-1)
    edges = mesh.vertices[mesh.face_adjacency_edges[active]]
    lengths = np.linalg.norm(edges[:, 0] - edges[:, 1], axis=1)
    # A circular fillet touches each face at radius * tan(turn / 2).
    scale = lengths * np.tan(angles[active] / 2)
    heights = 2 * mesh.area_faces[faces] / np.maximum(scale.repeat(2), 1e-10)
    data = np.full((len(mesh.faces), 3, 4), 10.0, dtype=np.float32)
    data[faces, :, opposite] = 0
    data[faces, opposite, opposite] = heights
    data[:, :, 3] = 1
    return data.reshape(-1, 4)


def specialize_edges(program):
    """Brick surfaces have no normal map, leaving the tangent channel free."""
    program._bricklib_bevel = True
    load = program._load

    def source(filename):
        text = load(filename)
        if Path(filename).name == "mesh.vert":
            text = _insert(text, "out vec3 frag_position;", "out vec3 edgeDistances;")
            return _insert(text, "void main()\n{", "    edgeDistances = tangent.xyz;")
        if Path(filename).name == "mesh.frag":
            return _insert(text, "vec3 n = normalize(get_normal());", _BEVEL).replace(
                "in vec3 frag_position;",
                "in vec3 frag_position;\nin vec3 edgeDistances;\n"
                "uniform float bevelRadius;",
            )
        return text

    program._load = source


_BEVEL = """
    if (bevelRadius > 0.0) {
        // Invert the screen-space Jacobian to recover inward gradients on the
        // triangle. Their inverse lengths give the bend toward the edge bisector.
        vec3 ex = dFdx(frag_position), ey = dFdy(frag_position);
        vec3 plane = faceNormal();
        vec3 u = cross(ey, plane), v = cross(plane, ex);
        float area = max(dot(u, ex), 1e-12);
        vec3 sx = dFdx(edgeDistances), sy = dFdy(edgeDistances);
        float radius = bevelRadius; // mm
        for (int i = 0; i < 3; ++i) {
            vec3 g = (u * sx[i] + v * sy[i]) / area;
            // Conserve coverage when the rounded lip is smaller than one pixel.
            float width = max(radius, 0.8 * (abs(sx[i]) + abs(sy[i])));
            float coverage = 1.0 - smoothstep(0.0, width, edgeDistances[i]);
            float weight = radius / width * coverage;
            n -= weight * g / max(dot(g,g), 0.5);
        }
        n = normalize(n);
    }
"""


def line_strips(primitive, camera, pose, size, np):
    """Expand GL_LINES into camera-facing strips about one output pixel wide."""
    points = primitive.positions[
        np.asarray(primitive.indices, dtype=int).reshape(-1, 2)
    ]
    start, end = points[:, 0], points[:, 1]
    across = np.cross(end - start, pose[:3, 2])
    lengths = np.linalg.norm(across, axis=1, keepdims=True)
    if hasattr(camera, "ymag"):
        half_width = camera.ymag / size.height_px
    else:
        depth = ((pose[:3, 3] - (start + end) * 0.5) @ pose[:3, 2])[:, None]
        half_width = depth * math.tan(camera.yfov / 2) / size.height_px
    offset = across * half_width / np.maximum(lengths, 1e-10)
    vertices = np.stack(
        [start - offset, start + offset, end - offset, end + offset], axis=1
    )
    faces = 4 * np.arange(len(points))[:, None] + [0, 1, 2, 2, 1, 3]
    return vertices.reshape(-1, 3), faces.reshape(-1, 3)
