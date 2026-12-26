"""End-to-end draft editing against the bundled models, without file writes."""

import unittest
from dataclasses import replace
from pathlib import Path

from bricklib_application.app import BricklibApplication
from bricklib_application.manual_editor.commands import edit, evaluate
from bricklib_application.manual_editor.pairs import pair_choices
from bricklib_application.manual_editor.render import marker
from bricklib_application.manual_editor.runtime import Cursor, StepRules, ports
from bricklib_application.manual_editor.suggestions import rank, substitution
from bricklib_core.ids.asset_library import BrickConnectionName
from bricklib_manuals.dsl.source import ManualSource
from bricklib_manuals.plan.errors import ManualPlanExecutionError
from bricklib_workspace.manual.plan.actions import ContinueAllEnactmentsAction
from bricklib_workspace.project.model.policies import (
    DistanceLiteralPolicy,
    ProjectPolicies,
)
from bricklib_workspace.project.project_loader import ProjectLoader

BLOCK = "example.brick-01-default"
PIN = "example.brick-02-default"
TOP = "example.brick-03-two-color"


class ManualEditorTest(unittest.TestCase):
    """Build the example through the same candidate commands Studio sends."""

    @classmethod
    def setUpClass(cls):
        root = Path("examples/basic/project").resolve()
        cls.app = BricklibApplication(root, ProjectLoader().load_project(str(root)))

    def setUp(self):
        self.payload = dict(updated_content="id = $$demo\n")
        self.set_id = None

    def apply(self, kind, **kwargs):
        action = dict(type=kind, **kwargs)
        r = edit(self.app, dict(self.payload, action=action), self.set_id)
        self.payload = dict(updated_content=r["updated_content"], index=r["index"])
        self.ctx = r
        return r

    def end(self):
        self.payload.update(index=self.ctx["index"] + 1, insert=True)

    def start(self):
        self.apply("new", step="frame", asset=BLOCK, name="body", brick_name="left")
        return self.ctx["bricks"][0]["id"]

    def connect(self, base, port, asset, moving_port, **kwargs):
        self.apply(
            "connect",
            base=base,
            port=port,
            asset=asset,
            moving_port=moving_port,
            **kwargs,
        )
        return self.ctx["bricks"][0]["id"]

    def test_continue_all_follows_edits_to_earlier_steps(self):
        block = self.start()
        self.connect(block, "right", PIN, "bottom", enact=True)
        self.assertIsNone(self.ctx["pending"][0]["ref"])
        self.assertFalse(self.ctx["can_continue_all"])
        with self.assertRaisesRegex(ValueError, "following step"):
            self.apply("continue-all")
        with self.assertRaisesRegex(ValueError, "separate steps"):
            self.connect(block, "left", PIN, "bottom")
        self.end()
        with self.assertRaisesRegex(ValueError, "separate step"):
            self.connect(block, "left", PIN, "bottom", step="skip")
        self.apply("continue-all", step="finish")
        self.assertFalse(self.ctx["pending"])
        self.payload.update(index=0)
        self.connect(block, "left", PIN, "bottom", enact=True, name="second")
        self.assertEqual(len(self.ctx["pending"]), 2)
        self.assertEqual(
            self.payload["updated_content"].count("continue_all_enactments()"), 1
        )
        self.payload.update(index=1)
        final = evaluate(self.app, self.payload, None)
        self.assertFalse(final.state.active_connection_enactments)
        self.assertEqual(len(final.state.connections), 2)
        self.assertTrue(final.rules.continuation)
        with self.assertRaisesRegex(ValueError, "separate step"):
            self.connect(block, "top", PIN, "bottom")
        self.payload.update(index=1, insert=True)
        with self.assertRaisesRegex(ValueError, "inherited"):
            self.apply("tag", step="skip", name="skip_tag")

    def test_rotate_and_repeat_after_last_individual_continuation(self):
        block = self.start()
        self.connect(block, "left", PIN, "bottom", enact=True, name="first")
        self.connect(block, "right", PIN, "bottom", enact=True, name="second")
        group = self.ctx["groups"][0]["id"]
        first, second = self.ctx["pending"]
        self.end()
        self.apply("continue", step="finish", motion=first["id"])
        self.assertFalse(self.ctx["can_rotate_or_repeat"])
        for kind in ("rotate", "repeat"):
            with self.assertRaisesRegex(ValueError, "Finish all enactments"):
                self.apply(kind, group=group, count=1, angle=90)
        self.apply("continue", motion=second["id"])
        self.assertTrue(self.ctx["can_rotate_or_repeat"])
        self.apply("rotate", group=group, angle=90)
        self.apply("repeat", group=group, count=1)
        self.assertEqual(self.ctx["steps"], ["frame", "finish"])
        self.assertIsNone(self.ctx["sequencing_error"])
        state = evaluate(self.app, self.payload, None).state
        original, copy = state.subassemblies
        self.assertEqual(
            [b.transform for b in state.get_objects(original)],
            [b.transform for b in state.get_objects(copy)],
        )
        with self.assertRaisesRegex(ValueError, "separate step"):
            self.apply("allocate", asset=BLOCK)

    def test_continued_motion_with_remaining_stages_stays_locked(self):
        rules = StepRules(["pin"])
        rules.observe(ContinueAllEnactmentsAction(), ["pin"])
        self.assertFalse(rules.due)
        self.assertFalse(rules.can_rotate_or_repeat)
        following = StepRules(["pin"])
        following.observe(ContinueAllEnactmentsAction(), [])
        self.assertTrue(following.can_rotate_or_repeat)

    def test_named_motion_is_resolved_during_review(self):
        block = self.start()
        with self.assertRaisesRegex(ManualPlanExecutionError, "missing-motion"):
            self.connect(
                block, "right", PIN, "bottom", enact=True, motion="missing-motion"
            )

    def test_manual_sequence_errors_allow_draft_previews(self):
        block = self.start()
        self.connect(block, "right", PIN, "bottom")
        with self.assertRaisesRegex(ValueError, "separate steps"):
            self.connect(block, "left", PIN, "bottom", enact=True)
        self.end()
        with self.assertRaisesRegex(ManualPlanExecutionError, "No active"):
            Cursor(
                self.app,
                dict(updated_content="id = $$demo\nstep { continue_all_enactments() }"),
                None,
            )
        start = self.payload["updated_content"]
        source = (
            start
            + """
pending = step {
    pin = allocate($$brick-02-default)
    enact(frame.left@left, pin@bottom)
    block = allocate($$brick-01-default)
    other = new_subassembly(block)
    another = allocate($$brick-02-default)
    enact(block@right, another@bottom)
}
"""
        )
        cursor = Cursor(self.app, dict(updated_content=source), None)
        self.assertEqual(len(cursor.state.active_connection_enactments), 2)
        with self.assertRaisesRegex(ManualPlanExecutionError, "single subassembly"):
            Cursor(
                self.app,
                dict(updated_content=source + "step { continue_all_enactments() }"),
                None,
            )

    def test_build_three_block_line(self):
        first = self.start()
        pin = self.connect(first, "right", PIN, "bottom", enact=True, name="pin_motion")
        self.assertEqual(len(self.ctx["steps"]), 1)
        self.assertTrue(self.ctx["groups"][0]["locked"])
        self.assertFalse(self.ctx["bricks"][0]["ports"])
        self.end()
        self.apply("continue", step="finish", motion=self.ctx["pending"][0]["id"])
        self.end()
        middle = self.connect(pin, "top", BLOCK, "left", step="line", rotation=4)
        pin2 = self.connect(middle, "right", PIN, "bottom")
        self.connect(pin2, "top", BLOCK, "left", rotation=4)
        self.end()
        pin3 = self.connect(middle, "top", PIN, "bottom", step="top_pin")
        self.end()
        self.connect(
            pin3,
            "top",
            TOP,
            "bottom",
            step="cap",
            rotation=1,
            enact=True,
            name="cap_motion",
        )
        self.end()
        self.apply("continue", step="finished", motion=self.ctx["pending"][0]["id"])
        self.apply("exhausted")
        self.end()
        self.apply(
            "repeat", step="copies_step", group=self.ctx["groups"][0]["id"], count=2
        )
        reopened = edit(
            self.app, dict(updated_content=self.payload["updated_content"]), None
        )
        self.assertEqual(len(reopened["steps"]), 7)
        self.assertEqual(len(reopened["bricks"]), 21)
        self.assertTrue(all(b["ref"] for b in reopened["bricks"]))
        self.assertEqual(len(reopened["groups"]), 3)

    def test_zero_pivots_with_variables_only(self):
        policies = ProjectPolicies(DistanceLiteralPolicy.VARIABLES_ONLY)
        self.app = BricklibApplication(
            self.app.project_dir, replace(self.app.registry, policies=policies)
        )
        self.apply("new", step="frame", asset=BLOCK, angle=45)
        self.end()
        self.apply(
            "rotate",
            step="turn",
            group=self.ctx["groups"][0]["id"],
            angle=90,
            pivot=[0, -0.0, 0],
        )
        self.assertEqual(
            self.payload["updated_content"].count('point("0", "0", "0")'), 2
        )

    def test_mixed_pivot_preserves_nonzero_units(self):
        self.apply("new", step="frame", asset=BLOCK, angle=45, pivot=[-2, 0, 3])
        self.assertIn('point("-2 mm", "0", "3 mm")', self.payload["updated_content"])

    def test_merge_and_rotate(self):
        base = self.start()
        self.end()
        self.apply("new", asset=PIN, step="moving")
        other = self.ctx["bricks"][0]
        self.end()
        self.apply(
            "connect",
            step="merge",
            moving=other["id"],
            base=base,
            port="top",
            moving_port="bottom",
        )
        self.assertEqual(len(self.ctx["groups"]), 1)
        self.end()
        self.apply("rotate", step="turn", group=self.ctx["groups"][0]["id"], angle=90)
        c = evaluate(self.app, self.payload, None)
        brick = c.by_id[base]
        arrow = marker(
            brick, c.state.brick_instance_transforms[brick.id], "right", True
        )
        self.assertAlmostEqual(arrow.outward[1], 1)
        self.assertAlmostEqual(arrow.origin[0], 0)

    def test_suggested_port_uses_latest_moving_geometry_at_cursor(self):
        base = self.start()

        def pin():
            request = dict(self.payload, choices=True, base=base, port="right")
            items = edit(self.app, request, None)["items"]
            return next(item for item in items if item["id"] == PIN)

        self.assertNotIn("suggested_port", pin())
        first = self.connect(base, "left", PIN, "bottom")
        self.connect(first, "top", BLOCK, "right")
        self.assertEqual(pin()["suggested_port"], "bottom")
        self.end()
        self.connect(base, "top", PIN, "top", step="another")
        self.assertEqual(pin()["suggested_port"], "top")

        cursor = evaluate(self.app, self.payload, None)
        variant = dict(pin(), id="example.other-material", parts={"*": "blue"})
        del variant["suggested_port"]
        # The older bottom port must not replace an incompatible latest port.
        filtered = dict(
            variant, ports=[p for p in variant["ports"] if p["name"] == "bottom"]
        )
        rank(cursor, cursor.by_id[base], [variant, filtered])
        self.assertEqual(variant["suggested_port"], "top")
        self.assertNotIn("suggested_port", filtered)

        self.payload.update(index=1, insert=True)
        self.assertEqual(pin()["suggested_port"], "bottom")

    def test_prefix_and_inventory(self):
        self.set_id = "set-001"
        base = self.start()
        self.assertIn("allocate($block)", self.payload["updated_content"])
        self.connect(base, "top", PIN, "bottom")
        result = edit(
            self.app,
            dict(self.payload, choices=True, base=base, port="right"),
            self.set_id,
        )
        self.assertEqual([i["id"] for i in result["items"]], [PIN])
        self.assertEqual(result["items"][0]["remaining"], 3)
        self.assertIn("Last used", result["items"][0]["reason"])
        self.end()
        with self.assertRaisesRegex(ValueError, "No more"):
            self.apply(
                "repeat", step="many", group=self.ctx["groups"][0]["id"], count=4
            )
        self.assertEqual(len(edit(self.app, self.payload, self.set_id)["bricks"]), 2)

    def test_ignore_set_quantities_and_report_whole_draft(self):
        self.set_id = "set-001"
        base = self.start()
        self.connect(base, "top", PIN, "bottom")
        self.end()
        self.payload["ignore_set_quantities"] = True
        self.apply("repeat", step="many", group=self.ctx["groups"][0]["id"], count=4)

        def request(**options):
            return edit(self.app, dict(self.payload, **options), self.set_id)

        usage = request(usage=True, index=0, insert=True)["usage"]
        self.assertEqual(
            [(r["id"], r["uses"], r["count"]) for r in usage],
            [(BLOCK, 5, 4), (PIN, 5, 4), (TOP, 0, 2)],
        )
        self.assertEqual([i["id"] for i in request(choices=True)["items"]], [TOP])
        choices = dict(
            choices=True, base=base, port="right", ignore_set_quantities=True
        )
        items = request(**choices)["items"]
        self.assertEqual([(i["id"], i["remaining"]) for i in items], [(PIN, -1)])
        self.assertEqual(
            request(**dict(choices, ignore_set_quantities=False))["items"], []
        )
        with self.assertRaisesRegex(ValueError, "No more"):
            self.connect(base, "right", PIN, "bottom")
        self.payload["ignore_set_quantities"] = True
        self.connect(base, "right", PIN, "bottom")
        self.assertEqual(request(usage=True)["usage"][1]["uses"], 6)
        self.apply("tag", name="still_editable")

    def test_exhausted_set_brick_and_earlier_step(self):
        self.set_id = "set-001"
        self.start()
        self.end()
        self.apply("repeat", step="more", group=self.ctx["groups"][0]["id"], count=3)
        self.payload["ignore_set_quantities"] = True
        result = edit(self.app, dict(self.payload, choices=True), self.set_id)
        block = next(i for i in result["items"] if i["id"] == BLOCK)
        self.assertEqual(block["remaining"], 0)
        self.payload["index"] = 0
        self.payload["ignore_set_quantities"] = "false"
        with self.assertRaisesRegex(ValueError, "No more"):
            self.apply("allocate", asset=BLOCK)
        self.payload["ignore_set_quantities"] = True
        self.apply("allocate", asset=BLOCK)
        usage = edit(self.app, dict(self.payload, usage=True), self.set_id)["usage"]
        self.assertEqual(usage[0]["uses"], 5)

    def test_rename_and_remove(self):
        self.payload["updated_content"] += "step {}\n"
        base = self.start()
        self.connect(base, "right", PIN, "bottom")
        self.apply("rename", name="building")
        self.assertIn("building = step", self.payload["updated_content"])
        self.assertIn("new_subassembly(left)", self.payload["updated_content"])
        self.apply("remove", statement=3)
        self.assertNotIn("brick-02", self.payload["updated_content"])
        self.assertEqual(len(self.ctx["bricks"]), 1)

    def test_combined_step_preserves_layout_and_names(self):
        self.payload["updated_content"] += (
            "frame = step {\r\n  tag('start') # keep\r\n}\r\n"
        )
        base = self.start()
        self.connect(base, "right", PIN, "bottom", brick_name="pin")
        source = self.payload["updated_content"]
        self.assertIn("  tag('start') # keep\r\n  left = allocate(", source)
        self.assertIn(
            "  pin = allocate($$brick-02-default)\r\n  connect(left@right, pin@bottom,",
            source,
        )
        self.assertNotIn("_parts", source)
        self.assertEqual(self.ctx["bricks"][0]["ref"], "pin")
        with self.assertRaisesRegex(ValueError, "already in use"):
            self.apply("new", asset=BLOCK, name="same", brick_name="same")

    def test_legacy_parts_step_is_preserved(self):
        original = (
            "id = $$demo\nframe_parts = step { left = allocate($$brick-01-default) }\n"
            "frame = step { body = new_subassembly(frame_parts.left) }\n"
        )
        self.payload["updated_content"] = original
        base = edit(self.app, self.payload, None)["bricks"][0]["id"]
        self.connect(base, "right", PIN, "bottom")
        self.assertTrue(
            self.payload["updated_content"].startswith(original.split("frame =")[0])
        )
        self.assertEqual(self.ctx["index"], 1)
        self.apply("remove", statement=2)
        self.assertNotIn("brick-02", self.payload["updated_content"])
        self.apply("remove", statement=0)
        self.assertNotIn("brick-01", self.payload["updated_content"])

    def test_source_spans(self):
        text = (
            "# header\r\nid = $$demo\r\ns = step { x = connect(\r\n"
            " a@right, b@bottom, discrete_rotation(2), # keep\r\n"
            "); tag('x') }\r\nt = step { z=s.x }"
        )
        src = ManualSource(text)
        result = src.change(
            0, dict(type="adjust", statement=0, values=["right", "bottom", "3"])
        )
        self.assertEqual(result, text.replace("(2)", "(3)"))
        self.assertEqual(
            src.rename(0, "part", "x"),
            text.replace("x =", "part =").replace("s.x", "s.part"),
        )

    def test_material_relationship(self):
        self.assertEqual(
            substitution(
                {"1": "red", "2": "blue"},
                {"1": "white", "2": "blue"},
                {"a": "red", "b": "black"},
            ),
            {"a": "white", "b": "black"},
        )

    def test_reject_downstream_failure(self):
        base = self.start()
        self.end()
        self.connect(base, "top", PIN, "bottom", step="pin")
        self.payload.update(index=0)
        with self.assertRaises(ManualPlanExecutionError):
            self.connect(base, "top", PIN, "bottom")

    def prepare_join(self):
        left = self.start()
        bridge = self.connect(left, "right", PIN, "bottom")
        right = self.connect(bridge, "top", BLOCK, "left", rotation=4)
        self.end()
        self.apply(
            "repeat", step="copies_step", group=self.ctx["groups"][0]["id"], count=1
        )
        a, b = [i["id"] for i in self.ctx["bricks"][:3] if "top" in i["ports"]]
        self.end()
        p = self.connect(a, "bottom", PIN, "top", step="pins")
        q = self.connect(b, "bottom", PIN, "top")
        self.end()
        extra = dict(base=right, port="top", moving=q, moving_port="bottom", rotation=4)
        args = dict(
            step="join",
            base=left,
            port="top",
            moving=p,
            moving_port="bottom",
            extra=[extra],
            enact=True,
        )

        return args

    def test_ambiguous_pairs(self):
        args = self.prepare_join()
        secondary = args.pop("extra")[0]
        original = Cursor(self.app, self.payload, None)
        self.apply("connect", rotation=4, **args)
        preview = evaluate(self.app, self.payload, None)

        # Two coincident ports compete for one moving endpoint.
        brick = original.by_id[secondary["base"]]
        twin = replace(ports(brick)["top"], name=BrickConnectionName("twin"))
        spec = replace(brick.spec, connections=(*brick.spec.connections, twin))
        original.by_id[brick.id.value] = original.state.brick_instances[brick.id] = (
            replace(brick, spec=spec)
        )
        result = pair_choices(original, preview, dict(args, type="connect"))
        self.assertEqual({p["port"] for p in result["pairs"]}, {"top", "twin"})
        self.assertTrue(all(p["ambiguous"] for p in result["pairs"]))

    def test_grouped_enactment_on_copy(self):
        args = self.prepare_join()
        extra = args["extra"][0]
        left, right = args["base"], extra["base"]

        def find(rotation, enact, extras):
            proposal = dict(
                args, type="connect", rotation=rotation, enact=enact, extra=extras
            )
            request = dict(self.payload, action=proposal, pair_choices=True)
            return edit(self.app, request, None)["pairs"]

        self.assertEqual(find(0, False, []), [])
        discovered = find(4, False, [])
        self.assertEqual(discovered, [dict(extra, rotations=8, ambiguous=False)])
        self.assertEqual(find(4, True, []), discovered)
        self.assertEqual(find(4, True, discovered), [])
        args["extra"] = discovered
        with self.assertRaises(ManualPlanExecutionError):
            self.apply("connect", rotation=0, **args)
        self.apply("connect", rotation=4, **args)
        self.assertEqual(len(self.ctx["pending"]), 1)
        self.end()
        self.apply("continue-all", step="done")
        self.assertEqual(len(self.ctx["groups"]), 1)
        self.assertFalse(self.ctx["pending"])
        self.assertTrue(
            all(
                "top" not in b["ports"]
                for b in self.ctx["bricks"]
                if b["id"] in (left, right)
            )
        )
