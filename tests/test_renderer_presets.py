import unittest

from marshmallow import ValidationError

from bricklib_application.engines import FACTORIES
from bricklib_assets.serialization.schemas.rendering import RendererPresetSchema
from bricklib_rendering.engines import ENGINES, configure


class RendererPresetTests(unittest.TestCase):
    def test_registered_engines_and_default_settings(self):
        self.assertEqual(ENGINES.keys(), FACTORIES.keys())
        self.assertEqual(
            configure("cycles", {"max_samples": 64, "denoising": True}),
            configure("cycles"),
        )
        self.assertNotEqual(
            configure("cycles"), configure("cycles", {"denoising": False})
        )

    def test_portable_settings(self):
        schema = RendererPresetSchema()
        base = dict(id="my-renderer", engine="cycles", tags=[])
        source = dict(base, settings=dict(max_samples=128, denoising=False))
        self.assertEqual(schema.dump(schema.load(source)), source)
        for settings in (
            dict(max_samples=17),
            dict(max_samples=True),
            dict(denoising="no"),
            dict(device="GPU"),
        ):
            with self.assertRaises(ValidationError):
                schema.load(dict(base, settings=settings))
        for engine in ("pyrender", "missing"):
            with self.assertRaises(ValidationError):
                schema.load(dict(source, engine=engine))

    def test_role_selection_and_worker_roundtrip(self):
        from types import SimpleNamespace

        from bricklib_application.engines import (
            load_selection,
            requested,
        )
        from bricklib_assets.serialization.schemas.rendering import ScenePresetSchema

        presets = [
            RendererPresetSchema().load(
                dict(
                    id="slow",
                    engine="cycles",
                    settings={"max_samples": 32, "denoising": False},
                )
            )
        ]
        source = dict(id="studio", camera_preset_id="cam", lighting_preset_id="lights")
        scene = ScenePresetSchema().load(source)
        library = SimpleNamespace(scene_presets=[scene], renderer_presets=presets)
        app = SimpleNamespace(registry=SimpleNamespace(asset_library=library))
        self.assertEqual(requested(app, "studio", {}), configure("pyrender"))
        scene = ScenePresetSchema().load(
            dict(source, preview_renderer_preset_id="slow")
        )
        choice = requested(app, scene, dict(render_role="export"))
        self.assertEqual(
            choice, configure("cycles", {"max_samples": 32, "denoising": False})
        )
        self.assertEqual(requested(app, scene, dict(render_role="preview")), choice)
        self.assertEqual(
            requested(app, scene, dict(render_role="automatic")),
            configure("pyrender"),
        )
        self.assertEqual(load_selection({"renderer": choice.payload()}), choice)
        for payload in ({}, {"render_profile": "interactive"}):
            with self.assertRaisesRegex(ValueError, "resolved renderer"):
                load_selection(payload)
        self.assertEqual(
            requested(app, scene, dict(render_role="navigation")),
            configure("pyrender"),
        )
        self.assertEqual(
            requested(app, "studio", dict(renderer_preset_id="slow")), choice
        )
        with self.assertRaises(ValueError):
            requested(app, scene, dict(renderer_preset_id="bad"))
        with self.assertRaises(ValueError):
            requested(
                app, scene, dict(render_role="preview", renderer_preset_id="slow")
            )

        from bricklib_application.compositions import view_renderers

        library.scene_presets.append(
            ScenePresetSchema().load(
                dict(source, id="cover", export_renderer_preset_id="slow")
            )
        )
        views = dict(
            scene_preset_id="studio",
            views=[dict(id="front"), dict(id="side", scene_preset_id="cover")],
        )
        self.assertEqual(
            view_renderers(app, dict(all=True, render_role="export"), views),
            {"front": configure("pyrender"), "side": choice},
        )
        self.assertEqual(
            view_renderers(app, dict(all=True, renderer_preset_id="slow"), views),
            {"front": choice, "side": choice},
        )
