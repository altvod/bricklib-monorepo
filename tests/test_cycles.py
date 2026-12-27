"""Still renderer selection, isolation and the external Blender boundary."""

import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import numpy as np
from PIL import Image

from bricklib_cli.config import BricklibCliConfigLoader
from bricklib_cli.tool import BricklibCli, _build_parser
from bricklib_core.orchestration.cancellation import TaskCancelledError
from bricklib_rendering.engines import configure
from bricklib_rendering.errors import MissingRenderDependencyError, RenderBackendError
from bricklib_rendering.lighting import ReflectionEnvironment
from bricklib_rendering.material import RenderTransmission
from bricklib_rendering.output import ImageSize
from bricklib_rendering_pyrender import cycles
from bricklib_rendering_pyrender.cycles_scene import write_scene
from bricklib_rendering_pyrender.finish import line_strips


class CyclesTest(unittest.TestCase):
    def test_renderer_selection_and_preset_precedence(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "cli.yaml").write_text(
                "version: 1\ndefaults:\n  render-preset: photo\n"
                "render-presets:\n  photo:\n    renderer-preset: photo-quality\n"
            )
            config = BricklibCliConfigLoader().load(root)
        app = Mock()
        result = app.render_brick.return_value
        result.output_file = Path("test.png")
        result.pixel_size = ImageSize(32, 32)
        cli = BricklibCli(app, config, stdout=io.StringIO())
        parser = _build_parser()
        for flags, expected in [
            ([], "photo-quality"),
            (["--renderer-preset", "my-renderer"], "my-renderer"),
            (["--render-role", "preview"], None),
        ]:
            ns = parser.parse_args(["project", "render", "brick", "one", *flags])
            ns.command_factory(ns).invoke(cli)
            self.assertEqual(
                app.render_brick.call_args.args[0].renderer_preset_id, expected
            )
            self.assertEqual(
                app.render_brick.call_args.args[0].render_role,
                "preview" if expected is None else "export",
            )
            ns = parser.parse_args(
                [
                    "project",
                    "render",
                    "composition",
                    "demo",
                    "--output-dir",
                    "out",
                    *flags,
                ]
            )
            with patch("bricklib_cli.tool.render_files", return_value=[]) as render:
                ns.command_factory(ns).invoke(cli)
                self.assertEqual(
                    render.call_args.kwargs["renderer_preset_id"], expected
                )
                self.assertEqual(
                    render.call_args.kwargs["render_role"],
                    "preview" if expected is None else "export",
                )

    def test_removed_selection_is_rejected(self):
        from bricklib_cli.config import BricklibCliConfigError
        from bricklib_cli.tool import _ArgumentExit

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "cli.yaml").write_text(
                "version: 1\nrender-presets:\n  photo:\n    render-profile: realistic\n"
            )
            with self.assertRaisesRegex(BricklibCliConfigError, "renderer-preset"):
                BricklibCliConfigLoader().load(root)
        with self.assertRaisesRegex(_ArgumentExit, "unrecognized arguments"):
            _build_parser().parse_args(
                ["project", "render", "brick", "one", "--render-profile", "realistic"]
            )

    def test_dependency_is_optional(self):
        with patch.dict(os.environ, BRICKLIB_BLENDER="/missing/bricklib/blender"):
            with self.assertRaisesRegex(
                MissingRenderDependencyError, "BRICKLIB_BLENDER"
            ):
                cycles.CyclesRenderer(Mock(), configure("cycles"))
            with self.assertRaises(ValueError):
                cycles.CyclesRenderer(Mock(), configure("pyrender"))

    def test_cancel_stops_child(self):
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(cycles.subprocess, "Popen") as start,
            patch.object(
                cycles, "raise_if_cancelled", side_effect=TaskCancelledError()
            ),
        ):
            child = start.return_value.__enter__.return_value
            child.poll.return_value = None
            with self.assertRaises(TaskCancelledError):
                cycles._run(["blender"], Path(tmp))
            child.kill.assert_called_once()

    def test_missing_image_rejected(self):
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(cycles.subprocess, "Popen") as start,
        ):
            child = start.return_value.__enter__.return_value
            child.returncode = child.poll.return_value = 0
            with self.assertRaisesRegex(RenderBackendError, "Cycles render failed"):
                cycles._run(["blender"], Path(tmp))

    def test_black_outline_is_an_overlay_and_mesh_instances_share_geometry(self):
        material = SimpleNamespace(
            baseColorFactor=[0, 0, 0, 1],
            roughnessFactor=1,
            metallicFactor=0,
            emissiveFactor=[0, 0, 0],
        )
        primitive = SimpleNamespace(
            mode=4,
            material=material,
            positions=np.eye(3),
            normals=None,
            indices=None,
        )
        mesh = SimpleNamespace(primitives=[primitive])
        scene = Mock(
            mesh_nodes=[
                SimpleNamespace(name=name + "/0/edge", mesh=mesh)
                for name in ("left", "right")
            ],
            light_nodes=[],
            ambient_light=[1, 1, 1],
            _bricklib_ambient=np.zeros((6, 3)),
        )
        scene.get_pose.return_value = np.eye(4)
        scene.main_camera_node.camera = SimpleNamespace(xmag=12, ymag=18)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_scene(root, scene, ImageSize(120, 180), True, np)
            info = json.loads((root / "scene.json").read_text())
            self.assertEqual(info["scale"], 36)
            self.assertEqual(len(info["objects"]), 2)
            self.assertEqual([p["typ"] for p in info["parts"]], ["edge"])
            with np.load(root / "scene.npz", allow_pickle=False) as arrays:
                np.testing.assert_array_equal(arrays["f0"], [[0, 1, 2]])

    def test_gloss_and_haze_reach_cycles_independently_of_roughness(self):
        primitive = SimpleNamespace(
            mode=4,
            material=SimpleNamespace(
                baseColorFactor=[1, 1, 1, 1],
                roughnessFactor=0.08,
                metallicFactor=0,
                emissiveFactor=[0, 0, 0],
            ),
            positions=np.eye(3),
            normals=np.eye(3),
            indices=None,
            _bricklib_transmission=RenderTransmission(0.92, 1.47, haze=0.25),
        )
        mesh = SimpleNamespace(
            primitives=[primitive],
            _bricklib_surface=True,
            _bricklib_specular=0.65,
            _bricklib_bevel_radius=0.0,
        )
        scene = Mock(
            mesh_nodes=[SimpleNamespace(name="pane", mesh=mesh)],
            light_nodes=[],
            ambient_light=[1, 1, 1],
            _bricklib_ambient=np.zeros((6, 3)),
        )
        scene.get_pose.return_value = np.eye(4)
        scene.main_camera_node.camera = SimpleNamespace(xmag=12, ymag=18)
        scene._bricklib_reflections = ReflectionEnvironment(
            "product-studio", exposure_ev=1
        )
        scene._bricklib_ambient[0] = 1
        scene._bricklib_ambient[4] = 0.65
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_scene(root, scene, ImageSize(120, 180), True, np)
            data = json.loads((root / "scene.json").read_text())
            self.assertEqual(data["reflection_gain"], 2)
            self.assertTrue(data["panels"])
            (part,) = data["parts"]
        self.assertEqual(part["transmission"], [0.92, 1.47])
        self.assertEqual(part["rough"], 0.08)
        self.assertEqual(part["specular"], 0.65)
        self.assertEqual(part["bevel_radius_mm"], 0.0)
        self.assertEqual(part["haze"], 0.25)

    def test_line_expansion_scales_with_projection(self):
        line = Mock(positions=np.array([[0, 0, 0], [1, 0, 0]]), indices=[[0, 1]])
        vertices, faces = line_strips(
            line, Mock(ymag=10), np.eye(4), ImageSize(100, 100), np
        )
        self.assertAlmostEqual(np.linalg.norm(vertices[0] - vertices[1]), 0.2)
        self.assertEqual(faces.shape, (2, 3))

    def test_sample_limits_background_metadata_and_temporary_cleanup(self):
        source = Mock()
        source.dependencies.pillow_image = Image
        output = Mock(pixel_size=ImageSize(4, 3))
        scene = Mock(bg_color=(0.2, 0.4, 0.6, 1))
        source.prepare_scene.return_value = scene, output
        request = Mock()
        with (
            patch.object(cycles, "_executable", return_value=Path(__file__)),
            patch.object(cycles, "write_scene"),
            patch.dict(os.environ, BRICKLIB_CYCLES_PERSISTENT="0"),
            patch.object(cycles, "_run") as run,
        ):

            def render(command, directory):
                self.assertIn("--disable-autoexec", command)
                Image.new("RGBA", (4, 3), (0, 0, 0, 0)).save(directory / "image.png")

            run.side_effect = render
            for samples in (16, 32, 64, 128, 256, 512, 1024):
                renderer = cycles.CyclesRenderer(
                    source, configure("cycles", {"max_samples": samples})
                )
                result = renderer.render(request)
                command, directory = run.call_args.args
                self.assertEqual(command[-2], str(samples))
                self.assertFalse(directory.exists())
                self.assertIs(result.resolution, output.resolution)
                self.assertIs(result.physical_size, output.physical_size)
                with Image.open(io.BytesIO(result.image)) as png:
                    self.assertEqual(png.getpixel((0, 0)), (51, 102, 153, 255))

    def test_default_worker_shared_across_settings_without_changing_cache(self):
        source = Mock()
        source.dependencies.pillow_image = Image
        output = Mock(pixel_size=ImageSize(4, 3))
        source.prepare_scene.return_value = Mock(bg_color=(0, 0, 0, 0)), output

        def render(command, identity, directory, samples, device):
            self.assertIn("--factory-startup", command)
            self.assertIn("--disable-autoexec", command)
            self.assertEqual(device, "CPU")
            Image.new("RGBA", (4, 3)).save(directory / "image.png")

        with (
            patch.dict(os.environ, BRICKLIB_CYCLES_DEVICE="CPU"),
            patch.object(cycles, "_executable", return_value=Path(__file__)),
            patch.object(cycles, "write_scene"),
            patch.object(cycles.worker, "render", side_effect=render) as run,
        ):
            os.environ.pop("BRICKLIB_CYCLES_PERSISTENT", None)
            draft = cycles.CyclesRenderer(
                source, configure("cycles", {"max_samples": 16})
            )
            high = cycles.CyclesRenderer(
                source, configure("cycles", {"max_samples": 256})
            )
            draft.render(Mock())
            high.render(Mock())
            first, second = run.call_args_list
            self.assertEqual(first.args[1], second.args[1])
            self.assertEqual((first.args[3], second.args[3]), (16, 256))
            self.assertNotEqual(first.args[2], second.args[2])
            self.assertFalse(first.args[2].exists())
            self.assertNotEqual(draft.cache_identity(), high.cache_identity())
            os.environ["BRICKLIB_CYCLES_PERSISTENT"] = "0"
            isolated = cycles.CyclesRenderer(
                source, configure("cycles", {"max_samples": 256})
            )
            self.assertEqual(isolated.cache_identity(), high.cache_identity())
