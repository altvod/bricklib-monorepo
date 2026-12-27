"""Transfer the shared scene to Blender as data only, once per mesh prototype."""

import json

from bricklib_rendering.engines import configure
from bricklib_rendering.material import DEFAULT_BEVEL_RADIUS_MM
from bricklib_rendering_pyrender.finish import line_strips
from bricklib_rendering_pyrender.reflections import reflection_rig


def write_scene(root, scene, size, shadows, np, *, settings=None):
    camera_node = scene.main_camera_node
    camera = camera_node.camera
    camera_pose = scene.get_pose(camera_node)
    info = dict(
        width=size.width_px,
        height=size.height_px,
        camera=camera_pose,
        scale=2 * max(camera.xmag, camera.ymag) if hasattr(camera, "xmag") else None,
        yfov=getattr(camera, "yfov", None),
        shadows=shadows,
        settings=settings
        if settings is not None
        else dict(configure("cycles").settings),
        reflection=scene._bricklib_ambient[4],
        ambient=scene.ambient_light,
        lights=[],
        parts=[],
        objects=[],
    )
    if rig := reflection_rig(scene, np):
        info["reflection_frame"], info["reflection_gain"], info["panels"] = rig
    for node in sorted(scene.light_nodes, key=lambda n: n.light.intensity):
        light = node.light
        info["lights"].append(
            [
                scene.get_pose(node),
                light.intensity,
                light.color,
                getattr(light, "_bricklib_shadow_radius", None),
                getattr(light, "_bricklib_casts_shadows", True),
            ]
        )
    arrays = {}
    seen = {}
    for node in sorted(scene.mesh_nodes, key=lambda n: n.name or ""):
        pose = scene.get_pose(node)
        for primitive in node.mesh.primitives:
            lines = primitive.mode == 1
            # Pixel-width strokes depend on the instance orientation.
            identity = (id(primitive), id(node) if lines else None)
            if identity not in seen:
                key = str(len(seen))
                seen[identity] = key
                material = primitive.material
                kind = (
                    "brick"
                    if getattr(node.mesh, "_bricklib_surface", False)
                    else "floor"
                )
                if (node.name or "").endswith("/edge"):
                    kind = "edge" if primitive.normals is None else "chamfer"
                info["parts"].append(
                    dict(
                        key=key,
                        typ=kind,
                        base=material.baseColorFactor,
                        rough=material.roughnessFactor,
                        specular=getattr(node.mesh, "_bricklib_specular", 0.5),
                        bevel_radius_mm=getattr(
                            node.mesh, "_bricklib_bevel_radius", DEFAULT_BEVEL_RADIUS_MM
                        ),
                        metal=material.metallicFactor,
                        emit=material.emissiveFactor,
                        grain=getattr(primitive, "_bricklib_grain", None),
                        specks=getattr(primitive, "_bricklib_specks", ()),
                    )
                )
                if layers := getattr(primitive, "_bricklib_layers", None):
                    info["parts"][-1]["print_layers"] = [
                        layers.layer_height_mm,
                        layers.strength,
                        layers.direction,
                    ]
                optical = getattr(primitive, "_bricklib_transmission", None)
                if optical:
                    info["parts"][-1]["haze"] = optical.haze
                    info["parts"][-1]["transmission"] = [
                        optical.weight,
                        optical.ior,
                    ]
                vertices = primitive.positions
                faces = primitive.indices
                if lines:
                    vertices, faces = line_strips(
                        primitive, camera, np.linalg.inv(pose) @ camera_pose, size, np
                    )
                elif faces is None:
                    faces = np.arange(len(vertices), dtype=np.int32)
                arrays["v" + key] = vertices
                arrays["f" + key] = np.asarray(faces, dtype=np.int32).reshape(-1, 3)
                if kind == "brick":
                    arrays["n" + key] = primitive.normals
            info["objects"].append([seen[identity], node.name, pose])
    np.savez(root / "scene.npz", **arrays)
    (root / "scene.json").write_text(json.dumps(info, default=lambda v: v.tolist()))
