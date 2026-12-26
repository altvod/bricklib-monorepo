"""Object-space speck shading for pyrender's metallic/roughness pass."""

from bisect import bisect_left
from math import pi

from bricklib_rendering_pyrender.material import linear_channel

# Nearest-center distance quantiles in unit cells with one uniform point
# per cell. Estimated from 200k uniform samples (numpy default_rng seed 42)
# and their 26 neighbor cells. At low density use sphere volume directly.
_FRACTIONS = (0.05, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 0.95, 0.99, 0.999, 1.0)
_RADII = (
    0.2284,
    0.2901,
    0.3693,
    0.4275,
    0.4777,
    0.5244,
    0.5697,
    0.6174,
    0.6715,
    0.7429,
    0.7986,
    0.8956,
    0.9916,
    1.05,
)


def _radius(fraction):
    i = bisect_left(_FRACTIONS, fraction)
    if i == 0:
        return (fraction * 3 / (4 * pi)) ** (1 / 3)
    t = (fraction - _FRACTIONS[i - 1]) / (_FRACTIONS[i] - _FRACTIONS[i - 1])
    return _RADII[i - 1] + t * (_RADII[i] - _RADII[i - 1])


def speck_uniforms(specks, numpy):
    """Composite over remaining base area so later colors retain their share."""
    remaining = 1.0
    result = []
    for item in reversed(specks):
        fraction = min(1.0, item.coverage / remaining) if remaining > 0 else 1.0
        remaining -= item.coverage
        c = item.color
        result.append(
            (
                numpy.array(
                    [
                        linear_channel(c.red),
                        linear_channel(c.green),
                        linear_channel(c.blue),
                        fraction,
                    ]
                ),
                numpy.array([item.size, _radius(fraction)]),
            )
        )
    return tuple(reversed(result))


SPECK_GLSL = """
uniform vec4 speckColor[COUNT];
uniform vec2 speckShape[COUNT];

vec3 speckled(vec3 base) {
    float pixel = max(length(dFdx(objectPosition)), length(dFdy(objectPosition)));
    for (int i=0; i<COUNT; ++i) {
        float diameter = speckShape[i].x;
        float radius = speckShape[i].y;
        float fraction = speckColor[i].a;
        float fade = smoothstep(0.25, 1.0, pixel/diameter);
        float mask = fraction;
        if (fade < 1.0 && fraction < 1.0) {
            float scale = 2.0 * radius / diameter;
            vec3 p = objectPosition * scale;
            float nearest = 4.0;
            for (int x=-1; x<=1; ++x)
            for (int y=-1; y<=1; ++y)
            for (int z=-1; z<=1; ++z) {
                ivec3 cell = ivec3(floor(p)) + ivec3(x,y,z);
                vec3 delta = p - vec3(cell) - centerOffset(cell,i);
                nearest = min(nearest, dot(delta,delta));
            }
            float w = max(0.000001, 0.5 * pixel * scale);
            float edge = smoothstep(radius-w, radius+w, sqrt(nearest));
            mask = mix(1.0-edge, fraction, fade);
        }
        base = mix(base, speckColor[i].rgb, mask);
    }
    return base;
}
"""
