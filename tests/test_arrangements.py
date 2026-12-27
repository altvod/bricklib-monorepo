"""Arrangement contract and integration tests."""

import unittest

from marshmallow import ValidationError

from bricklib_video.serialization.schemas.arrangement import TransitionStyleSchema
from bricklib_video.serialization.schemas.video import VideoSchema


def clip(*endpoints, **kwargs):
    return VideoSchema().load(
        dict(
            id="test",
            clips=[
                dict(
                    type="arrangement",
                    initial=endpoints[0],
                    transitions=[dict(destination=x) for x in endpoints[1:]],
                    **kwargs,
                )
            ],
        )
    )


EMPTY = {"type": "empty"}
CAR = {"type": "manual", "manual": "car"}


class ConfigurationTests(unittest.TestCase):
    def test_roundtrip(self):
        for value in (
            clip(EMPTY, CAR, EMPTY),
            clip(CAR, CAR, leftovers={"type": "scatter"}),
        ):
            self.assertEqual(value, VideoSchema().load(VideoSchema().dump(value)))
        schema = TransitionStyleSchema()
        style = schema.load(dict(id="swarm", trajectory=dict(path=dict(type="curved"))))
        self.assertEqual(style, schema.load(schema.dump(style)))

    def test_invalid(self):
        for endpoints in [
            (CAR,),
            (EMPTY, EMPTY),
            (CAR, EMPTY, CAR),
            (CAR, dict(type="empty", leftovers={"type": "keep"})),
        ]:
            with self.assertRaises(ValidationError):
                clip(*endpoints)


class InventoryTests(unittest.TestCase):
    def test_inventory(self):
        import numpy as np

        from bricklib_video.arrangements import Brick, pose, reconcile

        c = clip(CAR, CAR, CAR, inventory={"mode": "conserved"}).clips[0]
        parts = [
            [Brick(str(j), str(k), pose()) for k, n in enumerate(row) for j in range(n)]
            for row in [(20, 4, 0, 10), (15, 0, 4, 12), (25, 0, 0, 8)]
        ]
        boxes = {str(k): np.array([[-1] * 3, [1] * 3]) for k in range(4)}
        scene = reconcile(c, parts, c.transitions, boxes, {})
        self.assertEqual(
            [sum(x.reserve for x in s.values()) for s in scene.states], [11, 14, 12]
        )
        self.assertTrue(all(len(s) == 45 for s in scene.states))
        self.assertTrue(
            np.allclose(scene.states[1]["1", 0].pose, scene.states[2]["1", 0].pose)
        )

    def test_example_history(self):
        from bricklib_workspace.project.project_loader import ProjectLoader
        from bricklib_workspace.videos.arrangements import resolve_scene
        from bricklib_workspace.videos.resolution import ProjectVideoResolver

        path = "examples/basic/project"
        resolver = ProjectVideoResolver(path, ProjectLoader().load_project(path))
        scene = resolve_scene(
            resolver,
            clip(EMPTY, dict(CAR, manual="three-block-line", group="all")).clips[0],
        )
        bricks = list(scene.states[1].values())
        self.assertEqual(len(bricks), 21)
        self.assertEqual(sum(b.copied for b in bricks), 2)
        self.assertTrue(any(b.enactment for b in bricks))


class TimingTests(unittest.TestCase):
    def test_attachment(self):
        from bricklib_video.arrangement_timing import construction
        from bricklib_video.arrangements import Brick, pose

        parts = [
            ("main", None, 0),
            ("front", "main", 1),
            ("a", "front", 4),
            ("x", "main", 5),
            ("b", "front", 6),
            ("rear", "main", 9),
            ("c", "rear", 10),
            ("d", "rear", 11),
        ]
        state = {
            k: Brick(k, "wheel", pose(), parent, slot) for k, parent, slot in parts
        }
        times, _, _ = construction(state, 0.5, 0.5, False)
        self.assertEqual(
            [times[x] for x in ("a", "b", "front", "x", "rear")],
            [-2, -1.5, -1, -0.5, 0],
        )
        self.assertEqual([times[x] for x in ("c", "d")], [-1, -0.5])
        self.assertEqual(set(construction(state, 0, 0, False)[0].values()), {0})

    def test_barrier(self):
        from bricklib_video.arrangement_timing import Schedule, Sequence

        t = Schedule({}, {}, {}, 1, 1, False)
        a = Sequence(None, (t, t), (0, 0, 0), False)
        self.assertEqual(a.frames(30), 61)
        self.assertEqual(a.locate(30, 30), (0, 1))
        self.assertEqual(a.locate(31, 30), (1, 1 / 30))


class MotionTests(unittest.TestCase):
    def test_motion(self):
        import numpy as np

        from bricklib_video.arrangement_motion import Motion
        from bricklib_video.arrangement_timing import plan_sequence
        from bricklib_video.arrangements import Brick, pose, reconcile

        c = clip(EMPTY, CAR, EMPTY).clips[0]
        parts = [
            [],
            [Brick("a", "red", pose()), Brick("b", "red", pose([2, 0, 0]), "a", 1)],
            [],
        ]
        config = dict(
            seed=34,
            trajectory={"path": {"type": "spiral"}},
            incoming_bricks={"mode": "materialize"},
            outgoing_bricks={"mode": "fade"},
        )
        scene = reconcile(
            c, parts, [config, config], {"red": np.array([[-1] * 3, [1] * 3])}, {}
        )
        plan = plan_sequence(c, scene)
        first, last = [Motion(plan, i, np.zeros(3), 5) for i in range(2)]
        self.assertEqual(len(first.sample(0)), 0)
        self.assertEqual(len(last.sample(1)), 0)
        for k in scene.states[1]:
            self.assertTrue(np.allclose(first.sample(1)[k][0], last.sample(0)[k][0]))
            self.assertTrue(0 < first.sample(0.5)[k][1] < 1)
            self.assertTrue(0 < last.sample(0.5)[k][1] < 1)


class ArrangementIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from bricklib_workspace.project.project_loader import ProjectLoader
        from bricklib_workspace.videos.resolution import ProjectVideoResolver

        path = "examples/basic/project"
        cls.resolver = ProjectVideoResolver(path, ProjectLoader().load_project(path))

    def test_inventory_aliases_and_prepared_roundtrip(self):
        from dataclasses import replace
        from pathlib import Path
        from tempfile import TemporaryDirectory

        import numpy as np

        from bricklib_core.ids.project import VideoId
        from bricklib_video.arrangement_archive import load, save
        from bricklib_video.arrangement_motion import Motion

        resolved = self.resolver.resolve_video(VideoId("arrangement-tour")).clips[0]
        seq = resolved.sequence
        self.assertEqual(seq.scene.stock.total(), 10)
        self.assertEqual([len(x) for x in seq.scene.states], [0, 10, 10, 0])
        self.assertEqual([s.reverse for s in seq.schedules], [False, True, False])
        self.assertEqual(
            sum(r["leftover"] for r in seq.scene.report() if r["arrangement"] == 1), 3
        )
        seq = replace(seq, scene=replace(seq.scene, axes=tuple(np.eye(3)[:2])))
        with TemporaryDirectory() as d:
            path = Path(d) / "plan.json"
            save(path, resolved.source, seq)
            restored = load(path, resolved.source)
            with self.assertRaisesRegex(ValueError, "changed"):
                load(path, replace(resolved.source, seed=532))
        for index in range(3):
            a = Motion(seq, index, np.zeros(3), 100)
            b = Motion(restored, index, np.zeros(3), 100)
            for phase in (0, 0.23, 0.5, 0.9, 1):
                expected = a.sample(phase)
                actual = b.sample(phase)
                self.assertEqual(expected.keys(), actual.keys())
                for key, (m, opacity) in expected.items():
                    np.testing.assert_allclose(actual[key][0], m)
                    self.assertEqual(actual[key][1], opacity)

    def test_style_rename(self):
        import shutil
        import tempfile
        from pathlib import Path

        from bricklib_assets.references import AssetRef, ProjectRef
        from bricklib_workspace.project.editor import ProjectWorkspaceEditor
        from bricklib_workspace.project.project_loader import ProjectLoader

        with tempfile.TemporaryDirectory() as directory:
            p = Path(directory) / "basic/project"
            shutil.copytree("examples/basic", p.parent)
            editor = ProjectWorkspaceEditor(p, ProjectLoader().load_project(p))
            ref = AssetRef(ProjectRef("example-project"), "transition-style", "sweep")
            result = editor.change_id(ref, "sky")
            self.assertTrue(result.can_save, result.diagnostics)
            self.assertEqual(
                (p / "videos/arrangement-tour.yaml").read_text().count("style: sky"), 2
            )
            self.assertEqual(
                ProjectLoader().load_project(p).transition_styles[0].id.value, "sky"
            )

    def test_invalid_manual_stock(self):
        from bricklib_workspace.videos.resolution import VideoResolutionError

        c = clip(
            EMPTY,
            dict(CAR, manual="three-block-line", group="all"),
            inventory={"type": "set", "set": "set-001"},
        )
        with self.assertRaisesRegex(VideoResolutionError, "available"):
            self.resolver.resolve_video_config(c)

    def test_full_path_and_reverse(self):
        from dataclasses import replace

        import numpy as np

        from bricklib_video.arrangement_motion import Motion

        c = clip(
            EMPTY,
            dict(
                CAR, manual="three-block-line", group="subassembly-1", hold_seconds=0.23
            ),
        )
        seq = self.resolver.resolve_video_config(c).clips[0].sequence
        rev = replace(seq, reverse=True)
        for f in range(seq.frames(29.97)):
            self.assertEqual(
                seq.locate(f, 29.97), rev.locate(seq.frames(29.97) - 1 - f, 29.97)
            )
        setting = seq.scene.settings[0] | {"trajectory": {"approach": {"mode": "full"}}}
        seq = replace(seq, scene=replace(seq.scene, settings=(setting,)))
        motion = Motion(seq, 0, np.zeros(3), 50)
        self.assertTrue(
            all(np.isfinite(m).all() for m, _ in motion.sample(0.88).values())
        )

    def test_policies(self):
        import numpy as np

        from bricklib_video.arrangement_motion import Motion
        from bricklib_video.arrangement_timing import plan_sequence
        from bricklib_video.arrangements import Brick, pose, reconcile

        ep = {"type": "composition", "composition": "pile"}
        red = Brick("a", "red", pose())
        green = Brick("b", "green", pose([10, 0, 0]))
        parts = [[red, green], [red]]
        boxes = {k: np.array([[-1] * 3, [1] * 3]) for k in ("red", "green")}
        for mode in ("keep", "scatter", "hidden"):
            c = clip(ep, dict(ep, leftovers={"type": mode})).clips[0]
            scene = reconcile(c, parts, [{"seed": 0}], boxes, {})
            if mode == "hidden":
                self.assertNotIn(("green", 0), scene.states[1])
                continue
            changed = scene.states[1]["green", 0].pose
            self.assertEqual(np.allclose(changed, green.pose), mode == "keep")
        c = clip(dict(ep, omit_unused=True), ep).clips[0]
        self.assertEqual(reconcile(c, parts, c.transitions, boxes, {}).stock.total(), 1)
        c = clip(ep, ep).clips[0]
        for mode in ("fly-away", "fade", "error"):
            scene = reconcile(
                c, parts, [dict(seed=21, outgoing_bricks={"mode": mode})], boxes, {}
            )
            if mode == "error":
                with self.assertRaisesRegex(ValueError, "outgoing"):
                    plan_sequence(c, scene)
                continue
            m = Motion(plan_sequence(c, scene), 0, np.zeros(3), 20)
            mid, alpha = m.sample(0.5)["green", 0]
            self.assertEqual(alpha, 0.5 if mode == "fade" else 1)
            self.assertEqual(np.allclose(mid, green.pose), mode == "fade")


class CameraTests(unittest.TestCase):
    def plan(self, framing, reverse=False, empty=False):
        from dataclasses import replace

        import numpy as np

        from bricklib_video.arrangement_camera import CameraPlan
        from bricklib_video.arrangement_motion import Motion
        from bricklib_video.arrangement_timing import plan_sequence
        from bricklib_video.arrangements import Brick, pose, reconcile

        c = clip(
            EMPTY if empty else CAR,
            CAR,
            camera=dict(framing=framing, orbit={"angle_degrees": 55}),
        ).clips[0]
        parts = [
            [] if empty else [Brick("a", "red", pose([-10, 0, 0]))],
            [Brick("a", "red", pose([10, 0, 0]))],
        ]
        config = dict(seed=34, trajectory={"path": {"type": "spiral", "radius_mm": 15}})
        scene = reconcile(
            c, parts, [config], {"red": np.array([[-1] * 3, [1] * 3])}, {}
        )
        seq = replace(
            plan_sequence(c, replace(scene, axes=tuple(np.eye(3)[:2]))), reverse=reverse
        )
        return CameraPlan(
            seq, [Motion(seq, 0, np.zeros(3), 20)], c.camera, 1.5, 30, np.zeros(3), 20
        )

    def test_motion_and_orbit_containment_and_reverse(self):
        import numpy as np

        for mode in ("static", "dynamic", "cinematic"):
            f = dict(mode=mode)
            plan = self.plan(f)
            reverse = self.plan(f, True)
            for i in range(plan.count):
                center, size = plan.at(i)
                other, back = reverse.at(plan.count - 1 - i)
                np.testing.assert_allclose(center, other, atol=1e-7)
                self.assertAlmostEqual(size, back)
                if mode == "static":
                    self.assertEqual(size, plan.at(0)[1])
                    np.testing.assert_array_equal(center, plan.at(0)[0])
                points, _ = plan.geometry(*plan.sequence.locate(i, 30), "all")
                self.assertLessEqual(
                    abs((points - center) @ plan.axes(i).T).max() * 1.1, size + 1e-7
                )

    def test_static_sources(self):
        import numpy as np

        c, h = self.plan(
            dict(mode="static", bounds="explicit", width_mm=90, target_mm=[5, 2, 1])
        ).at(3)
        np.testing.assert_array_equal(c, [5, 2, 1])
        self.assertEqual(h, 30)
        selected = self.plan(
            dict(mode="static", bounds="arrangements", arrangements=[1])
        )
        self.assertLess(
            selected.half, self.plan(dict(mode="static", bounds="arrangements")).half
        )
        self.assertLess(
            self.plan(dict(mode="static"), empty=True).half,
            self.plan(dict(mode="static", include_entrances=True), empty=True).half,
        )
        for mode in ("static-scene", "static-model"):
            self.assertEqual(self.plan(dict(mode=mode)).half, 20)

    def test_invalid_framing(self):
        for framing in [
            dict(mode="static", bounds="explicit", width_mm=5),
            dict(mode="static", bounds="arrangements", arrangements=[2]),
            dict(mode="static", bounds="arrangements", arrangements=[]),
            dict(mode="dynamic", bounds="motion"),
            dict(mode="cinematic", pull_back=dict(end_ratio=0.9)),
            dict(mode="dynamic", smoothing=dict(position_seconds=-1)),
        ]:
            with self.assertRaises(ValidationError):
                clip(CAR, CAR, camera=dict(framing=framing))
