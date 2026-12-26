"""Reconstruct a writable cursor without executing the rest of the draft."""

from __future__ import annotations

from collections import Counter

from bricklib_assembly.geometry_processor import resolve_compatible_primitive
from bricklib_assets.asset_library.materialization import SingleMaterial
from bricklib_core.ids.assembly import BrickInstanceId
from bricklib_core.ids.project import BrickSetId, ManualStyleId
from bricklib_core.models.asset_reference import materialized_brick_reference_name
from bricklib_manuals.dsl.source import ManualSource, unique
from bricklib_manuals.interpreter import values as v
from bricklib_workspace.converters.asset_library_to_assembly import (
    ProjectBrickInstantiator,
)
from bricklib_workspace.manual.interpreter.brick_references import (
    ManualBrickReferenceMode,
)
from bricklib_workspace.manual.plan import actions
from bricklib_workspace.manual.plan.runner import ManualPlanAssembler
from bricklib_workspace.manual.processor import ManualPlanProcessor
from bricklib_workspace.project.asset_resolver import ProjectAssetResolver


def bindings(scope, document, current):
    """Find expressions for live handles, including sequences and copies."""
    refs = {}

    def bind(path, value):
        if isinstance(value, v.BrickValue):
            refs[value.brick.brick_instance_id] = path
        elif isinstance(value, v.BrickSequenceValue):
            for i, brick in enumerate(value.bricks):
                refs[brick.brick_instance_id] = f"{path}[{i}]"
        elif isinstance(value, v.SubassemblyValue):
            refs[value.subassembly.subassembly_id] = path
            for key, child in scope.subassembly_variables.get(
                value.subassembly, {}
            ).items():
                if isinstance(child, (v.BrickValue, v.BrickSequenceValue)):
                    bind(f"{path}.{key}", child)
        elif isinstance(value, v.SubassemblySequenceValue):
            for i, group in enumerate(value.subassemblies):
                bind(f"{path}[{i}]", v.SubassemblyValue(group))
        elif isinstance(value, (v.EnactmentValue, v.MultiEnactmentValue)):
            refs[value.enactment.enactment_id] = path
            if isinstance(value, v.MultiEnactmentValue):
                for i, item in enumerate(value.items):
                    bind(f"{path}.items[{i}]", item)
                refs[value.enactment.enactment_id] = path
            if isinstance(value, v.EnactmentValue):
                refs.setdefault(value.moving.brick.brick_instance_id, path + ".moving")
        elif isinstance(value, v.MultiConnectionValue):
            for i, item in enumerate(value.items):
                bind(f"{path}.items[{i}]", item)
        elif isinstance(value, v.ConnectionValue):
            refs.setdefault(value.moving.brick.brick_instance_id, path + ".moving")

    local = scope.completed_steps[-1].variables if current else {}
    for i, step in enumerate(scope.completed_steps):
        name = document.steps[i].name
        prefix = name if name and name not in local else f".steps[{i}]"
        for key, value in step.variables.items():
            bind(
                key
                if current and i == len(scope.completed_steps) - 1
                else prefix + "." + key,
                value,
            )
    for name, value in scope.global_scope.snapshot().items():
        if name not in local:
            bind(name, value)
    return refs


def ports(instance):
    return {c.name.name: c for c in instance.spec.connections}


def match(base, port, moving, other):
    """Use exactly the placement processor's participant precedence."""
    return resolve_compatible_primitive(
        moving, ports(moving)[other], base, ports(base)[port]
    )


class StepRules:
    """Studio sequencing for one step. Handwritten BAMS may interleave motions."""

    def __init__(self, inherited):
        self.due = set(inherited)
        self.continuation = bool(self.due)
        self.continuation_complete = False
        self.mode = None
        self.error = None

    @property
    def can_rotate_or_repeat(self):
        return not self.continuation or self.continuation_complete

    def observe(self, action, active):
        """Check ordering against the live state immediately after each action."""
        if isinstance(
            action,
            (actions.ContinueAllEnactmentsAction, actions.ContinueEnactmentAction),
        ):
            if not self.continuation:
                self.error = "End the step before continuing its enactments."
                return
            if isinstance(action, actions.ContinueAllEnactmentsAction):
                self.due.clear()
            else:
                self.due.discard(action.enactment.enactment_id)
            # A motion can be continued this step and still need another stage.
            self.continuation_complete = not active
        elif isinstance(action, actions.AssertExhaustedAction):
            return
        elif isinstance(
            action, (actions.RotateSubassemblyAction, actions.RepeatSubassemblyAction)
        ):
            if not self.can_rotate_or_repeat:
                self.error = "Finish all enactments before rotating or repeating."
        elif self.continuation:
            self.error = "Use a separate step to continue pending enactments."
        elif isinstance(
            action,
            (actions.EnactConnectionAction, actions.MultiEnactConnectionAction),
        ):
            self.connection("enact")
        elif isinstance(
            action, (actions.ConnectBricksAction, actions.MultiConnectBricksAction)
        ):
            self.connection("immediate")

    def connection(self, mode):
        if self.mode and self.mode != mode:
            self.error = "Immediate connections and enactments need separate steps."
        self.mode = mode


class Cursor:
    """Immutable after evaluation. All speculative commands replay a different draft."""

    def __init__(self, app, payload, set_id):
        self.app = app
        self.set_id = set_id
        self.source = src = ManualSource(payload["updated_content"])
        self.index = i = payload.get("index", len(src.steps) - 1 if src.steps else 0)
        if not 0 <= i <= len(src.steps):
            raise ValueError("Step no longer exists")
        self.insert = i == len(src.steps) or bool(payload.get("insert"))
        cut = i + int(not self.insert)
        end = src.span(src.steps[cut])[0] if cut < len(src.steps) else len(src.text)
        self.processor = p = ManualPlanProcessor(ProjectBrickInstantiator(app.registry))
        self.state = p.state
        self.refs = {}
        self.history = []
        self.order = []
        self.changed = []

        self.issues = {}
        self.rules = StepRules(())
        self.style = payload.get("manual_style_id")
        if cut:
            doc = (
                src.document
                if end == len(src.text)
                else ManualSource(src.text[:end]).document
            )
            interpreter = app._make_manual_interpreter(
                ManualStyleId(self.style) if self.style else None,
                mode=ManualBrickReferenceMode.SET
                if set_id
                else ManualBrickReferenceMode.GLOBAL,
                current_set_id=BrickSetId(set_id) if set_id else None,
            )
            plan, scope = interpreter.interpret_with_scope(doc)
            self.refs = bindings(scope, doc, not self.insert)
            assembler = ManualPlanAssembler(p)
            for index, step in enumerate(plan.steps):
                self.changed = []
                self.rules = StepRules(self.state.active_connection_enactments)
                assembler.prepare_step(plan, step, after_action=self.observe)
                if self.rules.error:
                    self.issues[index] = self.rules.error
                elif self.rules.due and index < len(src.steps) - 1:
                    self.issues[index] = (
                        "Continue every inherited enactment before ending the step."
                    )
            if self.insert:
                self.rules = StepRules(self.state.active_connection_enactments)
        self.used = Counter(
            materialized_brick_reference_name(b)
            for b in p.materialized_brick_ids.values()
        )
        self.occupied = set()
        self.locked = set()
        connections = list(self.state.connections)
        for motion in self.state.active_connection_enactments.values():
            self.locked.update(motion.moving_brick_instance_ids)
            connections.extend(
                motion.pending_connections or [motion.pending_connection]
            )
        for connection in connections:
            for endpoint in [connection.first, connection.second]:
                self.occupied.add(
                    (endpoint.brick_instance_id, endpoint.connection_name.name)
                )
        self.catalog = inventory(app.registry, set_id)
        self.assets = {a["id"]: a for a in self.catalog}
        self.by_id = {k.value: b for k, b in self.state.brick_instances.items()}

    def observe(self, index, action, emphasis):
        self.rules.observe(action, self.state.active_connection_enactments)
        # Finalization clears the processor's step-local lists.
        self.changed = list(self.processor.new_brick_ids)
        if isinstance(action, actions.StartSubassemblyAction):
            self.order.append(action.brick.brick_instance_id)
        if isinstance(action, actions.RepeatSubassemblyAction):
            for copy in action.repetition.copies:
                self.order.extend(
                    b.brick_instance_id for b in copy.brick_handles.values()
                )

        pairs = (
            action.items
            if isinstance(
                action,
                (actions.MultiConnectBricksAction, actions.MultiEnactConnectionAction),
            )
            else [action]
            if isinstance(
                action, (actions.ConnectBricksAction, actions.EnactConnectionAction)
            )
            else []
        )
        for pair in pairs:
            bid = pair.base.brick.brick_instance_id
            mid = pair.moving.brick.brick_instance_id
            self.order.append(mid)
            info = match(
                self.state.brick_instances[bid],
                pair.base.connection_name.name,
                self.state.brick_instances[mid],
                pair.moving.connection_name.name,
            )
            self.history.append(
                (
                    bid,
                    mid,
                    info.primitive.id.value,
                    info.moving_role.value,
                    pair.moving.connection_name.name,
                )
            )

    def asset(self, brick_id):
        return materialized_brick_reference_name(
            self.processor.materialized_brick_ids[brick_id]
        )

    def instance(self, asset):
        return ProjectBrickInstantiator(self.app.registry).instantiate(
            asset, BrickInstanceId("preview")
        )

    def available(self, brick):
        return [
            name
            for name in ports(brick)
            if (brick.id, name) not in self.occupied and brick.id not in self.locked
        ]

    def context(self):
        src = self.source
        i = self.index
        name = None if self.insert else src.document.steps[i].name
        statements = [] if self.insert else self.source.statements(i)
        groups = [
            dict(
                id=g.value,
                ref=self.refs.get(g),
                locked=bool(group.brick_instance_ids & self.locked),
            )
            for g, group in self.state.subassemblies.items()
            if group.brick_instance_ids
        ]
        bricks = []
        for bid in dict.fromkeys(reversed([*self.state.brick_instances, *self.order])):
            brick = self.state.brick_instances[bid]
            group = self.state.brick_instance_subassemblies.get(bid)
            bricks.append(
                dict(
                    id=bid.value,
                    ref=self.refs.get(bid),
                    asset=self.asset(bid),
                    group=group.value if group else None,
                    ports=self.available(brick),
                )
            )
        pending = [
            dict(
                id=k.value,
                ref=self.refs.get(k),
                group=m.subassembly_id.value,
                remaining=len(m.remaining_steps),
                due=k in self.rules.due,
                moving=self.refs.get(
                    m.moving.brick_instance_id, m.moving.brick_instance_id.value
                ),
            )
            for k, m in self.state.active_connection_enactments.items()
        ]
        return dict(
            set_id=self.set_id,
            index=i,
            insert=self.insert,
            name=name,
            suggestion=unique(f"step_{i + 1}", src.names),
            steps=[s.name or f"Step {j + 1}" for j, s in enumerate(src.document.steps)],
            statements=[
                dict(
                    text=src.fragment(s),
                    label=src.description(s),
                    controls=[
                        (label, src.fragment(token)) for label, token in src.controls(s)
                    ],
                    target=str(s.children[0]) if s.data == "assignment" else None,
                )
                for s in statements
            ],
            bricks=bricks,
            groups=groups,
            pending=pending,
            continuation=self.rules.continuation,
            can_rotate_or_repeat=self.rules.can_rotate_or_repeat,
            connection_mode=self.rules.mode,
            sequencing_error=self.issues.get(i),
            can_continue_all=bool(pending)
            and all(item["due"] for item in pending)
            and len({item["group"] for item in pending}) == 1,
            names=list(sorted(src.names)),
            new=list(
                dict.fromkeys(
                    [k.value for k in self.changed] + [k.value for k in self.locked]
                )
            ),
        )


def inventory(project, set_id):
    resolver = ProjectAssetResolver(project)
    allowed = {}
    if set_id:
        for item in next(s for s in project.sets if s.id.value == set_id).bricks:
            key = resolver.resolve_materialized_brick(
                item.materialized_brick_id
            ).qualified_name
            # A physical type may be stocked under more than one alias.
            syntax, available = allowed.get(key, ("$" + item.alias.value, 0))
            allowed[key] = (syntax, available + item.count)
    result = []
    counts = Counter(
        b.id.value
        for lib in project.asset_libraries
        for b in lib.library.materialized_bricks
    )
    for lib in project.asset_libraries:
        owner = lib.reference.id.value
        for brick in lib.library.materialized_bricks:
            name = brick.id.value
            key = f"{owner}.{name}"
            if set_id and key not in allowed:
                continue
            syntax, count = allowed.get(
                key, ("$$" + (key if counts[name] > 1 else name), None)
            )
            m = brick.materialization
            parts = (
                {"*": m.material_id.value}
                if isinstance(m, SingleMaterial)
                else {p.part_id: p.material_id.value for p in m.materialized_parts}
            )
            result.append(
                dict(
                    id=key,
                    syntax=syntax,
                    count=count,
                    geometry=owner + "." + brick.geometry_id.value,
                    parts=parts,
                    tags=list(brick.tags),
                    library=owner,
                    asset=name,
                )
            )
    if set_id:
        order = {key: i for i, key in enumerate(allowed)}
        result.sort(key=lambda entry: order[entry["id"]])
    return result
