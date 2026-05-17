import tempfile
import textwrap
import unittest
from pathlib import Path

from bricklib.expression.primitives.formula import Formula
from bricklib.geometry.primitives.transformation import NullTransformation
from bricklib.project.model.registry import ProjectRegistry
from bricklib.project.project_loader import ProjectLoader
from bricklib.registry.brick_geometry import BrickGeometryId
from bricklib.registry.connection import (
    ConnectionPortId,
    ConnectionPrimitiveId,
    ContinuousRotationSymmetry,
)
from bricklib.registry.material import MaterialId
from bricklib.registry.materialization import SingleMaterial
from bricklib.registry.rendering import CameraPresetId, LightingPresetId


class ProjectLoaderTest(unittest.TestCase):
    def test_load_project_registry(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            project_path = Path(temporary_directory)
            self._write_project_fixture(project_path)

            registry = ProjectLoader().load_project(str(project_path))

        self.assertIsInstance(registry, ProjectRegistry)
        self.assertEqual(
            registry.connection_primitives[0].id, ConnectionPrimitiveId("stud")
        )
        self.assertEqual(
            registry.connection_primitives[0].rotation_symmetry,
            ContinuousRotationSymmetry(),
        )
        self.assertEqual(registry.connection_ports[0].id, ConnectionPortId("studs"))
        self.assertEqual(registry.brick_geometries[0].id, BrickGeometryId("brick-2x4"))
        self.assertEqual(registry.materials[0].id, MaterialId("red-pla"))
        self.assertEqual(
            registry.materialized_bricks[0].materialization,
            SingleMaterial(MaterialId("red-pla")),
        )
        self.assertEqual(registry.variable_definitions[0].value, Formula("9.6 mm"))
        self.assertEqual(registry.brick_geometries[0].offset, NullTransformation())
        self.assertEqual(registry.camera_presets[0].id, CameraPresetId("isometric"))
        self.assertEqual(registry.lighting_presets[0].id, LightingPresetId("studio"))

    def _write_project_fixture(self, project_path: Path) -> None:
        for directory in (
            "connection-primitives",
            "connection-ports",
            "brick-geometries",
            "materials",
            "materialized-bricks",
            "camera-presets",
            "lighting-presets",
        ):
            (project_path / directory).mkdir()

        self._write(
            project_path / "connection-primitives" / "stud.yaml",
            """
            id:
              value: stud
            rotation_symmetry:
              type: continuous
            """,
        )
        self._write(
            project_path / "connection-ports" / "studs.yaml",
            """
            id:
              value: studs
            provided_primitives:
              - primitive_id:
                  value: stud
                axis:
                  origin:
                    x: "0"
                    y: "0"
                    z: "0"
                  vector:
                    dx: "0"
                    dy: "0"
                    dz: "1"
                rotation_offset: 0 deg
            accepted_primitives: []
            """,
        )
        self._write(
            project_path / "brick-geometries" / "brick-2x4.yaml",
            """
            id:
              value: brick-2x4
            filename: models/brick-2x4.3mf
            offset:
              type: null
            connections: []
            """,
        )
        self._write(
            project_path / "materials" / "red-pla.yaml",
            """
            id:
              value: red-pla
            type:
              value: pla
            vendor_info:
              vendor_name: Generic
              vendor_material_id: null
              vendor_material_name: Red PLA
            representation:
              color:
                hex: "#cc2222"
            """,
        )
        self._write(
            project_path / "materialized-bricks" / "red-brick.yaml",
            """
            id:
              value: red-brick
            geometry_id:
              value: brick-2x4
            materialization:
              type: single
              material_id:
                value: red-pla
            """,
        )
        self._write(
            project_path / "camera-presets" / "isometric.yaml",
            """
            id:
              value: isometric
            camera:
              type: directional
              direction:
                dx: "1"
                dy: "-1"
                dz: "0.8"
              up:
                dx: "0"
                dy: "0"
                dz: "1"
            """,
        )
        self._write(
            project_path / "lighting-presets" / "studio.yaml",
            """
            id:
              value: studio
            lights:
              - type: ambient
                color:
                  red: 1
                  green: 1
                  blue: 1
                intensity: 0.4
              - type: directional
                color:
                  red: 1
                  green: 1
                  blue: 1
                intensity: 1.5
                direction:
                  dx: "-1"
                  dy: "-1"
                  dz: "-2"
            """,
        )
        self._write(
            project_path / "variables.yaml",
            """
            variables:
              - id:
                  value: height
                name:
                  name: height
                value: 9.6 mm
            """,
        )

    def _write(self, path: Path, content: str) -> None:
        path.write_text(textwrap.dedent(content).strip() + "\n", encoding="utf-8")
