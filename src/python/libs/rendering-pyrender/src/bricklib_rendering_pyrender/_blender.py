"""Private entry point executed only by Blender's Python interpreter."""

import json
import math
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix


def select_device(requested):
    if requested == "CPU":
        return "CPU"
    pref = bpy.context.preferences.addons["cycles"].preferences
    if "METAL" in {item[0] for item in pref.get_device_types(bpy.context)}:
        pref.compute_device_type = "METAL"
        pref.refresh_devices()
        for device in pref.devices:
            device.use = device.type == "METAL"
        if any(device.use for device in pref.devices):
            return "METAL"
    if requested == "METAL":
        raise RuntimeError("No compatible Metal device. Select CPU or AUTO.")
    return "CPU"


def setup(s, data, samples, device):
    s.render.engine = "CYCLES"
    c = s.cycles
    c.device = "GPU" if device == "METAL" else "CPU"
    c.samples = samples
    settings = data["settings"]
    c.use_adaptive_sampling = settings["adaptive_sampling"]
    c.adaptive_threshold = settings["noise_threshold"]
    minimum = settings["min_samples"]
    c.adaptive_min_samples = 0 if minimum == "auto" else minimum
    c.seed = 31
    glass = any(part.get("transmission") for part in data["parts"])
    maximum = settings["max_bounces"]
    c.max_bounces = (10 if glass else 5) if maximum == "auto" else maximum
    transmission = settings["transmission_bounces"]
    c.transmission_bounces = 8 if transmission == "auto" else transmission
    c.diffuse_bounces = settings["diffuse_bounces"]
    c.glossy_bounces = settings["glossy_bounces"]
    c.use_denoising = settings["denoising"]
    c.denoiser = "OPENIMAGEDENOISE"
    s.render.resolution_percentage = 100
    s.render.resolution_x = data["width"]
    s.render.resolution_y = data["height"]
    s.render.image_settings.file_format = "PNG"
    s.render.image_settings.color_mode = "RGBA"
    s.render.film_transparent = True
    s.view_settings.view_transform = "Standard"
    s.world = bpy.data.worlds.new("Studio")
    s.world.color = data["ambient"]
    for pose, power, color, r, casts_shadows in data["lights"]:
        if r is None:
            light = bpy.data.lights.new("Point", "POINT")
            light.energy = power * 4 * math.pi
        else:
            light = bpy.data.lights.new("Sun", "SUN")
            light.energy = power * (1.17 if power > 1 else 0.63)
            light.angle = 2 * math.atan(max(0, r))
        light.use_shadow = data["shadows"] and casts_shadows and (r is None or r >= 0)
        light.color = color
        link(s, light, pose)
    studio(s, data)
    camera = bpy.data.cameras.new("View")
    if data["scale"] is not None:
        camera.type = "ORTHO"
        camera.ortho_scale = data["scale"]
    else:
        camera.sensor_fit = "VERTICAL"
        camera.lens = camera.sensor_height / (2 * math.tan(data["yfov"] / 2))
    camera.clip_end = max(10000, 10 * (data["scale"] or 0))
    s.camera = link(s, camera, data["camera"])


def link(s, block, pose):
    obj = bpy.data.objects.new(block.name, block)
    s.collection.objects.link(obj)
    obj.matrix_world = Matrix(pose)
    return obj


def material(p, data):
    m = bpy.data.materials.new(p["typ"])
    m.use_nodes = True
    t = m.node_tree
    bs = t.nodes["Principled BSDF"]
    bs.inputs["Base Color"].default_value = p["base"]
    bs.inputs["Roughness"].default_value = p["rough"]
    bs.inputs["Metallic"].default_value = p["metal"]
    bs.inputs["Specular IOR Level"].default_value = p["specular"]
    bs.inputs["Alpha"].default_value = p["base"][3]
    if optical := p.get("transmission"):
        bs.inputs["Transmission Weight"].default_value = optical[0]
        bs.inputs["IOR"].default_value = optical[1]
        shadow_transmission(t, bs, p)
    if p["typ"] == "edge":
        e = t.nodes.new("ShaderNodeEmission")
        e.inputs[0].default_value = [v * v for v in p["emit"]] + [1]
        t.links.new(e.outputs[0], t.nodes["Material Output"].inputs[0])
        m.cycles.emission_sampling = "NONE"
    elif p["typ"] != "chamfer":
        texture(t, bs, p, data)
    return m


def shadow_transmission(t, bs, p):
    """Approximate direct light through panes without tracing noisy caustics."""
    weight, ior = p["transmission"]
    f0 = 2 * p["specular"] * ((ior - 1) / (ior + 1)) ** 2
    coverage = p["base"][3]
    strength = weight * (1 - p["metal"]) * (1 - f0) * (1 - 0.35 * p["rough"])
    # Shadow rays cross two interfaces. Reflection and camera rays continue
    # to use rough refraction and the actual solid geometry.
    shadow = node(t, "BsdfTransparent")
    shadow.inputs["Color"].default_value = [
        1 - coverage + coverage * strength * math.sqrt(c) for c in p["base"][:3]
    ] + [1]
    mix = node(t, "MixShader")
    put(t, mix.inputs[0], node(t, "LightPath").outputs["Is Shadow Ray"])
    put(t, mix.inputs[1], bs.outputs[0])
    put(t, mix.inputs[2], shadow.outputs[0])
    put(t, t.nodes["Material Output"].inputs["Surface"], mix.outputs[0])


def build(s, data, a):
    meshes = {}
    mats = {}
    for p in data["parts"]:
        k = p["key"]
        typ = p["typ"]
        v = a["v" + k]
        f = a["f" + k]
        mesh = bpy.data.meshes.new(typ)
        if typ == "brick":
            normals = a["n" + k][f].reshape(-1, 3)
            v, idx = np.unique(v, axis=0, return_inverse=True)
            f = idx.reshape(-1)[f]
        mesh.from_pydata(v.tolist(), [], f.tolist())
        mesh.update()
        if typ == "brick":
            mesh.polygons.foreach_set("use_smooth", np.ones(len(f), dtype=bool))
            if hasattr(mesh, "use_auto_smooth"):
                mesh.use_auto_smooth = True
            mesh.normals_split_custom_set(normals.tolist())
        mk = json.dumps({k: v for k, v in p.items() if k != "key"}, sort_keys=True)
        if mk not in mats:
            mats[mk] = material(p, data)
        mesh.materials.append(mats[mk])
        meshes[k] = mesh
    for k, name, pose in data["objects"]:
        o = link(s, meshes[k], pose)
        if name:
            o.name = name
        # Permit low panels to appear in vertical windows. Retain the floor
        # for camera, diffuse, transmission and shadow rays.
        if data.get("panels") and data["parts"][int(k)]["typ"] == "floor":
            o.visible_glossy = False
        if data["parts"][int(k)]["typ"] in ("edge", "chamfer"):
            o.visible_diffuse = o.visible_glossy = o.visible_shadow = (
                o.visible_transmission
            ) = False
            o.location += s.camera.matrix_world.to_3x3().col[2] * 0.013


def node(t, kind, **props):
    n = t.nodes.new("ShaderNode" + kind)
    for k, v in props.items():
        setattr(n, k, v)
    return n


def put(t, port, value):
    if isinstance(value, bpy.types.NodeSocket):
        t.links.new(value, port)
    else:
        port.default_value = value


def scalar(t, op, a, b):
    f = node(t, "Math", operation=op)
    put(t, f.inputs[0], a)
    put(t, f.inputs[1], b)
    return f.outputs[0]


def vector(t, op, a, b=None):
    f = node(t, "VectorMath", operation=op)
    put(t, f.inputs[0], a)
    if b is not None:
        put(t, f.inputs["Scale"] if op == "SCALE" else f.inputs[1], b)
    return f.outputs["Value" if op in ("DOT_PRODUCT", "LENGTH") else "Vector"]


def layer_filter(t, footprint, frequency):
    fade = node(t, "MapRange", interpolation_type="SMOOTHSTEP")
    put(t, fade.inputs["Value"], footprint)
    put(t, fade.inputs["From Min"], 0.15 / frequency)
    put(t, fade.inputs["From Max"], 0.45 / frequency)
    put(t, fade.inputs["To Min"], 1)
    put(t, fade.inputs["To Max"], 0)
    return fade.outputs["Result"]


def print_relief(t, data, layers, local, normal, roughness, color):
    """Match surface.py's analytic slope without clamping Blender bump strength."""
    height, strength, direction = layers
    geometry = node(t, "NewGeometry")
    n = geometry.outputs["Normal"]
    view = geometry.outputs["Incoming"]
    transform = node(
        t,
        "VectorTransform",
        vector_type="NORMAL",
        convert_from="OBJECT",
        convert_to="WORLD",
    )
    put(t, transform.inputs[0], direction)
    axis = transform.outputs[0]
    tangent = vector(
        t, "SUBTRACT", axis, vector(t, "SCALE", n, vector(t, "DOT_PRODUCT", axis, n))
    )
    side = vector(t, "LENGTH", tangent)

    # Approximate screen derivatives by intersecting the camera pixel with
    # the tangent plane. A grazing view can span many layers per pixel.
    facing = scalar(t, "MAXIMUM", 0.0001, vector(t, "DOT_PRODUCT", n, view))
    ratio = scalar(t, "DIVIDE", vector(t, "DOT_PRODUCT", axis, view), facing)
    gradient = vector(t, "SUBTRACT", axis, vector(t, "SCALE", n, ratio))
    if data["scale"] is not None:
        pixel = data["scale"] / max(data["width"], data["height"])
    else:
        pixel = scalar(
            t,
            "MULTIPLY",
            node(t, "CameraData").outputs["View Z Depth"],
            2 * math.tan(data["yfov"] / 2) / data["height"],
        )
    footprint = scalar(
        t, "MULTIPLY", vector(t, "LENGTH", gradient), scalar(t, "DIVIDE", pixel, height)
    )
    visible = layer_filter(t, footprint, 1)
    harmonic = layer_filter(t, footprint, 2)
    phase = scalar(
        t, "MULTIPLY", vector(t, "DOT_PRODUCT", local, direction), math.tau / height
    )
    wave = scalar(t, "SINE", phase, 0)
    crown = scalar(
        t,
        "SUBTRACT",
        1,
        scalar(t, "MULTIPLY", 0.35, scalar(t, "MULTIPLY", harmonic, wave)),
    )
    slope = scalar(t, "MULTIPLY", scalar(t, "COSINE", phase, 0), crown)
    slope = scalar(t, "MULTIPLY", slope, scalar(t, "MULTIPLY", visible, 0.1 * strength))
    normal = vector(
        t,
        "NORMALIZE",
        vector(t, "SUBTRACT", normal, vector(t, "SCALE", tangent, slope)),
    )

    amount = scalar(t, "MULTIPLY", strength, side)
    groove = scalar(
        t,
        "MULTIPLY",
        scalar(t, "SUBTRACT", 1, wave),
        scalar(t, "MULTIPLY", visible, 0.5),
    )
    unresolved = scalar(t, "MULTIPLY", 0.035, scalar(t, "SUBTRACT", 1, visible))
    extra = scalar(t, "ADD", scalar(t, "MULTIPLY", 0.024, groove), unresolved)
    roughness = scalar(
        t,
        "MINIMUM",
        1,
        scalar(t, "ADD", roughness, scalar(t, "MULTIPLY", amount, extra)),
    )
    shade = scalar(t, "MULTIPLY", 0.045, scalar(t, "MULTIPLY", amount, groove))
    color = vector(
        t,
        "SCALE",
        color[:3] if isinstance(color, list) else color,
        scalar(t, "SUBTRACT", 1, shade),
    )
    return normal, roughness, color


def texture(t, bs, p, data):
    if p["typ"] == "floor":
        bs.inputs["Roughness"].default_value = 0.9
        calibrate(t, bs, p)
        return
    xyz = node(t, "TexCoord").outputs["Object"]
    local = xyz
    shift = node(t, "VectorMath", operation="ADD")
    put(t, shift.inputs[0], xyz)
    put(
        t,
        shift.inputs[1],
        scalar(t, "MULTIPLY", node(t, "ObjectInfo").outputs["Random"], 109),
    )
    xyz = shift.outputs[0]
    color = [v * 0.83 for v in p["base"][:3]] + [1]
    if p.get("transmission"):
        # The tint is encountered at both interfaces of a solid pane.
        color = [math.sqrt(v) for v in p["base"][:3]] + [1]
    for rgb, (diam, radius) in p["specks"]:
        vor = node(t, "TexVoronoi")
        put(t, vor.inputs["Vector"], xyz)
        put(t, vor.inputs["Scale"], 2 * radius / diam)
        mix = node(t, "MixRGB")
        put(t, mix.inputs[0], scalar(t, "LESS_THAN", vor.outputs["Distance"], radius))
        put(t, mix.inputs[1], color)
        put(t, mix.inputs[2], [*rgb[:3], 1])
        color = mix.outputs[0]
    if radius := p["bevel_radius_mm"]:
        bevel = node(t, "Bevel", samples=data["settings"]["bevel_samples"])
        put(t, bevel.inputs["Radius"], radius)
        normal = bevel.outputs[0]
    else:
        normal = node(t, "NewGeometry").outputs["Normal"]
    roughness = p["rough"]
    if p["grain"]:
        size, pigment, rough, strength = p["grain"]
        noise = node(t, "TexNoise")
        put(t, noise.inputs["Vector"], xyz)
        put(t, noise.inputs["Scale"], 0.8 / size)
        put(t, noise.inputs["Detail"], 1.0)
        value = noise.outputs["Fac"]
        signed = scalar(t, "MULTIPLY", scalar(t, "SUBTRACT", value, 0.5), 4)
        scale = node(t, "VectorMath", operation="SCALE")
        put(t, scale.inputs[0], color[:3] if isinstance(color, list) else color)
        put(
            t,
            scale.inputs["Scale"],
            scalar(t, "ADD", 1, scalar(t, "MULTIPLY", signed, pigment)),
        )
        color = scale.outputs[0]
        roughness = scalar(t, "ADD", roughness, scalar(t, "MULTIPLY", signed, rough))
        bump = node(t, "Bump")
        put(t, bump.inputs["Normal"], normal)
        put(t, bump.inputs["Height"], value)
        put(t, bump.inputs["Strength"], strength)
        put(t, bump.inputs["Distance"], size)
        normal = bump.outputs[0]
    if haze := p.get("haze"):
        # Approximate internal scatter at the exit interface of a solid.
        # Match the interactive reference thickness and maximum path length.
        distance = node(t, "LightPath").outputs["Ray Length"]
        exit_face = node(t, "NewGeometry").outputs["Backfacing"]
        path = scalar(t, "MINIMUM", scalar(t, "DIVIDE", distance, 2.25), 4)
        width = scalar(t, "MULTIPLY", scalar(t, "SQRT", path, 0), 1.35 * haze**2)
        extra = scalar(t, "MULTIPLY", exit_face, width)
        surface = scalar(t, "MAXIMUM", roughness, 0)
        combined = scalar(t, "ADD", scalar(t, "MULTIPLY", surface, surface), extra)
        roughness = scalar(t, "MINIMUM", scalar(t, "SQRT", combined, 0), 1)
    if layers := p.get("print_layers"):
        normal, roughness, color = print_relief(
            t, data, layers, local, normal, roughness, color
        )
    put(t, bs.inputs["Roughness"], roughness)
    put(t, bs.inputs["Normal"], normal)
    put(t, bs.inputs["Base Color"], color)


def studio(s, data):
    s.view_settings.view_transform = "AgX"
    s.view_settings.look = "AgX - Medium High Contrast"
    s.view_settings.exposure = 0.38
    s.world.use_nodes = True
    t = s.world.node_tree
    coord = node(t, "TexCoord").outputs["Normal"]
    ambient = max(data["ambient"]) or 1.0
    power = 0.20 * ambient
    for axis, spread, intensity in [
        ((-0.48, 0.6, 0.64), 18, 6),
        ((0.91, -0.4, 0.1), 46, 4),
        ((0.05, 0.96, 0.275), 28, 3),
    ]:
        dot = node(t, "VectorMath", operation="DOT_PRODUCT")
        put(t, dot.inputs[0], coord)
        put(t, dot.inputs[1], axis)
        lobe = scalar(t, "POWER", scalar(t, "MAXIMUM", dot.outputs["Value"], 0), spread)
        power = scalar(
            t, "ADD", power, scalar(t, "MULTIPLY", lobe, intensity * 0.6 * ambient)
        )
    bg = t.nodes["Background"]
    put(
        t,
        bg.inputs["Color"],
        [
            v * tint / ambient
            for v, tint in zip(data["ambient"], (0.95, 0.98, 1.0), strict=True)
        ]
        + [1],
    )
    # The Stage 6 studio was calibrated at the default reflection strength.
    # Preserve diffuse illumination when changing the reflected environment.
    strength = max(data["reflection"]) / (0.65 * ambient)
    strength *= data.get("reflection_gain", 1)
    if abs(strength - 1) > 1e-6:
        glossy = node(t, "LightPath").outputs["Is Glossy Ray"]
        factor = scalar(t, "ADD", 1, scalar(t, "MULTIPLY", glossy, strength - 1))
        power = scalar(t, "MULTIPLY", power, factor)
    put(t, bg.inputs["Strength"], power)


def calibrate(t, bs, p):
    if p["typ"] == "floor":
        # Keep the white sweep in shot. Reduce bounce as if using negative fill.
        ray = node(t, "LightPath")
        shade = node(t, "MixRGB")
        put(t, shade.inputs[0], ray.outputs["Is Camera Ray"])
        put(t, shade.inputs[1], [v * 0.43 for v in p["base"][:3]] + [1])
        put(t, shade.inputs[2], p["base"])
        put(t, bs.inputs["Base Color"], shade.outputs[0])


def reflection_panels(s, data):
    """Emit only for glossy rays, without contributing direct illumination."""
    frame = data["reflection_frame"]
    center = np.array(frame[:3])
    for normal, right, up, color in data["panels"]:
        mesh = bpy.data.meshes.new("Reflection panel")
        n, u, v = (np.array(row[:3]) * row[3] for row in (normal, right, up))
        points = [
            center + frame[3] * (n + u * i + v * j)
            for i, j in [(-1, -1), (-1, 1), (1, 1), (1, -1)]
        ]
        mesh.from_pydata(points, [], [(0, 1, 2, 3)])
        mat = bpy.data.materials.new("Panel")
        mat.use_nodes = True
        t = mat.node_tree
        light = node(t, "Emission")
        light.inputs[0].default_value = [*color[:3], 1.0]
        t.links.new(light.outputs[0], t.nodes["Material Output"].inputs[0])
        mat.cycles.emission_sampling = "NONE"
        mesh.materials.append(mat)
        o = link(s, mesh, Matrix.Identity(4))
        o.visible_camera = o.visible_diffuse = o.visible_shadow = False
        o.visible_transmission = o.visible_volume_scatter = False


def render(directory, samples, device):
    root = Path(directory)
    if bpy.app.version < (4, 0, 0):
        raise RuntimeError("Bricklib requires Blender 4.0 or later.")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    data = json.loads((root / "scene.json").read_text())
    setup(s, data, int(samples), select_device(device))
    with np.load(root / "scene.npz", allow_pickle=False) as arrays:
        build(s, data, arrays)
    if data.get("panels"):
        reflection_panels(s, data)
    bpy.context.view_layer.update()
    s.render.filepath = str(root / "image.png")
    if "FINISHED" not in bpy.ops.render.render(write_still=True):
        raise RuntimeError("Blender did not finish rendering.")


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1 :]
    if args == ["--worker"]:
        for line in sys.stdin:
            directory, samples, device = json.loads(line)
            render(directory, samples, device)
            root = Path(directory)
            (root / "finished").touch()
            (root / "finished").replace(root / "complete")
    else:
        render(*args)
