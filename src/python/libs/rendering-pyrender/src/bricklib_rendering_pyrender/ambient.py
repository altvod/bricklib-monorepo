"""World-up hemispherical light and camera-space ambient occlusion."""

from pathlib import Path

from bricklib_rendering.lighting import AmbientLight
from bricklib_rendering_pyrender.material import linear_channel
from bricklib_rendering_pyrender.reflections import reflection_rig
from bricklib_rendering_pyrender.transmission import capture_background, dielectric_f0


def ambient_terms(lights, numpy):
    """Expand each light's (1 - h * down) * (1 - a * occlusion) per channel."""
    terms = numpy.zeros((6, 3))
    for light in lights:
        if isinstance(light, AmbientLight):
            h, a = light.hemisphere_strength, light.occlusion_strength
            r = light.reflection_strength
            color = light.color
            rgb = [linear_channel(c) for c in (color.red, color.green, color.blue)]
            terms += light.intensity * numpy.outer([1, h, a, h * a, r, r * a], rgb)
    # Preserve the renderer's original per-channel ambient ceiling.
    return terms / numpy.maximum(1, terms[0])


def _bind_reflections(program, rig):
    """Upload all rectangles once per program and frame, including resets."""
    if rig is None:
        program.set_uniform("panelCount", 0)
        return
    from OpenGL import GL  # noqa: PLC0415

    frame, gain, panels = rig
    program.set_uniform("panelFrame", frame)
    program.set_uniform("panelGain", float(gain))
    program.set_uniform("panelCount", len(panels))
    # pyrender's uniform setter supports individual vectors only.
    location = GL.glGetUniformLocation(program._program_id, "panelRows[0]")
    if location >= 0:
        GL.glUniform4fv(location, 4 * len(panels), panels)


def install_ambient(renderer, pyrender):
    """Share one opaque depth prepass across all lights and material variants."""
    forward = renderer._forward_pass
    bind = renderer._bind_lighting
    # Camera depth includes the floor, without the shadow caster exclusions
    # or edge bias installed around each regular frame.
    draw = renderer._bind_and_draw_primitive
    flags_type = pyrender.RenderFlags
    depth = None
    background = None
    rig = None
    configured = set()

    def forward_pass(scene, flags, seg_node_map=None):
        nonlocal depth, background, rig
        import numpy as np  # noqa: PLC0415

        configured.clear()
        rig = reflection_rig(scene, np)
        if flags & (flags_type.SEG | flags_type.DEPTH_ONLY | flags_type.FLAT) or (
            not scene._bricklib_ambient[2].any()
            and not any(
                hasattr(n.mesh, "_bricklib_transmission") for n in scene.mesh_nodes
            )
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
            if background is not None:
                background.delete()
                background = None
            depth.delete()
            depth = None

    def bind_lighting(scene, program, node, flags):
        nonlocal background
        optical = getattr(node.mesh, "_bricklib_transmission", None)
        if optical and background is None:
            background = capture_background(renderer, pyrender, flags)
        bind(scene, program, node, flags)
        if id(program) not in configured:
            _bind_reflections(program, rig)
            configured.add(id(program))
        if getattr(program, "_bricklib_bevel", False):
            program.set_uniform("bevelRadius", node.mesh._bricklib_bevel_radius)
        strength = getattr(node.mesh, "_bricklib_specular", 0.5)
        program.set_uniform(
            "dielectricF0", dielectric_f0(optical.ior if optical else 1.5, strength)
        )
        program.set_uniform("transmissionWeight", optical.weight if optical else 0.0)
        if optical:
            renderer._bind_texture(background, "opaqueColor", program)
            program.set_uniform("transmissionIOR", optical.ior)
            program.set_uniform("transmissionHaze", optical.haze)
            program.set_uniform("sheetThickness", node.mesh._bricklib_thickness)
        _, hemisphere, occlusion, cross, reflection, blocked = scene._bricklib_ambient
        # The floor and illustration strips are separate receiver materials.
        if not getattr(node.mesh, "_bricklib_surface", False):
            reflection = blocked = reflection * 0
        program.set_uniform("studioLight", reflection)
        program.set_uniform("occludedStudio", blocked)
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
            if not node.mesh.is_visible or hasattr(node.mesh, "_bricklib_transmission"):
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


def specialize_ambient(program, directions):
    """Share dielectric reflectance and diffuse coverage across lighting passes."""
    load = program._load

    def source(filename):
        text = load(filename)
        if Path(filename).name != "mesh.frag":
            return text
        anchor = "color.xyz += base_color.xyz * ambient_light;"
        if text.count(anchor) != 1 or text.count("void main()") != 1:
            raise RuntimeError("Unsupported pyrender ambient shader")
        # Transmission replaces diffuse light only. Surface highlights and
        # environment reflections are evaluated once, even on a clear pane.
        direct = "vec3 dialectric_spec = vec3(min_roughness);"
        diffuse = "base_color.rgb * (1 - min_roughness)"
        if text.count(direct) != 1 or text.count(diffuse) != 1:
            raise RuntimeError("Unsupported pyrender material shader")
        text = text.replace(direct, "vec3 dialectric_spec = vec3(dielectricF0);")
        text = text.replace(
            diffuse,
            "base_color.rgb * (1.0 - dielectricF0) * (1.0 - transmissionWeight)",
        )
        return text.replace(
            "void main()", _GLSL.replace("AO_COUNT", str(directions)) + "void main()"
        ).replace(
            anchor,
            "color.xyz += indirectLight(n, base_color.rgb, metallic, roughness);",
        )

    program._load = source


_GLSL = """
uniform float dielectricF0;
uniform float transmissionWeight;
uniform mat4 V;
uniform mat4 P;
// Interpolated shading normals must not tilt the receiver plane.
vec3 faceNormal() {
    vec3 n = cross(dFdx(frag_position), dFdy(frag_position));
    return dot(n,n) > 0.0 ? normalize(n) : normalize(get_normal());
}
uniform sampler2D cameraDepth;
uniform vec3 hemisphereLight;
uniform vec3 occludedLight;
uniform vec3 occludedHemisphere;
uniform vec3 studioLight;
uniform vec3 occludedStudio;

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
    const int directions = AO_COUNT;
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

// World-space studio with a broad overhead panel, side strip and floor bounce.
// Widen each panel as roughness increases, conserving integrated lobe energy.
float panel(vec3 ray, vec3 axis, float width, float blur) {
    float spread = width + blur;
    return width / spread * exp((dot(ray, normalize(axis)) - 1.0) / spread);
}

// Four rows per rectangle: normal and distance, two in-plane axes
// with half widths, then scene-linear radiance.
uniform vec4 panelRows[80];
uniform int panelCount;
uniform vec4 panelFrame;
uniform float panelGain;
vec3 reflectPanels(vec3 bg,vec3 ray,float rough) {
    vec3 pos=(frag_position-panelFrame.xyz)/panelFrame.w;
    // The studio multiplier below includes ambient intensity and reflectivity.
    // Normalize card power to the reference studio before applying occlusion.
    float scale = 1.0 / max(max(studioLight.r,studioLight.g),
                            max(studioLight.b,0.00001));
    bg *= panelGain;
    for (int i=0; i<panelCount; ++i) {
        vec4 n=panelRows[4*i];
        float facing=dot(ray,n.xyz);
        if (facing<0.03) continue;
        float t=(n.w-dot(pos,n.xyz))/facing;
        vec3 q=pos+t*ray;
        vec4 u=panelRows[4*i+1], v=panelRows[4*i+2];
        vec2 xy=abs(vec2(dot(q,u.xyz),dot(q,v.xyz)));
        vec2 halfSize=vec2(u.w,v.w);
        float b=max(.003,t*rough*rough*.98);
        vec2 a=smoothstep(-b,b,halfSize-xy)-smoothstep(-b,b,-halfSize-xy);
        bg=mix(bg,panelRows[4*i+3].rgb*scale,a.x*a.y);
    }
    return bg;
}

vec3 studioReflection(vec3 n, vec3 base, float metal, float rough) {
    vec3 eye = P[3][3] == 1.0 ? transpose(mat3(V))[2]
                              : normalize(cam_pos - frag_position);
    vec3 ray = reflect(-eye, n);
    float blur = 0.55 * pow(rough, 4.0);
    float sky = smoothstep(-0.2 - blur, 0.65 + blur, ray.z);
    float key = panel(ray, vec3(-0.65, 0.45, 0.8), 0.12, blur);
    float fill = panel(ray, vec3(0.9, -0.5, 0.25), 0.045, blur);
    // A tall softbox spans the horizon and reads on vertical cylinder walls.
    float strip = panel(ray, vec3(1.0, 0.15, -0.3), 0.075, blur);
    vec3 radiance = vec3(0.32 + 0.85 * sky)
                  + vec3(7.5, 7.3, 7.0) * key + vec3(4.0, 4.3, 4.6) * fill
                  + vec3(15.0, 15.3, 15.75) * strip;
    if (panelCount > 0 && any(greaterThan(studioLight,vec3(0.0))))
        radiance=reflectPanels(radiance,ray,rough);
    vec3 f0 = mix(vec3(dielectricF0), base, metal);
    float grazing = pow(1.0 - clamp(dot(n, eye), 0.0, 1.0), 5.0);
    vec3 fresnel = mix(f0, max(vec3(1.0 - rough), f0), grazing);
    return radiance * fresnel;
}

vec3 indirectLight(vec3 shadingNormal, vec3 base, float metal, float rough) {
    vec3 normal = faceNormal();
    float down = 0.5 * (1.0 - shadingNormal.z);
    vec3 light = ambient_light - down * hemisphereLight;
    float ao = 0.0;
    if (any(greaterThan(occludedLight, vec3(0.0))))
        ao = ambientOcclusion(normal);
    light -= ao * (occludedLight - down * occludedHemisphere);
    vec3 reflected = studioReflection(shadingNormal, base, metal, rough);
    float diffuse = 1.0 - transmissionWeight * (1.0 - metal);
    return base * diffuse * max(light, vec3(0.0))
         + reflected * (studioLight - ao * occludedStudio);
}
"""
