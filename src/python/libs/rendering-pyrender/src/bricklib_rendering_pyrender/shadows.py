"""Directional shadow projection and depth comparisons for pyrender."""

from pathlib import Path


def fitted_light_matrices(scene, numpy, fallback):
    """Cache each light's fit for one frame, including all material draws."""
    matrices = {}
    casters = [
        (node.mesh.bounds, scene.get_pose(node))
        for node in scene.mesh_nodes
        if node.mesh.is_visible and not getattr(node.mesh, "_bricklib_floor", False)
    ]
    if not casters:
        return fallback

    bounds = numpy.array([bounds for bounds, _ in casters])
    poses = numpy.array([pose for _, pose in casters])
    centers = bounds.mean(axis=1)
    radii = (bounds[:, 1] - bounds[:, 0]) / 2

    def light_matrices(scene, light_node, flags):
        if light_node not in matrices:
            # Project local bounding boxes directly onto the light's axes.
            # The floor receives along the same rays, even beyond the far plane.
            axes = scene.get_pose(light_node)[:3, :3].T
            rotations = axes @ poses[:, :3, :3]
            mid = (rotations @ centers[..., None])[..., 0] + poses[:, :3, 3] @ axes.T
            extent = (abs(rotations) @ radii[..., None])[..., 0]
            low = (mid - extent).min(axis=0)
            high = (mid + extent).max(axis=0)
            # Guard the filter footprint and keep planar casters nondegenerate.
            span = high - low
            half = numpy.maximum(span * 0.51, max(span.max(), 1e-6) * 0.01)
            view = numpy.eye(4)
            view[:3, :3] = axes
            view[:3, 3] = -(low + high) / 2
            projection = numpy.diag([1 / half[0], 1 / half[1], -1 / half[2], 1])
            matrices[light_node] = view, projection
        return matrices[light_node]

    return light_matrices


def install_shadow_controls(renderer):
    """Match pyrender's directional slots, including its per-object light limit."""
    bind = renderer._bind_lighting

    def bind_lighting(scene, program, node, flags):
        bind(scene, program, node, flags)
        if "DIRECTIONAL_LIGHT_SHADOWS" not in program.defines:
            return
        limit = program.defines["MAX_DIRECTIONAL_LIGHTS"]
        # Shadowed scenes support only directional light nodes. Ambient
        # illumination is a scene property and has no node.
        lights = scene.light_nodes
        if len(lights) > limit:
            lights = renderer._sorted_nodes_by_distance(scene, lights, node)[:limit]
        for index, light in enumerate(lights):
            program.set_uniform(
                f"directional_lights[{index}].shadow_radius",
                light.light._bricklib_shadow_radius,
            )

    renderer._bind_lighting = bind_lighting


def specialize_shadows(program, samples):
    """Replace pyrender's directional lookup only in shadowed material programs."""
    load = program._load

    def source(filename):
        text = load(filename)
        if Path(filename).name != "mesh.frag":
            return text
        anchor = "float shadow_calc("
        call = """shadow_calc(
            directional_lights[i].light_matrix,
            directional_lights[i].shadow_map,
            nl
        )"""
        if text.count(anchor) != 1 or text.count(call) != 1:
            raise RuntimeError("Unsupported pyrender directional shadow shader")
        light = "struct DirectionalLight {"
        if text.count(light) != 1:
            raise RuntimeError("Unsupported pyrender directional light structure")
        text = text.replace(light, light + "\n    float shadow_radius;")
        return text.replace(
            anchor,
            _GLSL.replace("SEARCH_COUNT", str(samples)).replace(
                "FILTER_COUNT", str(2 * samples)
            )
            + anchor,
        ).replace(
            call,
            "bricklibShadow(directional_lights[i].light_matrix, "
            "directional_lights[i].shadow_map, faceNormal(), "
            "directional_lights[i].shadow_radius)",
        )

    program._load = source


# Percentage-closer soft shadows for orthographic lights. Negative radius
# disables shadowing. Zero retains the 3x3 bilinear contact filter.
_GLSL = """
// Sunflower disk samples. Rotate the pattern per shadow texel to break up
// bands without changing the pattern as the viewing camera moves.
vec2 diskSample(int i, int count, float phase) {
    float angle = float(i) * 2.39996323 + phase;
    return sqrt((float(i) + 0.5) / float(count)) * vec2(cos(angle), sin(angle));
}

float blockerGap(sampler2D depths, vec2 pixel, float z, vec2 slope, vec2 offset) {
    ivec2 pos = ivec2(floor(pixel + offset + 0.5));
    if (any(lessThan(pos, ivec2(0))) ||
        any(greaterThanEqual(pos, textureSize(depths, 0))))
        return 0.0;
    float depth = texelFetch(depths, pos, 0).r;
    float gap = z + dot(slope, vec2(pos) - pixel) - depth;
    return (depth < 1.0 && gap > 0.00001) ? gap : 0.0;
}

float bricklibShadow(mat4 lightMatrix, sampler2D depths, vec3 normal, float radius) {
    if (radius < 0.0) return 0.0;
    vec3 uvz = (lightMatrix * vec4(frag_position, 1.0)).xyz * 0.5 + 0.5;
    // Convert light-space depth separation to a disk radius in texels.
    mat3 axes = transpose(mat3(lightMatrix));
    vec2 spread = radius * vec2(length(axes[0]), length(axes[1])) / length(axes[2]);
    // Limit the search to one eighth of each map axis for extreme angles.
    vec2 search = min(vec2(0.125), spread * max(uvz.z, 0.0));
    if (any(lessThan(uvz.xy, -search)) || any(greaterThan(uvz.xy, 1.0 + search)))
        return 0.0;
    ivec2 size = textureSize(depths, 0);
    vec2 pixel = uvz.xy * vec2(size) - 0.5;
    vec3 plane = transpose(inverse(mat3(lightMatrix))) * normal;
    if (plane.z >= 0.0) return 0.0;
    vec2 slope = -plane.xy / plane.z / vec2(size);
    // At a smooth join, the adjacent facet can sit just above the local
    // receiver plane. Allow the normal deviation over the contact footprint.
    float bend = length(cross(normal, normalize(get_normal())));
    float texelDepth = length(axes[2]) / (length(axes[0]) * float(size.x));
    uvz.z -= min(0.35, 3.0 * bend) * length(vec3(slope, texelDepth));
    float shadow = 0.0;
    if (radius > 0.0) {
        const int searchSamples = SEARCH_COUNT;
        const int filterSamples = FILTER_COUNT;
        float seed = dot(floor(pixel), vec2(0.06711, 0.00584));
        float phase = 6.2831853 * fract(52.982 * fract(seed));
        float gap = blockerGap(depths, pixel, uvz.z, slope, vec2(0));
        float count = gap > 0.0 ? 1.0 : 0.0;
        for (int i = 0; i < searchSamples; ++i) {
            vec2 offset = diskSample(i, searchSamples, phase) * search * vec2(size);
            float d = blockerGap(depths, pixel, uvz.z, slope, offset);
            if (d > 0.0) {
                gap += d;
                count += 1.0;
            }
        }
        if (count > 0.0) {
            vec2 penumbra = min(search, spread * (gap / count)) * vec2(size);
            if (max(penumbra.x, penumbra.y) > 1.5) {
                for (int i = 0; i < filterSamples; ++i) {
                    vec2 offset = diskSample(i, filterSamples, phase) * penumbra;
                    if (blockerGap(depths, pixel, uvz.z, slope, offset) > 0.0)
                        shadow += 1.0;
                }
                return shadow / float(filterSamples);
            }
        }
    }
    // Preserve the filtered contact edge for sub-texel penumbras and size zero.
    for (int x = -1; x <= 2; ++x) {
        for (int y = -1; y <= 2; ++y) {
            ivec2 pos = ivec2(floor(pixel)) + ivec2(x, y);
            if (any(lessThan(pos, ivec2(0))) || any(greaterThanEqual(pos, size)))
                continue;
            vec2 delta = vec2(pos) - pixel;
            vec2 weight = min(vec2(1.0), 2.0 - abs(delta));
            float depth = texelFetch(depths, pos, 0).r;
            if (depth < 1.0 && depth + 0.00001 < uvz.z + dot(slope, delta))
                shadow += weight.x * weight.y;
        }
    }
    return shadow / 9.0;
}
"""
