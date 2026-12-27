"""Desktop integrations use the same project and operation boundaries as Studio."""

import json
import os
import tempfile
import threading
import time
import unittest
from dataclasses import replace
from email.message import Message
from pathlib import Path
from unittest.mock import patch

import numpy as np

from bricklib_application.app import BricklibApplication
from bricklib_application.external_apps import build_scene
from bricklib_external_apps import bridge
from bricklib_external_apps.api import ExternalApp
from bricklib_external_apps_bambu_studio.plugin import Profiles
from bricklib_server.desktop import Desktop
from bricklib_server.exports import _operation_artifact_response
from bricklib_server.http import BricklibServerConfig
from bricklib_server.operations import OperationArtifact
from bricklib_server.server import BricklibApiRouter
from bricklib_workspace.project.project_loader import ProjectLoader


def asset(kind, name):
    owner = dict(type="library", id="example")
    if kind == "composition":
        owner = dict(type="project", id="example-project")
    return dict(kind=kind, asset_ref=dict(kind=kind, id=name, owner=owner))


class Recorder(ExternalApp):
    """Test app without GUI access."""

    name = "Inspector"
    scene = None

    def available(self):
        return True

    def open_scene(self, scene, check_cancelled):
        check_cancelled()
        self.scene = scene
        return "Check materials"


class ExternalAppsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = Path("examples/basic/project").resolve()
        cls.app = BricklibApplication(path, ProjectLoader().load_project(str(path)))

    def setUp(self):
        self.target = Recorder()
        self.scene = asset("brick-geometry", "brick-01")
        self.request = json.dumps(
            dict(type="open-external-app", application_id="test", scene=self.scene)
        ).encode()

    def router(self, desktop):
        return BricklibApiRouter(
            self.app, BricklibServerConfig("127.0.0.1", 8765, desktop=desktop)
        )

    def test_denied_before_discovery_or_scene_resolution(self):
        with (
            patch.dict(os.environ, {"BRICKLIB_EXTERNAL_APPS": "test"}, clear=True),
            patch("bricklib_server.desktop.discover") as discover,
        ):
            desktop = Desktop.from_env()
            discover.assert_not_called()
        for policy in [
            desktop,
            Desktop(True),
            Desktop(True, ("other",), {"test": self.target}),
            Desktop(False, ("test",), {"test": self.target}),
        ]:
            router = self.router(policy)
            self.assertEqual(
                router.handle_get("/api/project").json()["external_apps"], []
            )
            result = router.handle_post(
                "/api/operations", self.request, trusted_desktop=True
            )
            self.assertEqual(result.status, 403)
        self.assertIsNone(self.target.scene)

    def test_files_are_not_model_download_channels(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            config = BricklibServerConfig(
                "127.0.0.1", 8765, render_cache_dir=root, serve_ui=True
            )
            router = BricklibApiRouter(self.app, config)
            with patch("bricklib_server.server._ui_root", return_value=root):
                for name in ("brick.3mf", "mesh.STL", "scene.glb", "stuff.zip"):
                    path = root / name
                    path.write_bytes(b"private")
                    for url in ("/" + name, "/api/previews/cache/" + name):
                        self.assertEqual(router.handle_get(url).status, 404)
                    artifact = OperationArtifact("preview.pdf", "application/pdf", path)
                    self.assertEqual(_operation_artifact_response(artifact).status, 403)

    def test_native_dispatch_uses_only_explicit_plugins(self):
        env = {"BRICKLIB_ALLOW_3D_EXPORT": "1", "BRICKLIB_EXTERNAL_APPS": "test"}
        with (
            patch.dict(os.environ, env, clear=True),
            patch(
                "bricklib_server.desktop.discover", return_value={"test": self.target}
            ) as discover,
        ):
            desktop = Desktop.from_env()
            discover.assert_called_once_with(("test",))
        router = self.router(desktop)
        self.assertEqual(
            router.handle_get("/api/project").json()["external_apps"][0]["id"], "test"
        )
        response = router.handle_post(
            "/api/operations", self.request, trusted_desktop=True
        )
        for _ in range(400):
            op = router.handle_get(
                "/api/operations/" + response.json()["operation_id"]
            ).json()
            if op["status"] in ("failed", "succeeded"):
                break
            time.sleep(0.025)
        self.assertEqual(op["status"], "succeeded", op)
        self.assertEqual(self.target.scene.instances[0].name, "brick-01")

    def test_browser_boundary(self):
        policy = Desktop(True, ("test",), {"test": self.target})
        headers = Message()
        headers["Host"] = "localhost:8764"
        headers["Content-Type"] = "application/json"
        headers["Origin"] = "https://elsewhere.test"
        self.assertFalse(policy.trusted(headers, "127.0.0.1"))
        headers.replace_header("Origin", "http://localhost:8764")
        self.assertTrue(policy.trusted(headers, "127.0.0.1"))
        self.assertFalse(policy.trusted(headers, "192.0.2.1"))
        self.assertEqual(
            self.router(policy).handle_post("/api/operations", self.request).status, 403
        )

    def test_compose_handoff_and_no_download(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            stop = threading.Event()
            thread = threading.Thread(
                target=bridge.serve,
                args=(root, {"test": self.target}, lambda: not stop.is_set()),
                daemon=True,
            )
            thread.start()
            try:
                router = self.router(Desktop(True, ("test",), directory=root))
                for _ in range(100):
                    if bridge.catalog(root):
                        break
                    time.sleep(0.02)
                result = router.handle_post(
                    "/api/operations", self.request, trusted_desktop=True
                ).json()
                url = "/api/operations/" + result["operation_id"]
                for _ in range(400):
                    result = router.handle_get(url).json()
                    if result["status"] in ("failed", "succeeded"):
                        break
                    time.sleep(0.025)
                self.assertEqual(result["status"], "succeeded", result)
                self.assertNotIn("artifact", result)
                self.assertEqual(result["progress"]["message"], "Check materials")
                self.assertIsNone(self.target.scene.models[0][0].material)
                self.assertGreaterEqual(
                    router.handle_get(url + "/artifact").status, 400
                )
                self.assertEqual([x.name for x in root.iterdir()], ["apps.json"])
            finally:
                stop.set()
                thread.join(2)

    def test_layout_counts_and_per_part_materials(self):
        for scene in [self.scene, asset("materialized-brick", "brick-03-two-color")]:
            layout = build_scene(
                self.app,
                dict(
                    kind="brick-layout",
                    placement="linear",
                    spacing_mm=3,
                    bricks=[dict(asset_ref=scene["asset_ref"], count=2)],
                ),
            )
            self.assertEqual(len(layout.models), 1)
            self.assertEqual(len(layout.instances), 2)
            self.assertGreater(
                layout.instances[1].transform[0, 3], layout.instances[0].transform[0, 3]
            )
        self.assertEqual(
            {p.material.name for p in layout.models[0]},
            {"example-material", "example-accent-material"},
        )

    def test_composition_modes(self):
        source = asset("composition", "assembled-line")
        assembly = build_scene(self.app, source)
        loose = build_scene(self.app, source | dict(kind="composition-bricks"))
        self.assertTrue(assembly.assembled)
        self.assertFalse(loose.assembled)
        self.assertEqual(len(assembly.instances), len(loose.instances))
        self.assertFalse(
            np.array_equal(
                assembly.instances[1].transform, loose.instances[1].transform
            )
        )

    def test_vendor_match_requires_code_and_compatible_printer(self):
        material = (
            build_scene(self.app, asset("materialized-brick", "brick-01-default"))
            .models[0][0]
            .material
        )
        material = replace(material, vendor_name="BambuLab", vendor_material_id="100")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)

            def save(kind, name, **data):
                (root / kind).mkdir(exist_ok=True)
                (root / kind / (name + ".json")).write_text(json.dumps(data))

            save(
                "machine",
                "Test",
                default_print_profile="Standard",
                default_filament_profile=["Default"],
            )
            save("process", "Standard")
            save("filament", "Default", name_of_profile="fallback")
            save(
                "filament",
                "filaments_color_codes",
                data=[
                    dict(
                        fila_color_code="100",
                        fila_color=["#FEDCBAFF"],
                        fila_id="A",
                        fila_type="PLA",
                    )
                ],
            )
            save("filament", "Bambu PLA @base", filament_id="A")
            save(
                "filament",
                "Bambu PLA @Test",
                inherits="Bambu PLA @base",
                compatible_printers=["Test"],
            )
            profiles = Profiles(root, "Test")
            self.assertEqual(
                profiles.filament(material)[0]["filament_colour"], ["#FEDCBA"]
            )
            self.assertTrue(
                profiles.filament(replace(material, vendor_name="Other"))[1]
            )
            profiles.printer = "Other"
            self.assertTrue(profiles.filament(material)[1])
            self.assertFalse(profiles.filament(None)[1])
