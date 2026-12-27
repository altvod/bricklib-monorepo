"""Renderer quality controls and configuration isolation."""

import unittest

from bricklib_rendering.engines import Engine, Setting, configure


class QualityTests(unittest.TestCase):
    def test_typed_choices_and_inactive_settings(self):
        engine = Engine(
            "test",
            "Test",
            "",
            False,
            (
                Setting("enabled", "Enabled", True),
                Setting("amount", "Amount", 0.1, (0.1, 0.2), enabled_by="enabled"),
                Setting("mode", "Mode", "auto", ("auto", 1, 2)),
            ),
        )
        self.assertEqual(
            engine.configure({"enabled": False, "amount": 0.2}),
            engine.configure({"enabled": False}),
        )
        for invalid in ({"mode": True}, {"amount": "0.1"}, {"enabled": 1}):
            with self.assertRaises(ValueError):
                engine.configure(invalid)
        self.assertNotEqual(
            configure("cycles").identity(), configure("pyrender").identity()
        )

    def test_cycles_limits_and_effective_settings(self):
        for invalid in (
            dict(min_samples=32, max_samples=16),
            dict(max_bounces=4, glossy_bounces=6),
            dict(max_bounces=6, transmission_bounces=8),
            dict(noise_threshold=0.25),
            dict(bevel_samples=0),
        ):
            with self.assertRaises(ValueError):
                configure("cycles", invalid)
        self.assertEqual(
            configure("cycles", {"adaptive_sampling": False}),
            configure("cycles", {"adaptive_sampling": False, "noise_threshold": 0.1}),
        )
        alternate = configure(
            "cycles", {"noise_threshold": 0.01, "min_samples": "auto"}
        )
        self.assertNotEqual(alternate.identity(), configure("cycles").identity())
        self.assertEqual(configure(**alternate.payload()), alternate)

    def test_quality_routing_and_viewport_limits(self):
        from bricklib_rendering.errors import InvalidRenderOutputError
        from bricklib_rendering.output import ImageSize
        from bricklib_rendering_pyrender.renderer import _viewport_size

        self.assertTrue(configure("pyrender").automatic)
        self.assertFalse(configure("cycles").automatic)
        for key in ("occlusion_quality", "transmission_quality", "shadow_quality"):
            self.assertFalse(configure("pyrender", {key: "very-high"}).automatic)
            self.assertTrue(configure("pyrender", {key: "low"}).automatic)
        config = configure("pyrender", {"supersampling": 1.5})
        self.assertFalse(config.automatic)
        self.assertEqual(
            _viewport_size(ImageSize(101, 77), config), ImageSize(152, 116)
        )
        for size in (ImageSize(4000, 4000), ImageSize(6000, 100)):
            with self.assertRaises(InvalidRenderOutputError):
                _viewport_size(size, config)

    def test_preset_api_source_round_trip(self):
        import json
        import shutil
        import tempfile
        from pathlib import Path

        import yaml

        from bricklib_application.app import BricklibApplication
        from bricklib_server.server import BricklibApiRouter, BricklibServerConfig
        from bricklib_workspace.project.project_loader import ProjectLoader

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "basic"
            shutil.copytree("examples/basic", root)
            folder = root / "asset-library" / "renderer-presets"
            folder.mkdir(exist_ok=True)
            existing = set(folder.iterdir())
            file = folder / "storage-name.yaml"
            source = dict(
                id="custom",
                engine="pyrender",
                settings=dict(
                    supersampling=1.5,
                    shadow_quality="medium",
                    transmission_quality="ultra",
                ),
                tags=[],
            )
            file.write_text(yaml.safe_dump(source))
            project = root / "project"
            app = BricklibApplication(
                project, ProjectLoader().load_project(str(project))
            )
            router = BricklibApiRouter(app, BricklibServerConfig("127.0.0.1", 8765))
            ref = dict(
                owner=dict(type="library", id="example"),
                kind="renderer-preset",
                id="custom",
            )
            detail = router.handle_get(
                "/api/assets/details?owner_type=library&owner_id=example&kind=renderer-preset&id=custom"
            ).json()["data"]
            self.assertEqual(detail["settings"], source["settings"])

            def post(path, **data):
                return router.handle_post(
                    "/api/assets/" + path,
                    json.dumps(dict(asset_ref=ref, **data)).encode(),
                ).json()

            rendered = post("render-structured-source", detail_data=detail)
            self.assertEqual(yaml.safe_load(rendered["content"]), source)
            for value, valid in [("1.5", True), ("1.2", False)]:
                content = rendered["content"].replace("1.5", value)
                check = post("check-updates", updates={"source": {"content": content}})
                self.assertEqual(check["can_save"], valid)
                if not valid:
                    self.assertIn("supersampling", str(check["diagnostics"]))
            self.assertEqual(set(folder.iterdir()), existing | {file})
