"""Screen-space rough transmission for the interactive renderer."""

from pathlib import Path


def capture_background(renderer, pyrender, flags):
    """Resolve the opaque color once, before the first transmissive draw."""
    from OpenGL import GL as gl  # noqa: PLC0415

    w, h = renderer.viewport_width, renderer.viewport_height
    tex = pyrender.Texture(width=w, height=h, source_channels="RGBA")
    offscreen = flags & pyrender.RenderFlags.OFFSCREEN
    try:
        # Offscreen pyrender draws into a multisample renderbuffer. OSMesa
        # can instead draw directly to its single-sample default framebuffer.
        if offscreen:
            gl.glBindFramebuffer(gl.GL_READ_FRAMEBUFFER, renderer._main_fb_ms)
            gl.glBindFramebuffer(gl.GL_DRAW_FRAMEBUFFER, renderer._main_fb)
            gl.glBlitFramebuffer(
                0, 0, w, h, 0, 0, w, h, gl.GL_COLOR_BUFFER_BIT, gl.GL_NEAREST
            )
            gl.glBindFramebuffer(gl.GL_READ_FRAMEBUFFER, renderer._main_fb)
        tex._add_to_context()
        tex._bind()
        target = gl.GL_TEXTURE_2D
        gl.glCopyTexSubImage2D(target, 0, 0, 0, 0, 0, w, h)
        gl.glTexParameteri(target, gl.GL_TEXTURE_MIN_FILTER, gl.GL_LINEAR_MIPMAP_LINEAR)
        gl.glTexParameteri(target, gl.GL_TEXTURE_MAG_FILTER, gl.GL_LINEAR)
        gl.glTexParameteri(target, gl.GL_TEXTURE_WRAP_S, gl.GL_CLAMP_TO_EDGE)
        gl.glTexParameteri(target, gl.GL_TEXTURE_WRAP_T, gl.GL_CLAMP_TO_EDGE)
        gl.glGenerateMipmap(target)
        return tex
    except Exception:
        tex.delete()
        raise
    finally:
        if offscreen:
            gl.glBindFramebuffer(gl.GL_DRAW_FRAMEBUFFER, renderer._main_fb_ms)
            gl.glBindFramebuffer(gl.GL_READ_FRAMEBUFFER, 0)


def specialize_shadow_transmission(program):
    """Stable partial coverage in the existing filtered directional depth map."""
    load = program._load

    def source(filename):
        text = load(filename)
        if Path(filename).name != "mesh_depth.frag":
            return text
        anchor = "frag_color = vec4(1.0);"
        if text.count(anchor) != 1:
            raise RuntimeError("Unsupported pyrender shadow depth shader")
        return text.replace(
            "void main()", "uniform float lightThrough;\nvoid main()"
        ).replace(
            anchor,
            """
            vec2 p = floor(gl_FragCoord.xy);
            float threshold = fract(52.982 * fract(dot(p, vec2(0.06711,0.00584))
                                      + gl_FragCoord.z * 11.0));
            if (threshold < lightThrough) discard;
            """
            + anchor,
        )

    program._load = source


def shadow_fraction(primitive):
    """Single-sided depth draw approximates entry and exit, in linear light."""
    material = primitive.material
    optical = primitive._bricklib_transmission
    red, green, blue, alpha = material.baseColorFactor
    luminance = 0.2126 * red + 0.7152 * green + 0.0722 * blue
    reflect = ((optical.ior - 1) / (optical.ior + 1)) ** 2
    gain = optical.weight * (1 - material.metallicFactor) * (1 - reflect)
    gain *= 1 - 0.35 * material.roughnessFactor
    return float((1 - alpha + alpha * gain * luminance**0.5) ** 2)


def specialize_transmission(program):
    load = program._load

    def source(filename):
        text = load(filename)
        if Path(filename).name == "mesh.vert":
            return text.replace(
                "out vec3 frag_position;",
                "out vec3 frag_position;\nout vec4 printAxis;",
            ).replace(
                "mat4 N = transpose(inverse(M * inst_m));",
                "mat4 N = transpose(inverse(M * inst_m));\n"
                "printAxis = vec4(mat3(N)[2], position.z);",
            )
        if Path(filename).name != "mesh.frag":
            return text
        anchor = "frag_color = clamp(vec4(pow(color.xyz,"
        if text.count(anchor) != 1:
            raise RuntimeError("Unsupported pyrender transmission shader")
        text = text.replace(
            "vec3 n = normalize(get_normal());",
            "vec3 n = normalize(get_normal());\n    n = printedNormal(n);",
        )
        return text.replace("void main()", _GLSL + "void main()").replace(
            anchor,
            "color.xyz = transmit(color.xyz, base_color.rgb, n, "
            "roughness, metallic);\n    " + anchor,
        )

    program._load = source


_GLSL = """
in vec4 printAxis;
uniform float layerHeight;
uniform sampler2D opaqueColor;

vec3 printedNormal(vec3 n) {
    if (layerHeight <= 0.0) return n;
    float layer = printAxis.w / layerHeight;
    // Fade layers once the pitch approaches two pixels to avoid moire.
    float visibility = 1.0 - smoothstep(0.23, 0.50, fwidth(layer));
    float slope = 0.042 * cos(6.2831853 * layer + 0.35*sin(layer*0.4));
    vec3 axis = normalize(printAxis.xyz);
    return normalize(n - visibility * slope * (axis - n*dot(axis, n)));
}

uniform float transmissionWeight;
uniform float transmissionIOR;
uniform float sheetThickness;

vec3 transmit(vec3 lit, vec3 tint, vec3 n, float rough, float metal) {
    vec2 size = vec2(textureSize(opaqueColor, 0));
    vec2 uv = gl_FragCoord.xy / size;
    vec3 surface = (V * vec4(frag_position, 1.0)).xyz;
    vec3 normal = normalize(mat3(V) * n);
    vec3 eye = P[3][3] == 1.0 ? vec3(0,0,1) : normalize(-surface);
    float facing = clamp(dot(eye, normal), 0.0, 1.0);
    float ratio = 1.0 / transmissionIOR;
    float f0 = pow((1.0-ratio)/(1.0+ratio), 2.0);
    float fresnel = mix(f0, 1.0, pow(1.0-facing, 5.0));
    float depth = texture(cameraDepth, uv).r;
    vec4 point = inverse(P) * vec4(uv * 2.0 - 1.0, depth * 2.0 - 1.0, 1.0);
    float gap = depth >= 1.0 ? 40.0 : max(0.0, surface.z - point.z / point.w);
    float pixels = 0.5 * size.y * P[1][1] / (P * vec4(surface, 1.0)).w;
    // Approximate a thin solid sheet. Lateral displacement stays bounded,
    // while the cone of transmitted directions widens behind the exit face.
    vec3 ray = refract(-eye, normal, ratio);
    vec2 shift = (ray + eye).xy * pixels * min(gap, sheetThickness);
    float radius = min(pixels * (gap + 0.45*sheetThickness)
                       * rough * rough * (1.0-ratio) * 4.1,
                       min(size.x,size.y)*0.15);
    float lod = log2(max(1.0, radius * 0.65));
    vec3 sum = vec3(0);
    float total = 0.0;
    for (int i=0; i<13; ++i) {
        float a = float(i) * 2.399963;
        float r = sqrt(float(i)/12.0);
        vec2 offset = shift + radius*r*vec2(cos(a),sin(a));
        vec2 pos = clamp(uv + offset/size, vec2(0), vec2(1));
        // Reject foreground frames and neighboring bricks.
        if (textureLod(cameraDepth, pos, 0.0).r < gl_FragCoord.z) continue;
        float weight = 1.0 - 0.75*r*r;
        sum += weight * textureLod(opaqueColor, pos, lod).rgb;
        total += weight;
    }
    vec3 through = total > 0.0 ? sum / total : textureLod(opaqueColor, uv, 0.0).rgb;
    // The forward pass writes gamma-encoded RGB. Return to linear light.
    vec3 transmitted = pow(through, vec3(2.2)) * tint;
    float weight = transmissionWeight * (1.0-metal);
    vec3 reflection = studioReflection(n,tint,0.0,rough) * studioLight;
    return mix(lit, (1.0-fresnel)*transmitted + reflection, weight);
}
"""
