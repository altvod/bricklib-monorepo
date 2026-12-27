"""Object-space shader variants for procedural grain and colored specks."""

from pathlib import Path
from zlib import crc32

import numpy as np

from bricklib_rendering_pyrender.specks import SPECK_GLSL


def install_surface_programs(renderer):
    """Select a program by population count and bind values per instance."""
    cache = renderer._program_cache
    select = renderer._get_primitive_program
    light = renderer._bind_lighting

    def select_program(primitive, flags, program_flags):
        cache.transmission = hasattr(primitive, "_bricklib_transmission")
        cache.layers = getattr(primitive, "_bricklib_layers", None)
        cache.grain = getattr(primitive, "_bricklib_grain", None)
        cache.specks = getattr(primitive, "_bricklib_specks", ())
        try:
            return select(primitive, flags, program_flags)
        finally:
            cache.specks = ()
            cache.layers = None
            cache.grain = None
            cache.transmission = False

    def bind_lighting(scene, program, node, flags):
        light(scene, program, node, flags)
        if getattr(program, "_bricklib_surface_shader", False):
            # Nodes are named <object id>/<part index>. Share across parts.
            name = (node.name or "").rsplit("/", 1)[0]
            program.set_uniform("objectSeed", crc32(name.encode()) & 0x7FFFFFFF)
            if layers := program._bricklib_layers:
                program.set_uniform(
                    "printDirection", np.asarray(layers.direction, dtype=float)
                )
                program.set_uniform("layerHeight", layers.layer_height_mm)
                program.set_uniform("layerStrength", layers.strength)
            if program._bricklib_grain is not None:
                program.set_uniform("surfaceGrain", program._bricklib_grain)
            for i, (color, shape) in enumerate(program._bricklib_values):
                program.set_uniform(f"speckColor[{i}]", color)
                program.set_uniform(f"speckShape[{i}]", shape)

    renderer._get_primitive_program = select_program
    renderer._bind_lighting = bind_lighting


def specialize_program(program, count, grain, layers=False):
    """Extend the installed pyrender shader after its define substitution."""
    load = program._load

    def source(filename):
        text = load(filename)
        if Path(filename).name == "mesh.vert":
            if layers:
                text = _insert(
                    text,
                    "out vec3 frag_position;",
                    "uniform vec3 printDirection;\nout vec4 printAxis;",
                )
                text = _insert(
                    text,
                    "mat4 N = transpose(inverse(M * inst_m));",
                    "printAxis = vec4(mat3(N) * printDirection, "
                    "dot(position, printDirection));",
                )
            if grain:
                text = _insert(text, "out vec3 frag_position;", "out mat3 grainFrame;")
                text = _insert(
                    text,
                    "mat4 N = transpose(inverse(M * inst_m));",
                    "grainFrame = mat3(N);",
                )
            return _insert(
                _insert(text, "out vec3 frag_position;", "out vec3 objectPosition;"),
                "void main()\n{",
                "objectPosition = position;",
            )
        if Path(filename).name == "mesh.frag":
            code = _COMMON
            if layers:
                code += _LAYERS
                text = _insert(
                    text,
                    "float roughness = material.roughness_factor;",
                    "vec3 relief = layerRelief(normalize(get_normal())); "
                    "roughness += relief.y;",
                )
                text = _insert(
                    text,
                    "vec4 base_color = material.base_color_factor;",
                    "base_color.rgb *= 1.0 - relief.z;",
                )
                text = _insert(
                    text,
                    "vec3 n = normalize(get_normal());",
                    "n = printedNormal(n, relief.x);",
                )
            if count:
                code += SPECK_GLSL.replace("COUNT", str(count))
                text = _insert(
                    text,
                    "vec4 base_color = material.base_color_factor;",
                    "base_color.rgb = speckled(base_color.rgb);",
                )
            if grain:
                code += _GRAIN
                text = _insert(
                    text,
                    "float roughness = material.roughness_factor;",
                    "vec4 grain = surfaceNoise(); "
                    "roughness += grain.w * surfaceGrain.z;",
                )
                text = _insert(
                    text,
                    "vec4 base_color = material.base_color_factor;",
                    "base_color.rgb *= 1.0 + grain.w * surfaceGrain.y;",
                )
                text = _insert(
                    text,
                    "vec3 n = normalize(get_normal());",
                    "vec3 g = grainFrame * grain.xyz; "
                    "n = normalize(n - surfaceGrain.w * (g - n * dot(n, g)));",
                )
            return _insert(text, "in vec3 frag_position;", code)
        return text

    program._load = source
    program._bricklib_surface_shader = True


def _insert(text, anchor, code):
    if text.count(anchor) != 1:
        raise RuntimeError(f"Unsupported pyrender shader, expected {anchor!r}")
    return text.replace(anchor, anchor + "\n" + code)


_COMMON = """
in vec3 objectPosition;
uniform int objectSeed;

// Mix integer cell coordinates before converting to floating point.
vec3 centerOffset(ivec3 cell, int layer) {
    uvec3 v = uvec3(cell) * 1664525u + uint(objectSeed) + uint(layer)*1013904223u;
    v ^= v.yzx * 2246822519u;
    v ^= v.zxy * 3266489917u;
    v ^= v >> 16u;
    v *= 2246822519u;
    v ^= v >> 13u;
    return vec3(v & 16777215u) / 16777216.0;
}

"""

_LAYERS = """
in vec4 printAxis;
uniform float layerHeight;
uniform float layerStrength;

// Match the Cycles profile. Return slope, roughness change and groove shading.
vec3 layerRelief(vec3 n) {
    float layer = printAxis.w / layerHeight;
    float footprint = length(vec2(dFdx(layer), dFdy(layer)));
    float visible = 1.0 - smoothstep(0.15, 0.45, footprint);
    float harmonic = 1.0 - smoothstep(0.075, 0.225, footprint);
    float phase = 6.2831853 * layer;
    float wave = sin(phase);
    // Broad crowns and narrow grooves. Filter the second harmonic separately.
    float slope = 0.1 * layerStrength * visible * cos(phase)
                * (1.0 - 0.35 * harmonic * wave);
    float side = length(cross(n, normalize(printAxis.xyz)));
    float amount = layerStrength * side;
    float groove = 0.5 * (1.0 - wave) * visible;
    return vec3(slope, amount * (0.024 * groove + 0.035 * (1.0 - visible)),
                amount * 0.045 * groove);
}

vec3 printedNormal(vec3 n, float slope) {
    vec3 axis = normalize(printAxis.xyz);
    return normalize(n - slope * (axis - n*dot(axis, n)));
}
"""

_GRAIN = """
in mat3 grainFrame;
uniform vec4 surfaceGrain;

// Interpolate a random height field and its analytic gradient. The gradient
// perturbs only the tangent component of the material's lighting normal.
vec4 grainLayer(vec3 p, int layer) {
    ivec3 cell = ivec3(floor(p));
    vec3 f = fract(p);
    vec3 t = f*f*(3.0 - 2.0*f);
    vec3 dt = 6.0*f*(1.0-f);
    vec4 result = vec4(0.0);
    for (int i = 0; i < 8; ++i) {
        ivec3 corner = ivec3(i & 1, (i >> 1) & 1, i >> 2);
        vec3 w = mix(1.0-t, t, vec3(corner));
        vec3 dw = (2.0*vec3(corner)-1.0)*dt;
        float height = 2.0*centerOffset(cell + corner, layer).x - 1.0;
        result += height * vec4(dw * w.yzx * w.zxy, w.x*w.y*w.z);
    }
    return result;
}

vec4 surfaceNoise() {
    vec3 p = objectPosition / surfaceGrain.x;
    float pixel = max(length(dFdx(p)), length(dFdy(p)));
    // Suppress unresolved frequencies before they can shimmer in motion.
    float fine = 1.0 - smoothstep(0.25, 1.0, pixel);
    float broad = 1.0 - smoothstep(0.25, 1.0, pixel * 0.4);
    vec4 grain = vec4(0.0);
    if (fine > 0.0) grain += 0.75 * fine * grainLayer(p, 71);
    if (broad > 0.0) grain += 0.25 * broad * grainLayer(p * 0.4, 73);
    return grain;
}
"""
