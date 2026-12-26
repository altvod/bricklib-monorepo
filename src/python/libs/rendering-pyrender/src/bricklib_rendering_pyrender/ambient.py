"""World-up hemispherical light and camera-space ambient occlusion."""

from pathlib import Path

from bricklib_rendering.lighting import AmbientLight
from bricklib_rendering_pyrender.material import linear_channel


def ambient_terms(lights, numpy):
    """Expand each light's (1 - h * down) * (1 - a * occlusion) per channel."""
    terms = numpy.zeros((4, 3))
    for light in lights:
        if isinstance(light, AmbientLight):
            h, a = light.hemisphere_strength, light.occlusion_strength
            color = light.color
            rgb = [linear_channel(c) for c in (color.red, color.green, color.blue)]
            terms += light.intensity * numpy.outer([1, h, a, h * a], rgb)
    # Preserve the renderer's original per-channel ambient ceiling.
    return terms / numpy.maximum(1, terms[0])


def install_ambient(renderer, pyrender):
    """Share one opaque depth prepass across all lights and material variants."""
    forward = renderer._forward_pass
    bind = renderer._bind_lighting
    # Camera depth includes the floor, without the shadow caster exclusions
    # or edge bias installed around each regular frame.
    draw = renderer._bind_and_draw_primitive
    flags_type = pyrender.RenderFlags
    depth = None

    def forward_pass(scene, flags, seg_node_map=None):
        nonlocal depth
        if (
            flags & (flags_type.SEG | flags_type.DEPTH_ONLY | flags_type.FLAT)
            or not scene._bricklib_ambient[2].any()
        ):
            return forward(scene, flags, seg_node_map)
        from OpenGL import GL  # noqa: PLC0415

        depth = pyrender.Texture(
            width=renderer.viewport_width,
            height=renderer.viewport_height,
            source_channels="D",
            data_format=GL.GL_FLOAT,
        )
        try:
            depth._add_to_context()
            _camera_depth(renderer, scene, depth, draw, flags_type.DEPTH_ONLY, GL)
            return forward(scene, flags, seg_node_map)
        finally:
            depth.delete()
            depth = None

    def bind_lighting(scene, program, node, flags):
        bind(scene, program, node, flags)
        _, hemisphere, occlusion, cross = scene._bricklib_ambient
        program.set_uniform("hemisphereLight", hemisphere)
        program.set_uniform("occludedLight", occlusion)
        program.set_uniform("occludedHemisphere", cross)
        if depth is not None:
            renderer._bind_texture(depth, "cameraDepth", program)

    renderer._forward_pass = forward_pass
    renderer._bind_lighting = bind_lighting


def _camera_depth(renderer, scene, depth, draw, flags, gl):
    """Reuse the shadow framebuffer after the light maps have been rendered."""
    renderer._configure_shadow_framebuffer()
    gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, renderer._shadow_fb)
    program = None
    try:
        depth._bind_as_depth_attachment()
        gl.glDrawBuffer(gl.GL_NONE)
        gl.glReadBuffer(gl.GL_NONE)
        gl.glViewport(0, 0, depth.width, depth.height)
        gl.glEnable(gl.GL_DEPTH_TEST)
        gl.glDepthMask(gl.GL_TRUE)
        gl.glDepthFunc(gl.GL_LESS)
        gl.glClear(gl.GL_DEPTH_BUFFER_BIT)
        view, projection = renderer._get_camera_matrices(scene)
        for node in scene.mesh_nodes:
            if not node.mesh.is_visible:
                continue
            for primitive in node.mesh.primitives:
                if primitive.material.alphaMode == "BLEND" or hasattr(
                    primitive, "_bricklib_edge_depth_bias"
                ):
                    continue
                program = renderer._get_primitive_program(primitive, flags, 0)
                program._bind()
                program.set_uniform("V", view)
                program.set_uniform("P", projection)
                draw(primitive, scene.get_pose(node), program, flags)
                renderer._reset_active_textures()
    finally:
        if program is not None:
            program._unbind()
        gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, 0)


def specialize_ambient(program):
    """Modify only the linear ambient contribution, leaving direct light intact."""
    load = program._load

    def source(filename):
        text = load(filename)
        if Path(filename).name != "mesh.frag":
            return text
        anchor = "color.xyz += base_color.xyz * ambient_light;"
        if text.count(anchor) != 1 or text.count("void main()") != 1:
            raise RuntimeError("Unsupported pyrender ambient shader")
        return text.replace("void main()", _GLSL + "void main()").replace(
            anchor, "color.xyz += base_color.xyz * indirectLight(n);"
        )

    program._load = source


_GLSL = """
uniform mat4 V;
uniform mat4 P;
uniform sampler2D cameraDepth;
uniform vec3 hemisphereLight;
uniform vec3 occludedLight;
uniform vec3 occludedHemisphere;

// Find the highest nearby occluder in each screen-space direction. Sampling
// logarithmically covers small grooves and broad contacts in the same pass.
float ambientOcclusion(vec3 normal) {
    vec3 center = (V * vec4(frag_position, 1.0)).xyz;
    vec3 viewNormal = mat3(V) * normal;
    ivec2 size = textureSize(cameraDepth, 0);
    vec4 clip = P * vec4(center, 1.0);
    vec2 pixel = (clip.xy / clip.w * 0.5 + 0.5) * vec2(size);
    float pixelsPerMM = 0.5 * float(size.y) * P[1][1] / clip.w;
    mat4 unproject = inverse(P);
    // A fixed screen-space pattern breaks up spokes on smooth surfaces.
    float phase = fract(52.982 * fract(dot(floor(pixel), vec2(0.06711, 0.00584))));
    const int directions = 24;
    float sum = 0.0;
    for (int i = 0; i < directions; i++) {
        float angle = 6.2831853 * (float(i) + phase) / float(directions);
        vec2 ray = vec2(cos(angle), sin(angle));
        float horizon = 0.0;
        float jitter = fract(phase + float(i) * 0.618034);
        float radius = max(1.0, pixelsPerMM * 0.15) * (1.0 + 0.45 * jitter);
        for (int j = 0; j < 11; j++) {
            if (radius > 18.0 * pixelsPerMM) break;
            ivec2 pos = ivec2(floor(pixel + ray * radius));
            if (any(lessThan(pos, ivec2(0))) || any(greaterThanEqual(pos, size)))
                break;
            radius *= 1.55;
            float depth = texelFetch(cameraDepth, pos, 0).r;
            if (depth >= 1.0) continue;
            vec2 uv = (vec2(pos) + 0.5) / vec2(size);
            vec4 samplePos = unproject * vec4(uv * 2.0 - 1.0, depth * 2.0 - 1.0, 1.0);
            vec3 delta = samplePos.xyz / samplePos.w - center;
            float d = max(length(delta), 0.001);
            float elevation = max(0.0, (dot(delta, viewNormal) - 0.015) / d - 0.035);
            float falloff = (1.0 - smoothstep(0.0, 18.0, d)) / (1.0 + 0.18 * d);
            horizon = max(horizon, elevation * falloff);
        }
        sum += horizon;
    }
    return min(1.0, 1.65 * sum / float(directions));
}

vec3 indirectLight(vec3 shadingNormal) {
    vec3 normal = normalize(get_normal());
    float down = 0.5 * (1.0 - shadingNormal.z);
    vec3 light = ambient_light - down * hemisphereLight;
    if (any(greaterThan(occludedLight, vec3(0.0))))
        light -= ambientOcclusion(normal) * (occludedLight - down * occludedHemisphere);
    return max(light, vec3(0.0));
}
"""
