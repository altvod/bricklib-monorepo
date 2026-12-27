"""Resolve mesh extents and adapt arrangement samples to persistent render sessions."""

from dataclasses import replace
from functools import partial

import numpy as np

from bricklib_application.compositions import instance_transform, placement_matrix
from bricklib_application.engines import create_renderer, resolve_project
from bricklib_application.manual import _make_default_renderer
from bricklib_core.colors.model import RgbaColor
from bricklib_core.geometry.primitives.transformation import Transformation
from bricklib_core.ids.asset_library import ScenePresetId
from bricklib_rendering.camera import DirectionalCamera
from bricklib_rendering.composition.model import RasterImage
from bricklib_rendering.framing import (
    FixedCameraFraming,
    ResolvedOrthographicCameraFrame,
)
from bricklib_rendering.incremental import diff_render_requests
from bricklib_rendering.output import PixelRenderOutput
from bricklib_rendering.scene import (
    RenderObject,
    RenderRequest,
    RenderScene,
    RenderStyle,
    Transparent,
    millimeters,
)
from bricklib_rendering_pyrender.matrix import direction_to_tuple
from bricklib_rendering_pyrender.model_cache import TrimeshModelCache
from bricklib_video.arrangement_camera import CameraPlan
from bricklib_video.arrangement_motion import Motion, turn, unit
from bricklib_video.arrangements import corners, matrix
from bricklib_video.manual_rendering import ManualAnimationFramePreRenderer
from bricklib_video.rendering import RasterVideoFrameLayer
from bricklib_workspace.converters.asset_library_to_manual_rendering import (
    ProjectStepRenderAssetResolver,
)
from bricklib_workspace.project.scene_preset_resolver import ProjectScenePresetResolver
from bricklib_workspace.project.studio import operation_scene


def preset_for(project, clip):
    presets = ProjectScenePresetResolver(project.asset_library)
    key = (
        ScenePresetId(clip.scene_preset_id)
        if clip.scene_preset_id
        else operation_scene(project, "video")
    )
    preset = presets.resolve_scene_preset(key)
    if not isinstance(preset.camera, DirectionalCamera):
        raise ValueError("Arrangement clips require a directional camera")
    return presets, key, preset


def geometry(directory, project, clip, kinds):
    _, _, preset = preset_for(project, clip)
    forward = unit(np.array(direction_to_tuple(preset.camera.direction)))
    right = unit(np.cross(forward, direction_to_tuple(preset.camera.up)))
    assets = ProjectStepRenderAssetResolver(project)
    cache = TrimeshModelCache(directory)
    boxes = {}
    for kind in sorted(kinds):
        asset = assets.resolve_asset(kind)
        points = corners(cache.load(asset.model).bounds, matrix(asset.model_offset))
        boxes[kind] = np.array([points.min(axis=0), points.max(axis=0)])

    def settle(identities, seed):
        from bricklib_application.collision_shapes import collision_shape
        from bricklib_application.scattering import default_scatterer
        from bricklib_video.arrangements import Brick, pose

        proxies = {
            k: collision_shape(cache, assets.resolve_asset(k))
            for k in sorted({k for k, _ in identities})
        }
        poses = default_scatterer().scatter([proxies[k] for k, _ in identities], seed)
        return {
            key: Brick(
                f"reserve-{n}",
                key[0],
                pose(p.position_mm, p.rotation_degrees),
                reserve=True,
            )
            for n, (key, p) in enumerate(zip(identities, poses, strict=True))
        }

    return boxes, (right, np.cross(right, forward)), settle


class ArrangementRenderer:
    """One renderer session for a clip, independent of the sampled range."""

    def __init__(self, directory, project, factory, resolved, size, *, preview=False):
        self.sequence = resolved.sequence
        self.clip = clip = resolved.source
        self.size = size
        self.scene = scene = self.sequence.scene
        self.assets = {}
        resolver = ProjectStepRenderAssetResolver(project)
        for k in scene.stock:
            if scene.stock[k]:
                self.assets[k] = resolver.resolve_asset(k)
        presets, key, self.preset = preset_for(project, clip)
        self.bg = clip.background or RgbaColor(1, 1, 1, 0)
        env = presets.resolve_environment(key, self.bg, None)
        self.framing = clip.camera.get("framing", {})
        self.right, self.up = scene.axes
        all_points = np.concatenate(
            [
                corners(scene.boxes[b.kind], b.pose)
                for state in scene.states
                for b in state.values()
            ]
        )
        self.env = replace(
            env,
            floor=replace(
                env.floor,
                position="fixed",
                fixed_z=millimeters(str(all_points[:, 2].min())),
            ),
        )
        points = all_points
        if self.framing.get("mode") == "static-model":
            i = self.framing.get(
                "arrangement", next(j for j, s in enumerate(scene.states) if s)
            )
            if i >= len(scene.states) or not scene.states[i]:
                raise ValueError("Choose a nonempty framing arrangement")
            points = np.concatenate(
                [
                    corners(scene.boxes[b.kind], b.pose)
                    for b in scene.states[i].values()
                    if not b.reserve
                ]
            )
        self.center = (points.min(axis=0) + points.max(axis=0)) / 2
        self.aspect = size.width_px / size.height_px
        self.half = self.fit(points - self.center)
        if clip.camera.get("orbit") or any(
            t.get("model_rotation") for t in scene.settings
        ):
            self.half = max(
                self.half,
                np.linalg.norm(points - self.center, axis=1).max()
                * (1 + self.framing.get("margin_ratio", 0.1))
                * max(1, 1 / self.aspect),
            )
        self.radius = self.half * max(self.aspect, 1)
        self.distance = max(
            100.0,
            50 * self.radius,
            np.linalg.norm(all_points - self.center, axis=1).max() * 2,
        )
        self.motions = [
            Motion(self.sequence, i, self.center, self.radius)
            for i in range(len(scene.settings))
        ]
        source = (factory or _make_default_renderer)(directory, project)
        self.renderer = create_renderer(
            source,
            resolve_project(project, "video", role="preview" if preview else "export"),
        )
        self.plan_rate = None
        self.session = None
        self.previous = None

    def fit(self, points):
        return max(
            0.01,
            abs(points @ self.right).max() / self.aspect,
            abs(points @ self.up).max(),
        ) * (1 + self.framing.get("margin_ratio", 0.1))

    def camera(self, frame, rate):
        if self.plan_rate != rate:
            self.plan = CameraPlan(
                self.sequence,
                self.motions,
                self.clip.camera,
                self.aspect,
                rate,
                self.center,
                self.half,
            )
            self.plan_rate = rate
        center, half = self.plan.at(frame)
        total = self.sequence.frames(rate)
        up = self.up
        eye = center + np.cross(self.right, up) * self.distance
        if orbit := self.clip.camera.get("orbit"):
            t = frame / max(1, total - 1)
            rot = turn(orbit, 1 - t if self.sequence.reverse else t, center)
            eye = (rot @ np.append(eye, 1))[:3]
            center = (rot @ np.append(center, 1))[:3]
            up = rot[:3, :3] @ up
        return FixedCameraFraming(
            ResolvedOrthographicCameraFrame(
                tuple(eye),
                tuple(center),
                tuple(up),
                half * self.aspect,
                half,
                0.01,
                self.distance * 2,
            )
        )

    def render(self, frame, rate):
        i, p = self.sequence.locate(frame, rate)
        objects = []
        for (kind, j), (m, opacity) in self.motions[i].sample(p).items():
            if opacity <= 0:
                continue
            asset = self.assets[kind]
            transform = instance_transform(placement_matrix(m))
            objects.append(
                RenderObject(
                    f"{kind}/{j}",
                    asset.model,
                    asset.materialization,
                    Transformation((*asset.model_offset.steps, *transform.steps)),
                    RenderStyle(Transparent(opacity)) if opacity < 1 else RenderStyle(),
                )
            )
        if not objects:
            return ()
        request = RenderRequest(
            RenderScene(tuple(objects), self.bg),
            self.preset,
            PixelRenderOutput(self.size),
            self.camera(frame, rate),
            self.env,
        )
        if self.session is None:
            self.session = self.renderer.begin_session(request)
        else:
            self.session.apply(diff_render_requests(self.previous, request))
        self.previous = request
        result = self.session.render()
        return (
            RasterVideoFrameLayer(
                RasterImage(result.image, result.mime_type, result.pixel_size)
            ),
        )

    def close(self):
        if self.session:
            self.session.close()
            self.session = None


class ProjectFrameRenderer(ManualAnimationFramePreRenderer):
    """Layer animated arrangements below the existing video overlays."""

    def __init__(self, *, arrangements, **kwargs):
        super().__init__(**kwargs)
        self.arrangements = arrangements

    def render_frame_layers(self, frame):
        layers = super().render_frame_layers(frame)
        for event in frame.active_events:
            if event.clip_index in self.arrangements and event.event_index == 0:
                rate = 1 / frame.duration_seconds
                local = frame.frame_index - int(
                    np.ceil(event.start_seconds * rate - 1e-9)
                )
                if local >= 0:
                    return (
                        self.arrangements[event.clip_index].render(local, rate) + layers
                    )
        return layers

    def end(self):
        try:
            for renderer in self.arrangements.values():
                renderer.close()
        finally:
            super().end()


def preview(app, data):
    """Render one selected clip sample with inventory and exact boundary markers."""
    import base64

    from bricklib_core.ids.project import VideoExportProfileId
    from bricklib_video.export_profiles import FixedVideoFrameSize
    from bricklib_video.serialization.schemas.video import ArrangementClipSchema
    from bricklib_workspace.videos.resolution import ProjectVideoResolver

    clip = ArrangementClipSchema().load(data["clip"])
    resolver = ProjectVideoResolver(
        app.project_dir,
        app.registry,
        arrangement_geometry=partial(geometry, app.project_dir),
    )
    resolved = resolver._resolve_clip(0, clip)
    sequence = resolved.sequence
    rate = 30
    aspect = float(data.get("aspect", 16 / 9))
    if data.get("profile"):
        profile = resolver.load_video_export_profile(
            VideoExportProfileId(data["profile"])
        )
        rate = profile.frame_rate
        if isinstance(profile.frame_size, FixedVideoFrameSize):
            aspect = profile.frame_size.width_px / profile.frame_size.height_px
    if not 0.05 <= aspect <= 20:
        raise ValueError("Invalid preview aspect ratio")
    from bricklib_rendering.output import ImageSize

    size = ImageSize(round(min(720, 440 * aspect)), round(min(440, 720 / aspect)))
    count = sequence.frames(rate)
    frame = min(count - 1, max(0, int(data.get("frame", 0))))
    renderer = ArrangementRenderer(
        app.project_dir, app.registry, None, resolved, size, preview=True
    )
    try:
        layers = renderer.render(frame, rate)
        markers = [0, *[end for _, end in sequence.intervals(rate)]]
        return dict(
            image=base64.b64encode(layers[0].image.image).decode() if layers else None,
            frame=frame,
            frames=count,
            seconds=count / rate,
            rate=rate,
            inventory=sequence.scene.report(),
            warnings=sequence.scene.warnings(clip),
            markers=[count - 1 - i if sequence.reverse else i for i in markers],
        )
    finally:
        renderer.close()
