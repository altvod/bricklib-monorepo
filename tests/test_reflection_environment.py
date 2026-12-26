"""Lighting preset reflection controls shared by the two still renderers."""

import unittest
from types import SimpleNamespace

import numpy as np

from bricklib_rendering.lighting import ReflectionEnvironment
from bricklib_rendering_pyrender.reflections import reflection_rig


class ReflectionEnvironmentTest(unittest.TestCase):
    def setUp(self):
        primitive = SimpleNamespace(positions=np.array([[0, 0, 0], [4, 2, 1]]))
        mesh = SimpleNamespace(primitives=[primitive], _bricklib_surface=True)
        pose = np.eye(4)
        pose[0, 3] = 6
        self.scene = SimpleNamespace(
            mesh_nodes=[
                SimpleNamespace(mesh=mesh, pose=pose),
                SimpleNamespace(mesh=SimpleNamespace()),
            ],
            main_camera_node=SimpleNamespace(pose=np.eye(4)),
            get_pose=lambda n: n.pose,
            _bricklib_ambient=np.ones((6, 3)),
        )
        self.scene._bricklib_ambient[4] = 0.65

    def rig(self, mode="product-studio", **options):
        self.scene._bricklib_reflections = ReflectionEnvironment(mode, **options)
        return reflection_rig(self.scene, np)

    def test_default_and_disabled(self):
        self.assertIsNone(reflection_rig(self.scene, np))
        self.assertIsNone(self.rig("current"))
        self.scene._bricklib_ambient[4] = 0
        self.assertIsNone(self.rig())

    def test_panels_fit_bricks_and_obey_energy_controls(self):
        frame, gain, panels = self.rig()
        np.testing.assert_allclose(frame, [8, 1, 0.5, 4])
        self.assertEqual(gain, 1)
        self.assertLess(len(self.rig("soft-studio")[2]), len(panels))
        self.assertLess(len(self.rig(strip_intensity=0)[2]), len(panels))
        self.assertLess(self.rig("high-contrast")[1], 1)
        _, gain, bright = self.rig(exposure_ev=1)
        self.assertEqual(gain, 2)
        np.testing.assert_allclose(bright[:, 3], 2 * panels[:, 3])
        self.assertLess(self.rig(contrast=0)[2][:, 3, :3].max(), 1)
        for mode in ("soft-studio", "product-studio", "high-contrast"):
            self.assertLessEqual(len(self.rig(mode)[2]) * 4, 80)

    def test_camera_and_world_orientation(self):
        base = self.rig()[2]
        rotated = self.rig(rotation_degrees=90)[2]
        np.testing.assert_allclose(rotated[:, 0, 0], -base[:, 0, 1], atol=1e-6)
        cam = self.rig(orientation="camera")[2]
        self.scene.main_camera_node.pose[:3, :3] = [[0, -1, 0], [1, 0, 0], [0, 0, 1]]
        np.testing.assert_allclose(self.rig()[2], base)
        self.assertFalse(np.allclose(self.rig(orientation="camera")[2], cam))
