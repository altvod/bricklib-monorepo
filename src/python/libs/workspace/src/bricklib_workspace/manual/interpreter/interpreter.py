from __future__ import annotations

import dataclasses
import decimal
import enum

from bricklib_assembly.connection_rotation import (
    ConnectionRotation,
    ContinuousConnectionRotation,
    DiscreteConnectionRotation,
)
from bricklib_core.formula.formula import Formula
from bricklib_core.geometry.preprocessing.transformation import (
    TransformationPreprocessor,
)
from bricklib_core.geometry.primitives.axis import Axis
from bricklib_core.geometry.primitives.point import Point
from bricklib_core.geometry.primitives.transformation import (
    RotationStep,
    Transformation,
    TransformationStep,
    TranslationStep,
)
from bricklib_core.geometry.primitives.vector import DirectionVector, DistanceVector
from bricklib_core.ids.assembly import (
    AssemblyEnactmentId,
    BrickInstanceId,
    SubassemblyId,
)
from bricklib_core.ids.asset_library import BrickConnectionName, ConnectionEnactmentName
from bricklib_core.models.asset_reference import MaterializedBrickAssetReference
from bricklib_expressions.evaluation.formula_evaluator import FormulaEvaluator
from bricklib_expressions.evaluation.quantity import EvaluatedNumber, Unit
from bricklib_expressions.evaluation.quantity_resolver import QuantityResolver
from bricklib_manuals.dsl.ast import (
    ArrayLiteralExpression,
    AssignmentStatement,
    AttributeExpression,
    ConcatExpression,
    Expression,
    ExpressionStatement,
    FormulaLiteralExpression,
    FunctionArgument,
    FunctionCallExpression,
    GlobalAssignment,
    IndexExpression,
    IntegerLiteralExpression,
    KeywordArgument,
    ManualDslDocument,
    MethodCallExpression,
    MultiConnectionBlockExpression,
    PortReferenceExpression,
    PositionalArgument,
    ReferenceExpression,
    SpecialReferenceExpression,
    Statement,
    StepBlock,
    StringLiteralExpression,
    SubassemblyBindingsStatement,
    VariableReferenceExpression,
)
from bricklib_manuals.dsl.metadata import executable_manual_document
from bricklib_manuals.handles import (
    BrickHandle,
    EnactmentHandle,
    PortReference,
    SubassemblyCopyPlan,
    SubassemblyHandle,
    SubassemblyRepetitionHandle,
)
from bricklib_manuals.id_generation import (
    CounterManualHandleGenerator,
    ManualHandleGenerator,
)
from bricklib_manuals.interpreter.errors import (
    InvalidManualDslCallError,
    InvalidManualDslValueError,
    ManualDslInterpretationError,
    UnknownManualDslFunctionError,
    UnknownManualDslVariableError,
)
from bricklib_manuals.interpreter.scope import ManualDslScope
from bricklib_manuals.interpreter.values import (
    AssetReferenceValue,
    BrickIteratorValue,
    BrickSequenceValue,
    BrickValue,
    CollectorValue,
    ConnectionIteratorValue,
    ConnectionRotationValue,
    ConnectionSequenceValue,
    ConnectionValue,
    EnactmentIteratorValue,
    EnactmentSequenceValue,
    EnactmentValue,
    FormulaValue,
    GeometryValue,
    IntegerValue,
    ManualDslValue,
    MultiConnectionValue,
    MultiEnactmentValue,
    NoValue,
    PortIteratorValue,
    PortSequenceValue,
    PortValue,
    RotationIteratorValue,
    RotationSequenceValue,
    StepIteratorValue,
    StepSequenceValue,
    StepValue,
    StringValue,
    SubassemblyIteratorValue,
    SubassemblySequenceValue,
    SubassemblyValue,
    TransformationValue,
)
from bricklib_manuals.plan.output import (
    BufferManualStepOutputSpec,
    ComplexManualStepOutputSpec,
    ManualStepOutputSpec,
    NoManualStepOutputSpec,
    SubassemblyManualStepOutputSpec,
    SubassemblyRepetitionManualStepOutputSpec,
)
from bricklib_manuals.plan.settings import ManualPlanSettings
from bricklib_manuals.requests import ConnectionItemRequest
from bricklib_manuals.tags import normalize_step_tags
from bricklib_workspace.manual.interpreter.brick_references import (
    ManualBrickReferenceResolver,
)
from bricklib_workspace.manual.plan.actions import (
    AllocateBrickAction,
    AllocateBricksAction,
    AssertExhaustedAction,
    ConnectBricksAction,
    ContinueAllEnactmentsAction,
    ContinueEnactmentAction,
    EnactConnectionAction,
    ManualStepAction,
    MultiConnectBricksAction,
    MultiEnactConnectionAction,
    RepeatSubassemblyAction,
    RotateSubassemblyAction,
    StartSubassemblyAction,
)
from bricklib_workspace.manual.plan.model import ManualPlan, ManualPlanStep
from bricklib_workspace.project.formula_policy import manual_policy_diagnostics
from bricklib_workspace.project.model.policies import ProjectPolicies


class _EvaluationContext(enum.Enum):
    """
    Semantic context controlling which BAMS calls may produce effects.
    """

    GLOBAL = "global"
    STEP = "step"
    SUBASSEMBLY_BINDING = "subassembly binding"
    MULTI_CONNECT = "multi_connect"
    MULTI_ENACT = "multi_enact"


class _CollectorItemKind(enum.Enum):
    """
    Item kinds supported by BAMS collectors.
    """

    BRICK = "brick"
    PORT = "port"
    CONNECTION = "connection"
    ENACTMENT = "enactment"
    SUBASSEMBLY = "subassembly"
    STEP = "step"
    ROTATION = "rotation"


@dataclasses.dataclass
class ManualDslInterpreter:
    """
    Interprets manual DSL syntax nodes into processor-facing manual plans.
    """

    handle_generator: ManualHandleGenerator = dataclasses.field(
        default_factory=CounterManualHandleGenerator
    )
    formula_evaluator: FormulaEvaluator = dataclasses.field(
        default_factory=FormulaEvaluator
    )
    quantity_resolver: QuantityResolver = dataclasses.field(
        default_factory=QuantityResolver
    )
    brick_reference_resolver: ManualBrickReferenceResolver = dataclasses.field(
        default_factory=ManualBrickReferenceResolver
    )
    settings: ManualPlanSettings = dataclasses.field(default_factory=ManualPlanSettings)

    policies: ProjectPolicies = ProjectPolicies()

    def interpret(self, document: ManualDslDocument) -> ManualPlan:
        """
        Interpret a manual DSL document into a manual plan.
        """
        return self.interpret_with_scope(document)[0]

    def interpret_with_scope(self, document: ManualDslDocument):
        """Return the execution plan and resolved bindings at the end of a prefix."""
        for diagnostic in manual_policy_diagnostics(document, self.policies):
            raise ManualDslInterpretationError(diagnostic.message)
        document = executable_manual_document(document)
        state = _InterpretationState(
            handle_generator=self.handle_generator,
            formula_evaluator=self.formula_evaluator,
            quantity_resolver=self.quantity_resolver,
        )
        steps: list[ManualPlanStep] = []
        for item in document.items:
            if isinstance(item, StepBlock):
                steps.append(self._interpret_step(item, len(steps) + 1, state))
            elif isinstance(item, GlobalAssignment):
                self._interpret_global_assignment(item, state)
            else:
                raise ManualDslInterpretationError(
                    f"Unsupported manual DSL document item {type(item).__name__}"
                )
        return ManualPlan(steps=steps, settings=self.settings), state

    def _interpret_global_assignment(
        self,
        assignment: GlobalAssignment,
        state: _InterpretationState,
    ) -> None:
        if state.global_scope.contains(assignment.target):
            raise ManualDslInterpretationError(
                f"Duplicate global manual DSL variable {assignment.target!r}"
            )

        frame = _StepFrame(name="<global>")
        state.global_scope.set(
            assignment.target,
            self._evaluate_expression(
                assignment.value,
                frame,
                state,
                context=_EvaluationContext.GLOBAL,
                assignment_target=None,
            ),
        )

    def _interpret_step(
        self,
        step: StepBlock,
        index: int,
        state: _InterpretationState,
    ) -> ManualPlanStep:
        step_name = step.name or f"step-{index}"
        if step_name in state.step_names or state.global_scope.contains(step_name):
            raise ManualDslInterpretationError(
                f"Duplicate manual DSL step name {step_name!r}"
            )

        frame = _StepFrame(name=step_name)
        try:
            for statement in step.statements:
                self._interpret_statement(statement, frame, state)
        except ManualDslInterpretationError:
            raise
        except Exception as exc:
            raise ManualDslInterpretationError(
                f"Could not interpret manual DSL step {step_name!r}"
            ) from exc

        state.step_names.add(step_name)
        step_value = StepValue(step_name, _snapshot_scope_values(frame.scope))
        state.completed_steps.append(step_value)
        if step.name is not None:
            state.global_scope.set(step.name, step_value)

        return ManualPlanStep(
            name=step_name,
            actions=tuple(frame.actions),
            output=frame.output_spec(self.settings),
            tags=tuple(frame.tags),
        )

    def _interpret_statement(
        self,
        statement: Statement,
        frame: _StepFrame,
        state: _InterpretationState,
    ) -> None:
        if isinstance(statement, AssignmentStatement):
            value = self._evaluate_expression(
                statement.value,
                frame,
                state,
                context=_EvaluationContext.STEP,
                assignment_target=statement.target,
            )
            frame.scope.set(statement.target, value)
            return

        if isinstance(statement, ExpressionStatement):
            self._evaluate_expression(
                statement.expression,
                frame,
                state,
                context=_EvaluationContext.STEP,
                assignment_target=None,
            )
            return

        if isinstance(statement, SubassemblyBindingsStatement):
            self._interpret_subassembly_bindings(statement, frame, state)
            return

        raise ManualDslInterpretationError(
            f"Unsupported manual DSL statement type {type(statement).__name__}"
        )

    def _interpret_subassembly_bindings(
        self,
        statement: SubassemblyBindingsStatement,
        frame: _StepFrame,
        state: _InterpretationState,
    ) -> None:
        subassembly = self._as_subassembly_value(
            self._evaluate_expression(
                statement.subject,
                frame,
                state,
                context=_EvaluationContext.STEP,
                assignment_target=None,
            ),
            "subassembly binding block",
        ).subassembly
        if subassembly not in state.subassembly_bricks:
            raise InvalidManualDslValueError(
                "Cannot bind names on a merged subassembly"
            )

        bindings = state.subassembly_variables.setdefault(subassembly, {})
        binding_frame = frame.copy_without_effects()
        for name, value in bindings.items():
            binding_frame.scope.set(name, value)
        for binding in statement.bindings:
            if binding.target in bindings:
                raise InvalidManualDslValueError(
                    f"Duplicate subassembly-local variable {binding.target!r}"
                )
            value = self._evaluate_expression(
                binding.value,
                binding_frame,
                state,
                context=_EvaluationContext.SUBASSEMBLY_BINDING,
                assignment_target=None,
            )
            if (
                isinstance(value, BrickValue)
                and state.brick_subassemblies.get(value.brick) != subassembly
            ):
                raise InvalidManualDslValueError(
                    "Subassembly-local variables must reference bricks in the "
                    "bound subassembly"
                )
            bindings[binding.target] = value
            binding_frame.scope.set(binding.target, value)

    def _evaluate_expression(
        self,
        expression: Expression,
        frame: _StepFrame,
        state: _InterpretationState,
        *,
        context: _EvaluationContext,
        assignment_target: str | None,
    ) -> ManualDslValue:
        if isinstance(expression, VariableReferenceExpression):
            return self._resolve_variable(expression.name, frame, state)

        if isinstance(expression, SpecialReferenceExpression):
            return self._resolve_special_reference(expression.name, state)

        if isinstance(expression, ReferenceExpression):
            return AssetReferenceValue(expression)

        if isinstance(expression, FormulaLiteralExpression):
            return FormulaValue(Formula(expression.source))

        if isinstance(expression, StringLiteralExpression):
            return StringValue(expression.value)

        if isinstance(expression, IntegerLiteralExpression):
            return IntegerValue(expression.value)

        if isinstance(expression, ArrayLiteralExpression):
            return self._evaluate_array_literal(expression, frame, state, context)

        if isinstance(expression, ConcatExpression):
            return self._evaluate_concat(expression, frame, state, context)

        if isinstance(expression, FunctionCallExpression):
            return self._evaluate_function_call(
                expression,
                frame,
                state,
                context=context,
                assignment_target=assignment_target,
            )

        if isinstance(expression, MethodCallExpression):
            return self._evaluate_method_call(
                expression,
                frame,
                state,
                context=context,
            )

        if isinstance(expression, MultiConnectionBlockExpression):
            if context != _EvaluationContext.STEP:
                raise InvalidManualDslCallError(
                    f"multi_{expression.kind} blocks are only allowed in step context"
                )
            return self._evaluate_multi_connection_block(expression, frame, state)

        if isinstance(expression, IndexExpression):
            return self._evaluate_index(expression, frame, state, context)

        if isinstance(expression, AttributeExpression):
            return self._evaluate_attribute(expression, frame, state, context)

        if isinstance(expression, PortReferenceExpression):
            brick = self._as_brick_value(
                self._evaluate_expression(
                    expression.subject,
                    frame,
                    state,
                    context=context,
                    assignment_target=None,
                ),
                "port reference",
            )
            return PortValue(
                PortReference(
                    brick=brick.brick,
                    connection_name=BrickConnectionName(expression.port_name),
                )
            )

        raise ManualDslInterpretationError(
            f"Unsupported manual DSL expression type {type(expression).__name__}"
        )

    def _evaluate_function_call(
        self,
        call: FunctionCallExpression,
        frame: _StepFrame,
        state: _InterpretationState,
        *,
        context: _EvaluationContext,
        assignment_target: str | None,
    ) -> ManualDslValue:
        if call.name == "next":
            return self._evaluate_next(call, frame, state)

        if call.name == "iter":
            positional, keywords = self._evaluate_arguments(call, frame, state, context)
            return self._evaluate_iter(call.name, positional, keywords)

        positional, keywords = self._evaluate_arguments(call, frame, state, context)

        if call.name == "collect":
            self._require_call_context(
                call.name,
                context,
                _EvaluationContext.GLOBAL,
                _EvaluationContext.STEP,
                _EvaluationContext.SUBASSEMBLY_BINDING,
            )
            return self._evaluate_collect(call.name, positional, keywords, state)

        if call.name == "tag":
            self._require_call_context(call.name, context, _EvaluationContext.STEP)
            if assignment_target is not None:
                raise InvalidManualDslCallError("tag cannot be assigned to a variable")
            return self._evaluate_tag(call.name, positional, keywords, frame)

        if call.name == "allocate":
            self._require_call_context(call.name, context, _EvaluationContext.STEP)
            return self._evaluate_allocate(
                call.name,
                positional,
                keywords,
                frame,
                state,
                assignment_target=assignment_target,
            )

        if call.name == "new_subassembly":
            self._require_call_context(call.name, context, _EvaluationContext.STEP)
            return self._evaluate_new_subassembly(
                call.name,
                positional,
                keywords,
                frame,
                state,
                assignment_target=assignment_target,
            )

        if call.name == "connect":
            self._require_call_context(
                call.name,
                context,
                _EvaluationContext.STEP,
                _EvaluationContext.MULTI_CONNECT,
            )
            return self._evaluate_connect(call.name, positional, keywords, frame, state)

        if call.name == "enact":
            self._require_call_context(
                call.name,
                context,
                _EvaluationContext.STEP,
                _EvaluationContext.MULTI_ENACT,
            )
            return self._evaluate_enact_connection(
                call.name,
                positional,
                keywords,
                frame,
                state,
            )

        if call.name == "continue_all_enactments":
            self._require_call_context(call.name, context, _EvaluationContext.STEP)
            self._require_argument_count(call.name, positional, keywords, 0)
            frame.actions.append(ContinueAllEnactmentsAction())
            frame.connection_output = SubassemblyManualStepOutputSpec(None)
            return NoValue()

        if call.name == "continue_enactment":
            self._require_call_context(call.name, context, _EvaluationContext.STEP)
            return self._evaluate_continue_enactment(
                call.name,
                positional,
                keywords,
                frame,
                state,
            )

        if call.name in {"assert_exhausted", "exhausted"}:
            self._require_call_context(call.name, context, _EvaluationContext.STEP)
            return self._evaluate_assert_exhausted(
                call.name,
                positional,
                keywords,
                frame,
            )

        if call.name == "point":
            return self._evaluate_point(call.name, positional, keywords, state)

        if call.name == "direction":
            return self._evaluate_direction(call.name, positional, keywords, state)

        if call.name == "distance":
            return self._evaluate_distance_vector(
                call.name,
                positional,
                keywords,
                state,
            )

        if call.name == "axis":
            return self._evaluate_axis(call.name, positional, keywords)

        if call.name == "rotate":
            if positional and isinstance(positional[0], SubassemblyValue):
                self._require_call_context(
                    call.name,
                    context,
                    _EvaluationContext.STEP,
                )
            return self._evaluate_rotate(call.name, positional, keywords, frame, state)

        if call.name == "translate":
            return self._evaluate_translate(call.name, positional, keywords, state)

        if call.name in {"compose", "transform"}:
            return self._evaluate_compose(call.name, positional, keywords)

        if call.name in {"identity_transform", "identity_transformation"}:
            self._require_argument_count(call.name, positional, keywords, 0)
            return TransformationValue(_identity_transform())

        if call.name == "discrete_rotation":
            return self._evaluate_discrete_rotation(call.name, positional, keywords)

        if call.name == "continuous_rotation":
            return self._evaluate_continuous_rotation(
                call.name,
                positional,
                keywords,
                state,
            )

        if call.name == "repeat":
            self._require_call_context(call.name, context, _EvaluationContext.STEP)
            return self._evaluate_repeat(
                call.name,
                positional,
                keywords,
                frame,
                state,
            )

        raise UnknownManualDslFunctionError(
            f"Unknown manual DSL function {call.name!r}"
        )

    def _evaluate_method_call(
        self,
        call: MethodCallExpression,
        frame: _StepFrame,
        state: _InterpretationState,
        *,
        context: _EvaluationContext,
    ) -> ManualDslValue:
        subject = self._evaluate_expression(
            call.subject,
            frame,
            state,
            context=context,
            assignment_target=None,
        )
        if isinstance(subject, CollectorValue):
            return self._evaluate_collector_method(
                subject,
                call,
                frame,
                state,
                context=context,
            )

        raise InvalidManualDslValueError(
            f"Cannot call method {call.name!r} on {type(subject).__name__}"
        )

    def _evaluate_collector_method(
        self,
        collector: CollectorValue,
        call: MethodCallExpression,
        frame: _StepFrame,
        state: _InterpretationState,
        *,
        context: _EvaluationContext,
    ) -> ManualDslValue:
        self._require_call_context(
            f"collector.{call.name}",
            context,
            _EvaluationContext.GLOBAL,
            _EvaluationContext.STEP,
            _EvaluationContext.SUBASSEMBLY_BINDING,
        )

        if call.name == "collect":
            positional, keywords = self._evaluate_arguments(call, frame, state, context)
            self._append_to_collector(collector, positional, keywords, state)
            return NoValue()

        if call.name == "extract":
            positional, keywords = self._evaluate_arguments(call, frame, state, context)
            self._require_argument_count(call.name, positional, keywords, 0)
            return self._extract_collector(collector, state)

        raise UnknownManualDslFunctionError(
            f"Unknown manual DSL collector method {call.name!r}"
        )

    def _evaluate_collect(
        self,
        function_name: str,
        positional: tuple[ManualDslValue, ...],
        keywords: dict[str, ManualDslValue],
        state: _InterpretationState,
    ) -> CollectorValue:
        self._require_argument_count(function_name, positional, keywords, 1)
        item_kind, items = _collector_items_from_value(positional[0])
        collector = state.generate_collector()
        state.collectors[collector.id] = _CollectorState(item_kind, list(items))
        return collector

    def _append_to_collector(
        self,
        collector: CollectorValue,
        positional: tuple[ManualDslValue, ...],
        keywords: dict[str, ManualDslValue],
        state: _InterpretationState,
    ) -> None:
        self._require_argument_count("collect", positional, keywords, 1)
        collector_state = self._collector_state(collector, state)
        item_kind, items = _collector_items_from_value(positional[0])
        if item_kind != collector_state.item_kind:
            raise InvalidManualDslValueError(
                f"Cannot collect {item_kind.value} values into "
                f"{collector_state.item_kind.value} collector"
            )
        collector_state.items.extend(items)

    def _extract_collector(
        self,
        collector: CollectorValue,
        state: _InterpretationState,
    ) -> ManualDslValue:
        collector_state = self._collector_state(collector, state)
        return _collector_sequence_value(collector_state)

    def _collector_state(
        self,
        collector: CollectorValue,
        state: _InterpretationState,
    ) -> _CollectorState:
        try:
            return state.collectors[collector.id]
        except KeyError:
            raise InvalidManualDslValueError(
                f"Unknown manual DSL collector {collector.id!r}"
            ) from None

    def _require_call_context(
        self,
        function_name: str,
        context: _EvaluationContext,
        *allowed_contexts: _EvaluationContext,
    ) -> None:
        if context not in allowed_contexts:
            allowed = ", ".join(item.value for item in allowed_contexts)
            raise InvalidManualDslCallError(
                f"{function_name} is only allowed in {allowed} context"
            )

    def _evaluate_tag(
        self,
        function_name: str,
        positional: tuple[ManualDslValue, ...],
        keywords: dict[str, ManualDslValue],
        frame: _StepFrame,
    ) -> NoValue:
        self._require_no_keywords(function_name, keywords)
        self._require_argument_count(function_name, positional, keywords, 1)
        value = positional[0]
        if not isinstance(value, StringValue):
            raise InvalidManualDslValueError(
                f"{function_name} expects a string, got {type(value).__name__}"
            )

        tag = normalize_step_tags((value.value,))[0]
        if tag in frame.tags:
            raise InvalidManualDslValueError(f"Duplicate manual step tag {tag!r}")
        frame.tags.append(tag)
        return NoValue()

    def _evaluate_allocate(
        self,
        function_name: str,
        positional: tuple[ManualDslValue, ...],
        keywords: dict[str, ManualDslValue],
        frame: _StepFrame,
        state: _InterpretationState,
        *,
        assignment_target: str | None,
    ) -> ManualDslValue:
        self._require_no_keywords(function_name, keywords)
        if len(positional) not in {1, 2}:
            raise InvalidManualDslCallError(
                "allocate expects materialized brick id and optional count"
            )

        materialized_brick_id = self._as_brick_reference(positional[0], function_name)
        if len(positional) == 1:
            brick = state.handle_generator.generate_brick(
                materialized_brick_id,
                name=assignment_target,
            )
            self._register_allocated_brick(brick, state)
            frame.actions.append(AllocateBrickAction(brick))
            self._set_buffer_output(frame)
            return BrickValue(brick)

        count = self._as_integer(positional[1], function_name)
        bricks = state.handle_generator.generate_bricks(
            materialized_brick_id,
            count=count,
            name=assignment_target,
        )
        for brick in bricks.bricks:
            self._register_allocated_brick(brick, state)
        frame.actions.append(AllocateBricksAction(bricks.bricks))
        self._set_buffer_output(frame)
        return BrickSequenceValue(bricks.bricks)

    def _evaluate_new_subassembly(
        self,
        function_name: str,
        positional: tuple[ManualDslValue, ...],
        keywords: dict[str, ManualDslValue],
        frame: _StepFrame,
        state: _InterpretationState,
        *,
        assignment_target: str | None,
    ) -> SubassemblyValue:
        self._require_no_keywords(function_name, keywords)
        if len(positional) not in {1, 2}:
            raise InvalidManualDslCallError(
                "new_subassembly expects a brick and optional transformation"
            )

        brick = self._as_brick_value(positional[0], function_name)
        transform = (
            _identity_transform()
            if len(positional) == 1
            else self._as_transformation(positional[1], function_name)
        )
        subassembly = state.handle_generator.generate_subassembly(
            name=assignment_target
        )
        self._register_subassembly(subassembly, state)

        frame.actions.append(
            StartSubassemblyAction(
                subassembly=subassembly,
                brick=brick.brick,
                transform=transform,
            )
        )
        state.brick_subassemblies[brick.brick] = subassembly
        state.subassembly_bricks[subassembly] = [brick.brick]
        state.last_brick = brick.brick
        frame.connection_output = SubassemblyManualStepOutputSpec(subassembly)
        return SubassemblyValue(subassembly)

    def _evaluate_connect(
        self,
        function_name: str,
        positional: tuple[ManualDslValue, ...],
        keywords: dict[str, ManualDslValue],
        frame: _StepFrame,
        state: _InterpretationState,
    ) -> ConnectionValue | MultiConnectionValue:
        connection_items, is_grouped = self._connection_values_from_arguments(
            function_name,
            positional,
            keywords,
        )
        if is_grouped:
            return self._evaluate_multi_connect_items(
                connection_items,
                {},
                frame,
                state,
            )

        connection = connection_items[0]
        subassembly = self._subassembly_for_brick(connection.base.brick, state)

        frame.actions.append(
            ConnectBricksAction(
                base=connection.base,
                moving=connection.moving,
                rotation=connection.rotation,
            )
        )
        self._move_brick_or_subassembly_to_subassembly(
            connection.moving.brick,
            subassembly,
            state,
        )
        state.last_brick = connection.moving.brick
        frame.connection_output = SubassemblyManualStepOutputSpec(subassembly)
        return connection

    def _evaluate_enact_connection(
        self,
        function_name: str,
        positional: tuple[ManualDslValue, ...],
        keywords: dict[str, ManualDslValue],
        frame: _StepFrame,
        state: _InterpretationState,
    ) -> EnactmentValue | MultiEnactmentValue:
        connection_items, is_grouped, enactment_name = (
            self._enactment_connections_from_arguments(
                function_name,
                positional,
                keywords,
            )
        )
        if is_grouped:
            enactment_items = tuple(
                EnactmentValue(
                    enactment=EnactmentHandle(AssemblyEnactmentId("__multi_item__")),
                    base=connection.base,
                    moving=connection.moving,
                    rotation=connection.rotation,
                    enactment_name=enactment_name if index == 0 else None,
                )
                for index, connection in enumerate(connection_items)
            )
            return self._evaluate_multi_enact_items(
                enactment_items,
                {},
                frame,
                state,
            )

        connection = connection_items[0]
        subassembly = self._subassembly_for_brick(connection.base.brick, state)
        enactment = state.handle_generator.generate_enactment()

        frame.actions.append(
            EnactConnectionAction(
                enactment=enactment,
                base=connection.base,
                moving=connection.moving,
                rotation=connection.rotation,
                enactment_name=enactment_name,
            )
        )
        self._move_brick_or_subassembly_to_subassembly(
            connection.moving.brick,
            subassembly,
            state,
        )
        state.enactment_subassemblies[enactment] = subassembly
        state.last_brick = connection.moving.brick
        frame.connection_output = SubassemblyManualStepOutputSpec(subassembly)
        return EnactmentValue(
            enactment=enactment,
            base=connection.base,
            moving=connection.moving,
            rotation=connection.rotation,
            enactment_name=enactment_name,
        )

    def _evaluate_continue_enactment(
        self,
        function_name: str,
        positional: tuple[ManualDslValue, ...],
        keywords: dict[str, ManualDslValue],
        frame: _StepFrame,
        state: _InterpretationState,
    ) -> EnactmentValue:
        self._require_no_keywords(function_name, keywords)
        if len(positional) not in {1, 2}:
            raise InvalidManualDslCallError(
                "continue_enactment expects enactment and optional step count"
            )

        enactment = self._as_enactment_value(positional[0], function_name)
        step_count = (
            1
            if len(positional) == 1
            else self._as_integer(
                positional[1],
                function_name,
            )
        )
        try:
            subassembly = state.enactment_subassemblies[enactment.enactment]
        except KeyError:
            raise InvalidManualDslValueError(
                "Cannot continue an enactment not produced by this DSL document"
            ) from None

        frame.actions.append(
            ContinueEnactmentAction(
                enactment=enactment.enactment,
                step_count=step_count,
            )
        )
        frame.connection_output = SubassemblyManualStepOutputSpec(subassembly)
        return enactment

    def _evaluate_array_literal(
        self,
        expression: ArrayLiteralExpression,
        frame: _StepFrame,
        state: _InterpretationState,
        context: _EvaluationContext,
    ) -> ManualDslValue:
        values = tuple(
            self._evaluate_expression(
                item,
                frame,
                state,
                context=context,
                assignment_target=None,
            )
            for item in expression.items
        )
        if all(isinstance(value, BrickValue) for value in values):
            return BrickSequenceValue(
                tuple(value.brick for value in values if isinstance(value, BrickValue))
            )
        if all(isinstance(value, PortValue) for value in values):
            return PortSequenceValue(
                tuple(value.port for value in values if isinstance(value, PortValue))
            )
        if all(isinstance(value, ConnectionValue) for value in values):
            return ConnectionSequenceValue(
                tuple(value for value in values if isinstance(value, ConnectionValue))
            )
        if all(isinstance(value, EnactmentValue) for value in values):
            return EnactmentSequenceValue(
                tuple(value for value in values if isinstance(value, EnactmentValue))
            )
        if all(isinstance(value, SubassemblyValue) for value in values):
            return SubassemblySequenceValue(
                tuple(
                    value.subassembly
                    for value in values
                    if isinstance(value, SubassemblyValue)
                )
            )
        if all(isinstance(value, StepValue) for value in values):
            return StepSequenceValue(
                tuple(value for value in values if isinstance(value, StepValue))
            )
        if all(
            isinstance(value, ConnectionRotationValue | NoValue) for value in values
        ):
            return RotationSequenceValue(
                tuple(
                    value.rotation
                    if isinstance(value, ConnectionRotationValue)
                    else None
                    for value in values
                )
            )

        raise InvalidManualDslValueError("Array literals must contain one value type")

    def _evaluate_concat(
        self,
        expression: ConcatExpression,
        frame: _StepFrame,
        state: _InterpretationState,
        context: _EvaluationContext,
    ) -> ManualDslValue:
        values = tuple(
            self._evaluate_expression(
                term,
                frame,
                state,
                context=context,
                assignment_target=None,
            )
            for term in expression.terms
        )
        result = values[0]
        for value in values[1:]:
            result = _concat_sequence_values(result, value)
        return result

    def _evaluate_multi_connection_block(
        self,
        expression: MultiConnectionBlockExpression,
        frame: _StepFrame,
        state: _InterpretationState,
    ) -> MultiConnectionValue | MultiEnactmentValue:
        expected_call = "connect" if expression.kind == "connect" else "enact"
        reserved_names = {
            "items",
            "base",
            "moving",
            "base_port",
            "moving_port",
            "rotation",
        }
        named_items: dict[str, ConnectionValue | EnactmentValue] = {}
        named_indices: dict[str, int] = {}
        connection_items: list[ConnectionValue] = []
        enactment_items: list[EnactmentValue] = []

        for statement in expression.statements:
            assignment_name: str | None = None
            if isinstance(statement, AssignmentStatement):
                assignment_name = statement.target
                if assignment_name in reserved_names:
                    raise InvalidManualDslCallError(
                        f"multi_{expression.kind} alias {assignment_name!r} "
                        "conflicts with a standard property"
                    )
                if assignment_name in named_items:
                    raise InvalidManualDslCallError(
                        f"Duplicate multi_{expression.kind} alias {assignment_name!r}"
                    )
                value_expression = statement.value
            elif isinstance(statement, ExpressionStatement):
                value_expression = statement.expression
            else:
                raise InvalidManualDslCallError(
                    f"multi_{expression.kind} blocks only allow {expected_call} calls"
                )

            if not (
                isinstance(value_expression, FunctionCallExpression)
                and value_expression.name == expected_call
            ):
                raise InvalidManualDslCallError(
                    f"multi_{expression.kind} blocks only allow {expected_call} calls"
                )

            positional, keywords = self._evaluate_arguments(
                value_expression,
                frame,
                state,
                (
                    _EvaluationContext.MULTI_CONNECT
                    if expression.kind == "connect"
                    else _EvaluationContext.MULTI_ENACT
                ),
            )
            if expression.kind == "connect":
                connection = self._single_connection_value_from_arguments(
                    expected_call,
                    positional,
                    keywords,
                )
                enactment_name = None
            else:
                connection, enactment_name = (
                    self._single_enactment_connection_from_arguments(
                        expected_call,
                        positional,
                        keywords,
                    )
                )
            if expression.kind == "connect":
                value = connection
                connection_items.append(connection)
            else:
                value = EnactmentValue(
                    enactment=EnactmentHandle(AssemblyEnactmentId("__multi_item__")),
                    base=connection.base,
                    moving=connection.moving,
                    rotation=connection.rotation,
                    enactment_name=enactment_name,
                )
                enactment_items.append(value)

            if assignment_name is not None:
                named_items[assignment_name] = value
                named_indices[assignment_name] = (
                    len(connection_items)
                    if expression.kind == "connect"
                    else len(enactment_items)
                ) - 1

        if expression.kind == "connect":
            return self._evaluate_multi_connect_items(
                tuple(connection_items),
                {
                    name: item
                    for name, item in named_items.items()
                    if isinstance(item, ConnectionValue)
                },
                frame,
                state,
            )

        return self._evaluate_multi_enact_items(
            tuple(enactment_items),
            named_indices,
            frame,
            state,
        )

    def _evaluate_multi_connect_items(
        self,
        connection_items: tuple[ConnectionValue, ...],
        named_items: dict[str, ConnectionValue],
        frame: _StepFrame,
        state: _InterpretationState,
    ) -> MultiConnectionValue:
        subassembly = self._prepare_multi_connection_items(
            "connect",
            connection_items,
            state,
        )
        frame.actions.append(
            MultiConnectBricksAction(
                tuple(_connection_item_request(item) for item in connection_items)
            )
        )
        state.last_brick = connection_items[-1].moving.brick
        frame.connection_output = SubassemblyManualStepOutputSpec(subassembly)
        return MultiConnectionValue(
            items=connection_items,
            variables=named_items,
        )

    def _evaluate_multi_enact_items(
        self,
        enactment_items: tuple[EnactmentValue, ...],
        named_indices: dict[str, int],
        frame: _StepFrame,
        state: _InterpretationState,
    ) -> MultiEnactmentValue:
        subassembly = self._prepare_multi_connection_items(
            "enact",
            enactment_items,
            state,
        )
        enactment = state.handle_generator.generate_enactment()
        for item in enactment_items[1:]:
            if item.enactment_name is not None:
                raise InvalidManualDslCallError(
                    "Only the first multi_enact item can select an enactment"
                )
        enactment_items = tuple(
            dataclasses.replace(item, enactment=enactment) for item in enactment_items
        )
        named_enactment_items = {
            name: enactment_items[index] for name, index in named_indices.items()
        }
        frame.actions.append(
            MultiEnactConnectionAction(
                enactment=enactment,
                items=tuple(_connection_item_request(item) for item in enactment_items),
                enactment_name=enactment_items[0].enactment_name,
            )
        )
        state.enactment_subassemblies[enactment] = subassembly
        state.last_brick = enactment_items[-1].moving.brick
        frame.connection_output = SubassemblyManualStepOutputSpec(subassembly)
        return MultiEnactmentValue(
            enactment=enactment,
            items=enactment_items,
            variables=named_enactment_items,
        )

    def _prepare_multi_connection_items(
        self,
        kind: str,
        items: tuple[ConnectionValue, ...] | tuple[EnactmentValue, ...],
        state: _InterpretationState,
    ) -> SubassemblyHandle:
        primary = items[0]
        subassembly = self._subassembly_for_brick(primary.base.brick, state)
        moving_subassembly = self._subassembly_for_brick(primary.moving.brick, state)
        for item in items:
            if self._subassembly_for_brick(item.base.brick, state) != subassembly:
                raise InvalidManualDslValueError(
                    f"multi_{kind} base ports must belong to the same subassembly"
                )
            item_moving_subassembly = self._subassembly_for_brick(
                item.moving.brick,
                state,
            )
            if item_moving_subassembly != moving_subassembly:
                raise InvalidManualDslValueError(
                    f"multi_{kind} moving ports must belong to the same subassembly"
                )

        self._move_brick_or_subassembly_to_subassembly(
            primary.moving.brick,
            subassembly,
            state,
        )
        return subassembly

    def _evaluate_assert_exhausted(
        self,
        function_name: str,
        positional: tuple[ManualDslValue, ...],
        keywords: dict[str, ManualDslValue],
        frame: _StepFrame,
    ) -> NoValue:
        self._require_argument_count(function_name, positional, keywords, 0)
        frame.actions.append(AssertExhaustedAction())
        return NoValue()

    def _evaluate_next(
        self,
        call: FunctionCallExpression,
        frame: _StepFrame,
        state: _InterpretationState,
    ) -> ManualDslValue:
        if len(call.arguments) != 1 or not isinstance(
            call.arguments[0],
            PositionalArgument,
        ):
            raise InvalidManualDslCallError("next expects one iterator variable")

        argument = call.arguments[0].value
        if not isinstance(argument, VariableReferenceExpression):
            raise InvalidManualDslCallError("next expects an iterator variable")

        value = self._resolve_variable(argument.name, frame, state)
        return _next_iterator_item(value)

    def _evaluate_iter(
        self,
        function_name: str,
        positional: tuple[ManualDslValue, ...],
        keywords: dict[str, ManualDslValue],
    ) -> ManualDslValue:
        self._require_argument_count(function_name, positional, keywords, 1)
        return _iterator_from_sequence(positional[0])

    def _evaluate_point(
        self,
        function_name: str,
        positional: tuple[ManualDslValue, ...],
        keywords: dict[str, ManualDslValue],
        state: _InterpretationState,
    ) -> GeometryValue:
        values = self._component_values(
            function_name, positional, keywords, "x", "y", "z"
        )
        return GeometryValue(
            Point(*(self._as_distance(value, state) for value in values))
        )

    def _evaluate_direction(
        self,
        function_name: str,
        positional: tuple[ManualDslValue, ...],
        keywords: dict[str, ManualDslValue],
        state: _InterpretationState,
    ) -> GeometryValue:
        values = self._component_values(
            function_name, positional, keywords, "dx", "dy", "dz"
        )
        return GeometryValue(
            DirectionVector(*(self._as_number(value, state) for value in values))
        )

    def _evaluate_distance_vector(
        self,
        function_name: str,
        positional: tuple[ManualDslValue, ...],
        keywords: dict[str, ManualDslValue],
        state: _InterpretationState,
    ) -> GeometryValue:
        values = self._component_values(
            function_name, positional, keywords, "dx", "dy", "dz"
        )
        return GeometryValue(
            DistanceVector(*(self._as_distance(value, state) for value in values))
        )

    def _evaluate_axis(
        self,
        function_name: str,
        positional: tuple[ManualDslValue, ...],
        keywords: dict[str, ManualDslValue],
    ) -> GeometryValue:
        origin_value, direction_value = self._component_values(
            function_name,
            positional,
            keywords,
            "origin",
            "direction",
        )
        origin = self._as_geometry(origin_value, Point, function_name)
        direction = self._as_geometry(direction_value, DirectionVector, function_name)
        return GeometryValue(Axis(origin=origin, direction=direction))

    def _evaluate_rotate(
        self,
        function_name: str,
        positional: tuple[ManualDslValue, ...],
        keywords: dict[str, ManualDslValue],
        frame: _StepFrame,
        state: _InterpretationState,
    ) -> TransformationValue | SubassemblyValue:
        if positional and isinstance(positional[0], SubassemblyValue):
            return self._evaluate_rotate_subassembly(
                function_name,
                positional,
                keywords,
                frame,
                state,
            )

        axis_value, angle_value = self._component_values(
            function_name,
            positional,
            keywords,
            "axis",
            "angle",
        )
        axis = self._as_geometry(axis_value, Axis, function_name)
        angle = self._as_angle(angle_value, state)
        return TransformationValue(_transformation_from_step(RotationStep(axis, angle)))

    def _evaluate_rotate_subassembly(
        self,
        function_name: str,
        positional: tuple[ManualDslValue, ...],
        keywords: dict[str, ManualDslValue],
        frame: _StepFrame,
        state: _InterpretationState,
    ) -> SubassemblyValue:
        if len(positional) != 1:
            raise InvalidManualDslCallError(
                "rotate expects subassembly plus axis and angle keyword arguments"
            )
        subassembly = self._as_subassembly_value(positional[0], function_name)
        axis_value, angle_value = self._component_values(
            function_name,
            (),
            keywords,
            "axis",
            "angle",
        )
        if subassembly.subassembly not in state.subassembly_bricks:
            raise InvalidManualDslValueError(
                "Cannot rotate a merged or unknown subassembly"
            )

        axis = self._as_geometry(axis_value, Axis, function_name)
        angle = self._as_angle(angle_value, state)
        frame.actions.append(
            RotateSubassemblyAction(
                subassembly=subassembly.subassembly,
                axis=axis,
                angle=angle,
            )
        )
        frame.connection_output = SubassemblyManualStepOutputSpec(
            subassembly.subassembly
        )
        return subassembly

    def _evaluate_translate(
        self,
        function_name: str,
        positional: tuple[ManualDslValue, ...],
        keywords: dict[str, ManualDslValue],
        state: _InterpretationState,
    ) -> TransformationValue:
        if len(positional) == 1 and not keywords:
            vector = self._as_geometry(positional[0], DistanceVector, function_name)
        else:
            values = self._component_values(
                function_name,
                positional,
                keywords,
                "dx",
                "dy",
                "dz",
            )
            vector = DistanceVector(
                *(self._as_distance(value, state) for value in values)
            )

        return TransformationValue(_transformation_from_step(TranslationStep(vector)))

    def _evaluate_compose(
        self,
        function_name: str,
        positional: tuple[ManualDslValue, ...],
        keywords: dict[str, ManualDslValue],
    ) -> TransformationValue:
        self._require_no_keywords(function_name, keywords)
        return TransformationValue(
            TransformationPreprocessor().compose(
                *(self._as_transformation(value, function_name) for value in positional)
            )
        )

    def _evaluate_discrete_rotation(
        self,
        function_name: str,
        positional: tuple[ManualDslValue, ...],
        keywords: dict[str, ManualDslValue],
    ) -> ConnectionRotationValue:
        index_value = self._single_component_value(
            function_name,
            positional,
            keywords,
            "index",
        )
        return ConnectionRotationValue(
            DiscreteConnectionRotation(self._as_integer(index_value, function_name))
        )

    def _evaluate_continuous_rotation(
        self,
        function_name: str,
        positional: tuple[ManualDslValue, ...],
        keywords: dict[str, ManualDslValue],
        state: _InterpretationState,
    ) -> ConnectionRotationValue:
        angle_value = self._single_component_value(
            function_name,
            positional,
            keywords,
            "angle",
        )
        return ConnectionRotationValue(
            ContinuousConnectionRotation(self._as_angle(angle_value, state))
        )

    def _evaluate_repeat(
        self,
        function_name: str,
        positional: tuple[ManualDslValue, ...],
        keywords: dict[str, ManualDslValue],
        frame: _StepFrame,
        state: _InterpretationState,
    ) -> SubassemblyValue | SubassemblySequenceValue:
        self._require_no_keywords(function_name, keywords)
        if len(positional) not in {1, 2}:
            raise InvalidManualDslCallError(
                "repeat expects a subassembly and optional copy count"
            )

        subassembly = self._as_subassembly_value(positional[0], function_name)
        copy_count = (
            1
            if len(positional) == 1
            else self._as_integer(positional[1], function_name)
        )
        if copy_count <= 0:
            raise InvalidManualDslCallError(
                "Subassembly repetition count must be positive"
            )

        try:
            source_bricks = tuple(state.subassembly_bricks[subassembly.subassembly])
        except KeyError:
            raise InvalidManualDslValueError(
                "Cannot repeat a merged or unknown subassembly"
            ) from None

        copies = tuple(
            self._generate_subassembly_copy(
                subassembly.subassembly,
                source_bricks,
                state,
            )
            for _ in range(copy_count)
        )
        repetition = SubassemblyRepetitionHandle(
            source_subassembly=subassembly.subassembly,
            copies=copies,
        )
        frame.actions.append(RepeatSubassemblyAction(repetition))
        frame.repetition_output = SubassemblyRepetitionManualStepOutputSpec(repetition)
        if len(copies) == 1:
            return SubassemblyValue(copies[0].subassembly)
        return SubassemblySequenceValue(tuple(copy.subassembly for copy in copies))

    def _generate_subassembly_copy(
        self,
        source_subassembly: SubassemblyHandle,
        source_bricks: tuple[BrickHandle, ...],
        state: _InterpretationState,
    ) -> SubassemblyCopyPlan:
        subassembly = state.handle_generator.generate_subassembly()
        self._register_subassembly(subassembly, state)
        brick_handles = {
            brick: state.handle_generator.generate_brick(brick.materialized_brick_id)
            for brick in source_bricks
        }
        for brick in brick_handles.values():
            self._register_allocated_brick(brick, state)
        state.subassembly_bricks[subassembly] = list(brick_handles.values())
        source_variables = state.subassembly_variables.get(source_subassembly, {})
        state.subassembly_variables[subassembly] = {
            name: _copy_subassembly_variable(value, brick_handles)
            for name, value in source_variables.items()
        }
        for brick in brick_handles.values():
            state.brick_subassemblies[brick] = subassembly

        return SubassemblyCopyPlan(subassembly, brick_handles)

    def _evaluate_arguments(
        self,
        call: FunctionCallExpression,
        frame: _StepFrame,
        state: _InterpretationState,
        context: _EvaluationContext,
    ) -> tuple[tuple[ManualDslValue, ...], dict[str, ManualDslValue]]:
        positional: list[ManualDslValue] = []
        keywords: dict[str, ManualDslValue] = {}
        seen_keyword = False
        for argument in call.arguments:
            if isinstance(argument, PositionalArgument):
                if seen_keyword:
                    raise InvalidManualDslCallError(
                        f"{call.name} cannot receive positional arguments "
                        "after keyword arguments"
                    )
                positional.append(
                    self._evaluate_expression(
                        argument.value,
                        frame,
                        state,
                        context=context,
                        assignment_target=None,
                    )
                )
            elif isinstance(argument, KeywordArgument):
                seen_keyword = True
                if argument.name in keywords:
                    raise InvalidManualDslCallError(
                        f"{call.name} got duplicate keyword {argument.name!r}"
                    )
                keywords[argument.name] = self._evaluate_expression(
                    argument.value,
                    frame,
                    state,
                    context=context,
                    assignment_target=None,
                )
            else:
                self._raise_unknown_argument_type(argument)

        return tuple(positional), keywords

    def _evaluate_index(
        self,
        expression: IndexExpression,
        frame: _StepFrame,
        state: _InterpretationState,
        context: _EvaluationContext,
    ) -> ManualDslValue:
        subject = self._evaluate_expression(
            expression.subject,
            frame,
            state,
            context=context,
            assignment_target=None,
        )
        if isinstance(subject, StepSequenceValue):
            return _index_tuple(subject.steps, expression.index, "step sequence")

        if isinstance(subject, BrickSequenceValue):
            return BrickValue(
                _index_tuple(subject.bricks, expression.index, "brick sequence")
            )

        if isinstance(subject, ConnectionSequenceValue):
            return _index_tuple(
                subject.connections,
                expression.index,
                "connection sequence",
            )

        if isinstance(subject, EnactmentSequenceValue):
            return _index_tuple(
                subject.enactments,
                expression.index,
                "enactment sequence",
            )

        if isinstance(subject, PortSequenceValue):
            return PortValue(
                _index_tuple(subject.ports, expression.index, "port sequence")
            )

        if isinstance(subject, RotationSequenceValue):
            rotation = _index_tuple(
                subject.rotations,
                expression.index,
                "rotation sequence",
            )
            return NoValue() if rotation is None else ConnectionRotationValue(rotation)

        if isinstance(subject, SubassemblySequenceValue):
            return SubassemblyValue(
                _index_tuple(
                    subject.subassemblies,
                    expression.index,
                    "subassembly sequence",
                )
            )

        raise InvalidManualDslValueError(
            f"Cannot index value of type {type(subject).__name__}"
        )

    def _evaluate_attribute(
        self,
        expression: AttributeExpression,
        frame: _StepFrame,
        state: _InterpretationState,
        context: _EvaluationContext,
    ) -> ManualDslValue:
        subject = self._evaluate_expression(
            expression.subject,
            frame,
            state,
            context=context,
            assignment_target=None,
        )
        if isinstance(subject, StepValue):
            try:
                return subject.variables[expression.attribute]
            except KeyError:
                raise UnknownManualDslVariableError(
                    f"Step {subject.name!r} has no variable {expression.attribute!r}"
                ) from None

        if isinstance(subject, SubassemblyValue):
            try:
                return state.subassembly_variables[subject.subassembly][
                    expression.attribute
                ]
            except KeyError:
                raise UnknownManualDslVariableError(
                    f"Subassembly {subject.subassembly.display_name!r} has no "
                    f"variable {expression.attribute!r}"
                ) from None

        if isinstance(subject, ConnectionValue | EnactmentValue):
            return _connection_attribute(subject, expression.attribute)

        if isinstance(subject, MultiConnectionValue | MultiEnactmentValue):
            return _multi_connection_attribute(subject, expression.attribute)

        raise InvalidManualDslValueError(
            f"Cannot access attribute on value of type {type(subject).__name__}"
        )

    def _single_connection_value_from_arguments(
        self,
        function_name: str,
        positional: tuple[ManualDslValue, ...],
        keywords: dict[str, ManualDslValue],
    ) -> ConnectionValue:
        values, is_grouped = self._connection_values_from_arguments(
            function_name,
            positional,
            keywords,
        )
        if is_grouped:
            raise InvalidManualDslCallError(
                f"multi_{function_name} blocks only allow scalar {function_name} calls"
            )
        return values[0]

    def _connection_values_from_arguments(
        self,
        function_name: str,
        positional: tuple[ManualDslValue, ...],
        keywords: dict[str, ManualDslValue],
    ) -> tuple[tuple[ConnectionValue, ...], bool]:
        self._require_no_keywords(function_name, keywords)
        if len(positional) not in {2, 3}:
            raise InvalidManualDslCallError(
                f"{function_name} expects base port, moving port, and optional rotation"
            )

        base_ports, base_is_sequence = self._as_port_arguments(
            positional[0],
            function_name,
        )
        moving_ports, moving_is_sequence = self._as_port_arguments(
            positional[1],
            function_name,
        )
        is_grouped = base_is_sequence or moving_is_sequence
        if base_is_sequence != moving_is_sequence:
            raise InvalidManualDslValueError(
                f"{function_name} expects both ports to be arrays when either is"
            )
        if len(base_ports) != len(moving_ports):
            raise InvalidManualDslValueError(
                f"{function_name} port arrays must have the same length"
            )

        rotations = (
            (None,) * len(base_ports)
            if len(positional) == 2
            else self._as_connection_rotation_arguments(
                positional[2],
                len(base_ports),
                is_grouped,
                function_name,
            )
        )
        return (
            tuple(
                ConnectionValue(base=base, moving=moving, rotation=rotation)
                for base, moving, rotation in zip(
                    base_ports,
                    moving_ports,
                    rotations,
                    strict=True,
                )
            ),
            is_grouped,
        )

    def _single_enactment_connection_from_arguments(
        self,
        function_name: str,
        positional: tuple[ManualDslValue, ...],
        keywords: dict[str, ManualDslValue],
    ) -> tuple[ConnectionValue, ConnectionEnactmentName | None]:
        values, is_grouped, enactment_name = self._enactment_connections_from_arguments(
            function_name,
            positional,
            keywords,
        )
        if is_grouped:
            raise InvalidManualDslCallError(
                f"multi_{function_name} blocks only allow scalar {function_name} calls"
            )
        return values[0], enactment_name

    def _enactment_connections_from_arguments(
        self,
        function_name: str,
        positional: tuple[ManualDslValue, ...],
        keywords: dict[str, ManualDslValue],
    ) -> tuple[tuple[ConnectionValue, ...], bool, ConnectionEnactmentName | None]:
        extra = [name for name in keywords if name != "enactment"]
        if extra:
            names = ", ".join(sorted(extra))
            raise InvalidManualDslCallError(
                f"{function_name} does not accept keyword arguments: {names}"
            )

        connections, is_grouped = self._connection_values_from_arguments(
            function_name,
            positional,
            {},
        )
        enactment_name = None
        if "enactment" in keywords:
            enactment_name = self._as_connection_enactment_name(
                keywords["enactment"],
                function_name,
            )
        return connections, is_grouped, enactment_name

    def _as_port_arguments(
        self,
        value: ManualDslValue,
        context: str,
    ) -> tuple[tuple[PortReference, ...], bool]:
        if isinstance(value, PortValue):
            return (value.port,), False
        if isinstance(value, PortSequenceValue):
            return value.ports, True

        raise InvalidManualDslValueError(
            f"{context} expects a port reference, got {type(value).__name__}"
        )

    def _as_connection_rotation_arguments(
        self,
        value: ManualDslValue,
        count: int,
        is_grouped: bool,
        context: str,
    ) -> tuple[ConnectionRotation | None, ...]:
        if isinstance(value, ConnectionRotationValue):
            return (value.rotation,) * count
        if isinstance(value, RotationSequenceValue):
            if not is_grouped:
                raise InvalidManualDslValueError(
                    f"{context} expects one connection rotation"
                )
            if len(value.rotations) != count:
                raise InvalidManualDslValueError(
                    f"{context} rotation array must match the port array length"
                )
            return value.rotations

        raise InvalidManualDslValueError(
            f"{context} expects a connection rotation, got {type(value).__name__}"
        )

    def _resolve_variable(
        self,
        name: str,
        frame: _StepFrame,
        state: _InterpretationState,
    ) -> ManualDslValue:
        if frame.scope.contains(name):
            return frame.scope.get(name)
        if state.global_scope.contains(name):
            return state.global_scope.get(name)

        raise UnknownManualDslVariableError(f"Unknown manual DSL variable {name!r}")

    def _resolve_special_reference(
        self,
        name: str,
        state: _InterpretationState,
    ) -> ManualDslValue:
        if name == "steps":
            return StepSequenceValue(tuple(state.completed_steps))

        if name == "last":
            if state.last_brick is None:
                raise UnknownManualDslVariableError(".last is not available yet")
            return BrickValue(state.last_brick)

        raise UnknownManualDslVariableError(
            f"Unknown manual DSL special variable .{name}"
        )

    def _component_values(
        self,
        function_name: str,
        positional: tuple[ManualDslValue, ...],
        keywords: dict[str, ManualDslValue],
        *names: str,
    ) -> tuple[ManualDslValue, ...]:
        if positional and keywords:
            raise InvalidManualDslCallError(
                f"{function_name} cannot mix positional and keyword arguments"
            )

        if positional:
            if len(positional) != len(names):
                raise InvalidManualDslCallError(
                    f"{function_name} expects {len(names)} arguments"
                )
            return positional

        missing = [name for name in names if name not in keywords]
        extra = [name for name in keywords if name not in names]
        if missing or extra:
            raise InvalidManualDslCallError(
                f"{function_name} expects keyword arguments {', '.join(names)}"
            )

        return tuple(keywords[name] for name in names)

    def _single_component_value(
        self,
        function_name: str,
        positional: tuple[ManualDslValue, ...],
        keywords: dict[str, ManualDslValue],
        name: str,
    ) -> ManualDslValue:
        return self._component_values(function_name, positional, keywords, name)[0]

    def _require_argument_count(
        self,
        function_name: str,
        positional: tuple[ManualDslValue, ...],
        keywords: dict[str, ManualDslValue],
        count: int,
    ) -> None:
        self._require_no_keywords(function_name, keywords)
        if len(positional) != count:
            raise InvalidManualDslCallError(
                f"{function_name} expects {count} arguments"
            )

    def _require_no_keywords(
        self,
        function_name: str,
        keywords: dict[str, ManualDslValue],
    ) -> None:
        if keywords:
            names = ", ".join(sorted(keywords))
            raise InvalidManualDslCallError(
                f"{function_name} does not accept keyword arguments: {names}"
            )

    def _set_buffer_output(self, frame: _StepFrame) -> None:
        frame.buffer_output = BufferManualStepOutputSpec(
            self.settings.default_buffer_view
        )

    def _add_brick_to_subassembly(
        self,
        brick: BrickHandle,
        subassembly: SubassemblyHandle,
        state: _InterpretationState,
    ) -> None:
        state.brick_subassemblies[brick] = subassembly
        state.subassembly_bricks.setdefault(subassembly, []).append(brick)

    def _move_brick_or_subassembly_to_subassembly(
        self,
        brick: BrickHandle,
        subassembly: SubassemblyHandle,
        state: _InterpretationState,
    ) -> None:
        source_subassembly = state.brick_subassemblies.get(brick)
        if source_subassembly is None:
            self._add_brick_to_subassembly(brick, subassembly, state)
            return

        if source_subassembly == subassembly:
            raise InvalidManualDslValueError(
                "Cannot connect two ports that already belong to the same subassembly"
            )

        moving_bricks = state.subassembly_bricks.pop(source_subassembly)
        state.subassembly_bricks.setdefault(subassembly, []).extend(moving_bricks)
        for moving_brick in moving_bricks:
            state.brick_subassemblies[moving_brick] = subassembly

    def _register_allocated_brick(
        self,
        brick: BrickHandle,
        state: _InterpretationState,
    ) -> None:
        brick_instance_id = brick.brick_instance_id
        if brick_instance_id in state.allocated_brick_instance_ids:
            raise InvalidManualDslValueError(
                f"Duplicate brick instance ID {brick_instance_id.value!r}"
            )
        state.allocated_brick_instance_ids.add(brick_instance_id)

    def _register_subassembly(
        self,
        subassembly: SubassemblyHandle,
        state: _InterpretationState,
    ) -> None:
        subassembly_id = subassembly.subassembly_id
        if subassembly_id in state.allocated_subassembly_ids:
            raise InvalidManualDslValueError(
                f"Duplicate subassembly ID {subassembly_id.value!r}"
            )
        state.allocated_subassembly_ids.add(subassembly_id)

    def _subassembly_for_brick(
        self,
        brick: BrickHandle,
        state: _InterpretationState,
    ) -> SubassemblyHandle:
        try:
            return state.brick_subassemblies[brick]
        except KeyError:
            raise InvalidManualDslValueError(
                "Base brick does not belong to a subassembly yet"
            ) from None

    def _as_brick_reference(
        self,
        value: ManualDslValue,
        context: str,
    ) -> MaterializedBrickAssetReference:
        if isinstance(value, AssetReferenceValue):
            return self.brick_reference_resolver.resolve(value.reference)

        raise InvalidManualDslValueError(
            f"{context} expects a brick reference, got {type(value).__name__}"
        )

    def _as_integer(self, value: ManualDslValue, context: str) -> int:
        if isinstance(value, IntegerValue):
            return value.value

        raise InvalidManualDslValueError(
            f"{context} expects an integer, got {type(value).__name__}"
        )

    def _as_brick_value(self, value: ManualDslValue, context: str) -> BrickValue:
        if isinstance(value, BrickValue):
            return value

        raise InvalidManualDslValueError(
            f"{context} expects a brick, got {type(value).__name__}"
        )

    def _as_port_value(self, value: ManualDslValue, context: str) -> PortValue:
        if isinstance(value, PortValue):
            return value

        raise InvalidManualDslValueError(
            f"{context} expects a port reference, got {type(value).__name__}"
        )

    def _as_subassembly_value(
        self,
        value: ManualDslValue,
        context: str,
    ) -> SubassemblyValue:
        if isinstance(value, SubassemblyValue):
            return value

        raise InvalidManualDslValueError(
            f"{context} expects a subassembly, got {type(value).__name__}"
        )

    def _as_enactment_value(
        self,
        value: ManualDslValue,
        context: str,
    ) -> EnactmentValue | MultiEnactmentValue:
        if isinstance(value, EnactmentValue | MultiEnactmentValue):
            return value

        raise InvalidManualDslValueError(
            f"{context} expects an enactment, got {type(value).__name__}"
        )

    def _as_connection_rotation(
        self,
        value: ManualDslValue,
        context: str,
    ) -> ConnectionRotation:
        if isinstance(value, ConnectionRotationValue):
            return value.rotation

        raise InvalidManualDslValueError(
            f"{context} expects a connection rotation, got {type(value).__name__}"
        )

    def _as_connection_enactment_name(
        self,
        value: ManualDslValue,
        context: str,
    ) -> ConnectionEnactmentName:
        if isinstance(value, StringValue):
            return ConnectionEnactmentName(value.value)

        raise InvalidManualDslValueError(
            f"{context} expects an enactment name string, got {type(value).__name__}"
        )

    def _as_geometry(self, value: ManualDslValue, geometry_type, context: str):
        if isinstance(value, GeometryValue) and isinstance(
            value.geometry, geometry_type
        ):
            return value.geometry

        raise InvalidManualDslValueError(
            f"{context} expects {geometry_type.__name__}, got {type(value).__name__}"
        )

    def _as_transformation(
        self,
        value: ManualDslValue,
        context: str,
    ) -> Transformation:
        if isinstance(value, TransformationValue):
            return value.transformation

        raise InvalidManualDslValueError(
            f"{context} expects a transformation, got {type(value).__name__}"
        )

    def _as_number(self, value: ManualDslValue, state: _InterpretationState):
        return state.quantity_resolver.resolve_number(
            self._evaluate_formula(value, state)
        )

    def _as_distance(self, value: ManualDslValue, state: _InterpretationState):
        return state.quantity_resolver.resolve_distance(
            self._evaluate_formula(value, state)
        )

    def _as_angle(self, value: ManualDslValue, state: _InterpretationState):
        return state.quantity_resolver.resolve_angle(
            self._evaluate_formula(value, state)
        )

    def _evaluate_formula(
        self,
        value: ManualDslValue,
        state: _InterpretationState,
    ) -> EvaluatedNumber:
        if isinstance(value, FormulaValue):
            return state.formula_evaluator.evaluate(value.formula)

        if isinstance(value, IntegerValue):
            return EvaluatedNumber(decimal.Decimal(value.value), Unit.NONE)

        raise InvalidManualDslValueError(
            f"Expected formula value, got {type(value).__name__}"
        )

    def _raise_unknown_argument_type(self, argument: FunctionArgument) -> None:
        raise InvalidManualDslCallError(
            f"Unsupported function argument type {type(argument).__name__}"
        )


@dataclasses.dataclass
class _StepFrame:
    """
    Mutable accumulator for one interpreted manual DSL step.
    """

    name: str
    scope: ManualDslScope = dataclasses.field(default_factory=ManualDslScope)
    actions: list[ManualStepAction] = dataclasses.field(default_factory=list)
    connection_output: SubassemblyManualStepOutputSpec | None = None
    buffer_output: BufferManualStepOutputSpec | None = None
    repetition_output: SubassemblyRepetitionManualStepOutputSpec | None = None
    tags: list[str] = dataclasses.field(default_factory=list)

    def copy_without_effects(self) -> _StepFrame:
        """
        Return a frame with the same variables but no accumulated step effects.
        """
        frame = _StepFrame(name=self.name)
        for name, value in self.scope.snapshot().items():
            frame.scope.set(name, value)
        return frame

    @property
    def feature_names(self) -> tuple[str, ...]:
        """
        Return visible result feature names recorded for this step.
        """
        names = []
        if self.connection_output is not None:
            names.append("connections/enactments")
        if self.buffer_output is not None:
            names.append("brick buffer allocations")
        if self.repetition_output is not None:
            names.append("subassembly repetitions")
        return tuple(names)

    def output_spec(self, settings: ManualPlanSettings) -> ManualStepOutputSpec:
        """
        Return the single or complex output declaration for this step.
        """
        connection = self.connection_output
        if (
            settings.allow_complex_step_results
            and settings.repetition_with_subassembly
            and connection is None
            and self.repetition_output is not None
        ):
            # Show the original at normal emphasis without adding a physical action.
            connection = SubassemblyManualStepOutputSpec(
                self.repetition_output.repetition.source_subassembly,
                use_default_style=True,
            )
        components = tuple(
            component
            for component in (
                connection,
                self.buffer_output,
                self.repetition_output,
            )
            if component is not None
        )
        if not components:
            return NoManualStepOutputSpec()
        if len(components) == 1:
            return components[0]
        if not settings.allow_complex_step_results:
            features = ", ".join(self.feature_names)
            raise ManualDslInterpretationError(
                f"Manual DSL step {self.name!r} has multiple result features "
                f"({features}), but the selected manual style does not allow "
                "complex step results"
            )
        buffer_output = self.buffer_output
        if buffer_output is not None:
            buffer_output = dataclasses.replace(
                buffer_output,
                view=settings.complex_buffer_view,
            )
        return ComplexManualStepOutputSpec(
            connection=connection,
            buffer=buffer_output,
            repetition=self.repetition_output,
        )


@dataclasses.dataclass
class _InterpretationState:
    """
    Mutable cross-step state used during one manual DSL interpretation run.
    """

    handle_generator: ManualHandleGenerator
    formula_evaluator: FormulaEvaluator
    quantity_resolver: QuantityResolver
    completed_steps: list[StepValue] = dataclasses.field(default_factory=list)
    step_names: set[str] = dataclasses.field(default_factory=set)
    global_scope: ManualDslScope = dataclasses.field(default_factory=ManualDslScope)
    last_brick: BrickHandle | None = None
    allocated_brick_instance_ids: set[BrickInstanceId] = dataclasses.field(
        default_factory=set
    )
    allocated_subassembly_ids: set[SubassemblyId] = dataclasses.field(
        default_factory=set
    )
    brick_subassemblies: dict[BrickHandle, SubassemblyHandle] = dataclasses.field(
        default_factory=dict
    )
    subassembly_bricks: dict[
        SubassemblyHandle,
        list[BrickHandle],
    ] = dataclasses.field(default_factory=dict)
    subassembly_variables: dict[
        SubassemblyHandle,
        dict[str, ManualDslValue],
    ] = dataclasses.field(default_factory=dict)
    enactment_subassemblies: dict[
        EnactmentHandle,
        SubassemblyHandle,
    ] = dataclasses.field(default_factory=dict)
    next_collector_index: int = 1
    collectors: dict[str, _CollectorState] = dataclasses.field(default_factory=dict)

    def generate_collector(self) -> CollectorValue:
        """
        Return a new collector handle for this interpretation run.
        """
        collector = CollectorValue(f"collector-{self.next_collector_index}")
        self.next_collector_index += 1
        return collector


@dataclasses.dataclass
class _CollectorState:
    """
    Mutable storage for one manual DSL collector.
    """

    item_kind: _CollectorItemKind
    items: list


def _identity_transform() -> Transformation:
    return Transformation(())


def _transformation_from_step(step: TransformationStep) -> Transformation:
    return Transformation((step,))


def _index_tuple(values: tuple, index: int, context: str):
    try:
        return values[index]
    except IndexError:
        raise InvalidManualDslValueError(
            f"{context} index {index} is out of range"
        ) from None


def _concat_sequence_values(
    left: ManualDslValue,
    right: ManualDslValue,
) -> ManualDslValue:
    if isinstance(left, StepSequenceValue) and isinstance(right, StepSequenceValue):
        return StepSequenceValue(left.steps + right.steps)
    if isinstance(left, BrickSequenceValue) and isinstance(right, BrickSequenceValue):
        return BrickSequenceValue(left.bricks + right.bricks)
    if isinstance(left, ConnectionSequenceValue) and isinstance(
        right,
        ConnectionSequenceValue,
    ):
        return ConnectionSequenceValue(left.connections + right.connections)
    if isinstance(left, EnactmentSequenceValue) and isinstance(
        right,
        EnactmentSequenceValue,
    ):
        return EnactmentSequenceValue(left.enactments + right.enactments)
    if isinstance(left, PortSequenceValue) and isinstance(right, PortSequenceValue):
        return PortSequenceValue(left.ports + right.ports)
    if isinstance(left, RotationSequenceValue) and isinstance(
        right,
        RotationSequenceValue,
    ):
        return RotationSequenceValue(left.rotations + right.rotations)
    if isinstance(left, SubassemblySequenceValue) and isinstance(
        right,
        SubassemblySequenceValue,
    ):
        return SubassemblySequenceValue(left.subassemblies + right.subassemblies)

    raise InvalidManualDslValueError(
        f"Cannot concatenate {type(left).__name__} and {type(right).__name__}"
    )


def _iterator_from_sequence(value: ManualDslValue) -> ManualDslValue:
    if isinstance(value, BrickSequenceValue):
        return BrickIteratorValue(value.bricks)
    if isinstance(value, PortSequenceValue):
        return PortIteratorValue(value.ports)
    if isinstance(value, ConnectionSequenceValue):
        return ConnectionIteratorValue(value.connections)
    if isinstance(value, EnactmentSequenceValue):
        return EnactmentIteratorValue(value.enactments)
    if isinstance(value, SubassemblySequenceValue):
        return SubassemblyIteratorValue(value.subassemblies)
    if isinstance(value, StepSequenceValue):
        return StepIteratorValue(value.steps)
    if isinstance(value, RotationSequenceValue):
        return RotationIteratorValue(value.rotations)

    raise InvalidManualDslValueError(
        f"iter expects a sequence, got {type(value).__name__}"
    )


def _next_iterator_item(value: ManualDslValue) -> ManualDslValue:
    if isinstance(value, BrickIteratorValue):
        return _next_item(
            value,
            value.bricks,
            "Brick iterator",
            lambda item: BrickValue(item),
        )
    if isinstance(value, PortIteratorValue):
        return _next_item(
            value,
            value.ports,
            "Port iterator",
            lambda item: PortValue(item),
        )
    if isinstance(value, ConnectionIteratorValue):
        return _next_item(
            value,
            value.connections,
            "Connection iterator",
            lambda item: item,
        )
    if isinstance(value, EnactmentIteratorValue):
        return _next_item(
            value,
            value.enactments,
            "Enactment iterator",
            lambda item: item,
        )
    if isinstance(value, SubassemblyIteratorValue):
        return _next_item(
            value,
            value.subassemblies,
            "Subassembly iterator",
            lambda item: SubassemblyValue(item),
        )
    if isinstance(value, StepIteratorValue):
        return _next_item(
            value,
            value.steps,
            "Step iterator",
            lambda item: item,
        )
    if isinstance(value, RotationIteratorValue):
        return _next_item(
            value,
            value.rotations,
            "Rotation iterator",
            lambda item: NoValue() if item is None else ConnectionRotationValue(item),
        )

    raise InvalidManualDslValueError(
        f"next expects an iterator, got {type(value).__name__}"
    )


def _next_item(
    iterator,
    items: tuple,
    label: str,
    item_factory,
) -> ManualDslValue:
    if iterator.next_index >= len(items):
        raise InvalidManualDslValueError(f"{label} is exhausted")
    item = item_factory(items[iterator.next_index])
    iterator.next_index += 1
    return item


def _collector_items_from_value(
    value: ManualDslValue,
) -> tuple[_CollectorItemKind, tuple]:
    if isinstance(value, BrickValue):
        return _CollectorItemKind.BRICK, (value.brick,)
    if isinstance(value, BrickSequenceValue):
        return _CollectorItemKind.BRICK, value.bricks
    if isinstance(value, PortValue):
        return _CollectorItemKind.PORT, (value.port,)
    if isinstance(value, PortSequenceValue):
        return _CollectorItemKind.PORT, value.ports
    if isinstance(value, ConnectionValue):
        return _CollectorItemKind.CONNECTION, (value,)
    if isinstance(value, ConnectionSequenceValue):
        return _CollectorItemKind.CONNECTION, value.connections
    if isinstance(value, EnactmentValue):
        return _CollectorItemKind.ENACTMENT, (value,)
    if isinstance(value, EnactmentSequenceValue):
        return _CollectorItemKind.ENACTMENT, value.enactments
    if isinstance(value, SubassemblyValue):
        return _CollectorItemKind.SUBASSEMBLY, (value.subassembly,)
    if isinstance(value, SubassemblySequenceValue):
        return _CollectorItemKind.SUBASSEMBLY, value.subassemblies
    if isinstance(value, StepValue):
        return _CollectorItemKind.STEP, (value,)
    if isinstance(value, StepSequenceValue):
        return _CollectorItemKind.STEP, value.steps
    if isinstance(value, ConnectionRotationValue):
        return _CollectorItemKind.ROTATION, (value.rotation,)
    if isinstance(value, RotationSequenceValue):
        return _CollectorItemKind.ROTATION, value.rotations

    raise InvalidManualDslValueError(
        f"Cannot collect value of type {type(value).__name__}"
    )


def _collector_sequence_value(collector: _CollectorState) -> ManualDslValue:
    items = tuple(collector.items)
    if collector.item_kind == _CollectorItemKind.BRICK:
        return BrickSequenceValue(items)
    if collector.item_kind == _CollectorItemKind.PORT:
        return PortSequenceValue(items)
    if collector.item_kind == _CollectorItemKind.CONNECTION:
        return ConnectionSequenceValue(items)
    if collector.item_kind == _CollectorItemKind.ENACTMENT:
        return EnactmentSequenceValue(items)
    if collector.item_kind == _CollectorItemKind.SUBASSEMBLY:
        return SubassemblySequenceValue(items)
    if collector.item_kind == _CollectorItemKind.STEP:
        return StepSequenceValue(items)
    if collector.item_kind == _CollectorItemKind.ROTATION:
        return RotationSequenceValue(items)

    raise InvalidManualDslValueError(
        f"Unknown collector item kind {collector.item_kind.value!r}"
    )


def _snapshot_scope_values(scope: ManualDslScope) -> dict[str, ManualDslValue]:
    return {
        name: _snapshot_manual_value(value) for name, value in scope.snapshot().items()
    }


def _snapshot_manual_value(value: ManualDslValue) -> ManualDslValue:
    if isinstance(value, BrickIteratorValue):
        return BrickIteratorValue(value.bricks, value.next_index)
    if isinstance(value, PortIteratorValue):
        return PortIteratorValue(value.ports, value.next_index)
    if isinstance(value, ConnectionIteratorValue):
        return ConnectionIteratorValue(value.connections, value.next_index)
    if isinstance(value, EnactmentIteratorValue):
        return EnactmentIteratorValue(value.enactments, value.next_index)
    if isinstance(value, RotationIteratorValue):
        return RotationIteratorValue(value.rotations, value.next_index)
    if isinstance(value, SubassemblyIteratorValue):
        return SubassemblyIteratorValue(value.subassemblies, value.next_index)
    if isinstance(value, StepIteratorValue):
        return StepIteratorValue(value.steps, value.next_index)
    return value


def _copy_subassembly_variable(
    value: ManualDslValue,
    brick_handles: dict[BrickHandle, BrickHandle],
) -> ManualDslValue:
    if isinstance(value, BrickValue):
        return BrickValue(brick_handles.get(value.brick, value.brick))
    if isinstance(value, BrickSequenceValue):
        return BrickSequenceValue(
            tuple(brick_handles.get(brick, brick) for brick in value.bricks)
        )
    if isinstance(value, BrickIteratorValue):
        return BrickIteratorValue(
            tuple(brick_handles.get(brick, brick) for brick in value.bricks),
            value.next_index,
        )
    if isinstance(value, PortValue):
        return PortValue(_copy_port_reference(value.port, brick_handles))
    if isinstance(value, PortSequenceValue):
        return PortSequenceValue(
            tuple(_copy_port_reference(port, brick_handles) for port in value.ports)
        )
    if isinstance(value, PortIteratorValue):
        return PortIteratorValue(
            tuple(_copy_port_reference(port, brick_handles) for port in value.ports),
            value.next_index,
        )
    if isinstance(value, ConnectionValue):
        return _copy_connection_value(value, brick_handles)
    if isinstance(value, ConnectionSequenceValue):
        copied_connections = tuple(
            _copy_connection_value(item, brick_handles) for item in value.connections
        )
        return ConnectionSequenceValue(copied_connections)
    if isinstance(value, ConnectionIteratorValue):
        copied_connections = tuple(
            _copy_connection_value(item, brick_handles) for item in value.connections
        )
        return ConnectionIteratorValue(copied_connections, value.next_index)
    if isinstance(value, EnactmentValue):
        return _copy_enactment_value(value, brick_handles)
    if isinstance(value, EnactmentSequenceValue):
        copied_enactments = tuple(
            _copy_enactment_value(item, brick_handles) for item in value.enactments
        )
        return EnactmentSequenceValue(copied_enactments)
    if isinstance(value, EnactmentIteratorValue):
        copied_enactments = tuple(
            _copy_enactment_value(item, brick_handles) for item in value.enactments
        )
        return EnactmentIteratorValue(copied_enactments, value.next_index)
    if isinstance(value, RotationIteratorValue):
        return RotationIteratorValue(value.rotations, value.next_index)
    if isinstance(value, SubassemblyIteratorValue):
        return SubassemblyIteratorValue(value.subassemblies, value.next_index)
    if isinstance(value, StepIteratorValue):
        return StepIteratorValue(value.steps, value.next_index)
    if isinstance(value, MultiConnectionValue):
        copied_items = tuple(
            _copy_connection_value(item, brick_handles) for item in value.items
        )
        copied_variables = {
            name: _copy_connection_value(item, brick_handles)
            for name, item in value.variables.items()
        }
        return MultiConnectionValue(
            items=copied_items,
            variables=copied_variables,
        )
    if isinstance(value, MultiEnactmentValue):
        copied_items = tuple(
            _copy_enactment_value(item, brick_handles) for item in value.items
        )
        copied_variables = {
            name: _copy_enactment_value(item, brick_handles)
            for name, item in value.variables.items()
        }
        return MultiEnactmentValue(
            enactment=value.enactment,
            items=copied_items,
            variables=copied_variables,
        )
    return value


def _copy_connection_value(
    value: ConnectionValue,
    brick_handles: dict[BrickHandle, BrickHandle],
) -> ConnectionValue:
    return dataclasses.replace(
        value,
        base=_copy_port_reference(value.base, brick_handles),
        moving=_copy_port_reference(value.moving, brick_handles),
    )


def _copy_enactment_value(
    value: EnactmentValue,
    brick_handles: dict[BrickHandle, BrickHandle],
) -> EnactmentValue:
    return dataclasses.replace(
        value,
        base=_copy_port_reference(value.base, brick_handles),
        moving=_copy_port_reference(value.moving, brick_handles),
    )


def _copy_port_reference(
    port: PortReference,
    brick_handles: dict[BrickHandle, BrickHandle],
) -> PortReference:
    return dataclasses.replace(port, brick=brick_handles.get(port.brick, port.brick))


def _connection_attribute(
    value: ConnectionValue | EnactmentValue,
    attribute: str,
) -> ManualDslValue:
    if attribute == "base":
        return BrickValue(value.base.brick)
    if attribute == "moving":
        return BrickValue(value.moving.brick)
    if attribute == "base_port":
        return PortValue(value.base)
    if attribute == "moving_port":
        return PortValue(value.moving)
    if attribute == "rotation":
        return (
            NoValue()
            if value.rotation is None
            else ConnectionRotationValue(value.rotation)
        )

    raise UnknownManualDslVariableError(
        f"Connection result has no property {attribute!r}"
    )


def _multi_connection_attribute(
    value: MultiConnectionValue | MultiEnactmentValue,
    attribute: str,
) -> ManualDslValue:
    if attribute == "items":
        if isinstance(value, MultiConnectionValue):
            return ConnectionSequenceValue(value.items)
        return EnactmentSequenceValue(value.items)
    if attribute == "base":
        return BrickSequenceValue(tuple(item.base.brick for item in value.items))
    if attribute == "moving":
        return BrickSequenceValue(tuple(item.moving.brick for item in value.items))
    if attribute == "base_port":
        return PortSequenceValue(tuple(item.base for item in value.items))
    if attribute == "moving_port":
        return PortSequenceValue(tuple(item.moving for item in value.items))
    if attribute == "rotation":
        return RotationSequenceValue(tuple(item.rotation for item in value.items))

    try:
        return value.variables[attribute]
    except KeyError:
        raise UnknownManualDslVariableError(
            f"Multi-connection result has no property {attribute!r}"
        ) from None


def _connection_item_request(
    value: ConnectionValue | EnactmentValue,
) -> ConnectionItemRequest:
    return ConnectionItemRequest(
        base=value.base,
        moving=value.moving,
        rotation=value.rotation,
    )
