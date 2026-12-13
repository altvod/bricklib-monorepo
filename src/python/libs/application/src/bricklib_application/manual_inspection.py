from __future__ import annotations

import dataclasses
import re
from collections.abc import Iterable

from bricklib_core.models.asset_reference import ResolvedMaterializedBrickReference
from bricklib_manuals.dsl.ast import (
    AssignmentStatement,
    Expression,
    ExpressionStatement,
    FunctionCallExpression,
    IdReferenceExpression,
    KeywordArgument,
    LocalAliasReferenceExpression,
    ManualDslDocument,
    ManualDslNode,
    PositionalArgument,
    ReferenceExpression,
    SetAliasReferenceExpression,
    SpecialReferenceExpression,
    StepBlock,
    SubassemblyBindingsStatement,
    VariableReferenceExpression,
)
from bricklib_manuals.dsl.errors import ManualDslParseError
from bricklib_manuals.dsl.metadata import (
    ManualMetadataError,
    executable_manual_document,
)
from bricklib_manuals.dsl.parser.lark.parser import LarkManualDslParser
from bricklib_workspace.project.asset_resolver import ProjectAssetResolver
from bricklib_workspace.project.formula_policy import manual_policy_diagnostics
from bricklib_workspace.project.model.project import Project


@dataclasses.dataclass(frozen=True)
class ManualInspectionSpec:
    """
    Request to inspect unsaved BAMS manual source.
    """

    content: str
    current_set_id: str | None = None


@dataclasses.dataclass(frozen=True)
class ManualInspectionDiagnostic:
    """
    Diagnostic produced while inspecting BAMS source.
    """

    severity: str
    message: str
    line: int | None = None
    column: int | None = None


@dataclasses.dataclass(frozen=True)
class ManualSourceRange:
    """
    Source range occupied by a BAMS step declaration.
    """

    start_offset: int
    end_offset: int
    start_line: int
    start_column: int
    end_line: int
    end_column: int


@dataclasses.dataclass(frozen=True)
class ManualBrickReferenceInspection:
    """
    Materialized-brick reference found in a BAMS step.
    """

    syntax: str
    raw_value: str
    resolved: bool
    library_id: str | None = None
    asset_id: str | None = None
    set_id: str | None = None
    alias: str | None = None
    message: str | None = None


@dataclasses.dataclass(frozen=True)
class ManualStepMetadata:
    """
    Derived non-runtime metadata for one BAMS step.
    """

    statement_count: int
    assignments: tuple[str, ...]
    functions: tuple[str, ...]
    variables: tuple[str, ...]
    special_references: tuple[str, ...]
    brick_references: tuple[ManualBrickReferenceInspection, ...]

    def __post_init__(self) -> None:
        object.__setattr__(self, "assignments", tuple(self.assignments))
        object.__setattr__(self, "functions", tuple(self.functions))
        object.__setattr__(self, "variables", tuple(self.variables))
        object.__setattr__(
            self,
            "special_references",
            tuple(self.special_references),
        )
        object.__setattr__(self, "brick_references", tuple(self.brick_references))


@dataclasses.dataclass(frozen=True)
class ManualStepPreviewInspection:
    """
    Preview state for one inspected BAMS step.
    """

    status: str = "not-implemented"
    preview_url: str | None = None
    message: str = "Step previews are not implemented yet."


@dataclasses.dataclass(frozen=True)
class ManualStepInspection:
    """
    Inspected BAMS step DTO.
    """

    key: str
    index: int
    label: str
    name: str | None
    line: int
    source_range: ManualSourceRange
    statements: tuple[str, ...]
    metadata: ManualStepMetadata | None
    preview: ManualStepPreviewInspection = dataclasses.field(
        default_factory=ManualStepPreviewInspection
    )

    def __post_init__(self) -> None:
        object.__setattr__(self, "statements", tuple(self.statements))


@dataclasses.dataclass(frozen=True)
class ManualInspectionResult:
    """
    Result of inspecting BAMS manual source.
    """

    source: str
    status: str
    content: str
    steps: tuple[ManualStepInspection, ...]
    diagnostics: tuple[ManualInspectionDiagnostic, ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(self, "steps", tuple(self.steps))
        object.__setattr__(self, "diagnostics", tuple(self.diagnostics))


class ManualScriptInspector:
    """
    Inspects BAMS scripts for editor-facing structure and metadata.
    """

    def __init__(self, project: Project) -> None:
        self._project = project
        self._resolver = ProjectAssetResolver(project)

    def inspect(self, spec: ManualInspectionSpec) -> ManualInspectionResult:
        """
        Inspect one BAMS script source string.
        """
        scanned_steps = _scan_step_sources(spec.content)
        try:
            document = LarkManualDslParser().parse(spec.content)
            executable_document = executable_manual_document(document)
        except (ManualDslParseError, ManualMetadataError) as exc:
            return ManualInspectionResult(
                source="backend",
                status="error",
                content=spec.content,
                steps=tuple(
                    _scanned_step_result(index, scanned_step)
                    for index, scanned_step in enumerate(scanned_steps)
                ),
                diagnostics=(_parse_error_diagnostic(exc),),
            )

        parsed_steps = executable_document.steps
        policy_errors = tuple(
            ManualInspectionDiagnostic(item.severity, item.message)
            for item in manual_policy_diagnostics(document, self._project.policies)
        )
        return ManualInspectionResult(
            source="backend",
            status="error" if policy_errors else "ready",
            content=spec.content,
            steps=tuple(
                self._step_result(index, step, scanned_steps, spec.current_set_id)
                for index, step in enumerate(parsed_steps)
            ),
            diagnostics=_document_diagnostics(document, scanned_steps) + policy_errors,
        )

    def _step_result(
        self,
        index: int,
        step: StepBlock,
        scanned_steps: tuple[_ScannedStep, ...],
        current_set_id: str | None,
    ) -> ManualStepInspection:
        scanned = (
            scanned_steps[index]
            if index < len(scanned_steps)
            else _fallback_scanned_step(index, step)
        )
        label = step.name or scanned.label
        return ManualStepInspection(
            key=_step_key(step.name, scanned.line),
            index=index,
            label=label,
            name=step.name,
            line=scanned.line,
            source_range=scanned.source_range,
            statements=scanned.statements,
            metadata=self._step_metadata(step, current_set_id),
        )

    def _step_metadata(
        self,
        step: StepBlock,
        current_set_id: str | None,
    ) -> ManualStepMetadata:
        collector = _ManualStepMetadataCollector(
            self._project,
            self._resolver,
            current_set_id,
        )
        collector.collect_step(step)
        return collector.metadata(statement_count=len(step.statements))


class _ManualStepMetadataCollector:
    def __init__(
        self,
        project: Project,
        resolver: ProjectAssetResolver,
        current_set_id: str | None,
    ) -> None:
        self._project = project
        self._resolver = resolver
        self._current_set_id = current_set_id
        self._assignments: list[str] = []
        self._functions: list[str] = []
        self._variables: list[str] = []
        self._special_references: list[str] = []
        self._brick_references: list[ManualBrickReferenceInspection] = []

    def collect_step(self, step: StepBlock) -> None:
        for statement in step.statements:
            self._collect_node(statement)

    def metadata(self, *, statement_count: int) -> ManualStepMetadata:
        return ManualStepMetadata(
            statement_count=statement_count,
            assignments=tuple(_ordered_unique(self._assignments)),
            functions=tuple(_ordered_unique(self._functions)),
            variables=tuple(_ordered_unique(self._variables)),
            special_references=tuple(_ordered_unique(self._special_references)),
            brick_references=tuple(self._brick_references),
        )

    def _collect_node(self, node: ManualDslNode) -> None:
        if isinstance(node, AssignmentStatement):
            self._assignments.append(node.target)
            self._collect_expression(node.value)
        elif isinstance(node, ExpressionStatement):
            self._collect_expression(node.expression)
        elif isinstance(node, SubassemblyBindingsStatement):
            self._collect_expression(node.subject)
            for binding in node.bindings:
                self._collect_node(binding)
        elif isinstance(node, ReferenceExpression):
            self._brick_references.append(self._brick_reference(node))
        elif isinstance(node, Expression):
            self._collect_expression(node)

    def _collect_expression(self, expression: Expression) -> None:
        if isinstance(expression, FunctionCallExpression):
            self._functions.append(expression.name)
            for argument in expression.arguments:
                if isinstance(argument, PositionalArgument):
                    self._collect_expression(argument.value)
                elif isinstance(argument, KeywordArgument):
                    self._collect_expression(argument.value)
        elif isinstance(expression, VariableReferenceExpression):
            self._variables.append(expression.name)
        elif isinstance(expression, SpecialReferenceExpression):
            self._special_references.append(expression.name)
        elif isinstance(expression, ReferenceExpression):
            self._brick_references.append(self._brick_reference(expression))
        else:
            for child in _dataclass_children(expression):
                if isinstance(child, Expression):
                    self._collect_expression(child)

    def _brick_reference(
        self,
        expression: ReferenceExpression,
    ) -> ManualBrickReferenceInspection:
        if isinstance(expression, IdReferenceExpression):
            return self._global_brick_reference(expression.value)
        if isinstance(expression, LocalAliasReferenceExpression):
            if self._current_set_id is None:
                return ManualBrickReferenceInspection(
                    syntax="local-alias",
                    raw_value=f"${expression.alias}",
                    resolved=False,
                    alias=expression.alias,
                    message=(
                        "Set-local aliases need set context before they can resolve."
                    ),
                )
            return self._set_alias_reference(
                self._current_set_id,
                expression.alias,
                syntax="local-alias",
                raw_value=f"${expression.alias}",
            )
        if isinstance(expression, SetAliasReferenceExpression):
            return self._set_alias_reference(expression.set_id, expression.alias)
        return ManualBrickReferenceInspection(
            syntax="unknown",
            raw_value=str(expression),
            resolved=False,
            message=f"Unsupported reference {type(expression).__name__}",
        )

    def _global_brick_reference(
        self,
        value: str,
    ) -> ManualBrickReferenceInspection:
        try:
            resolved = self._resolver.resolve_materialized_brick(value)
        except Exception as exc:
            return ManualBrickReferenceInspection(
                syntax="global",
                raw_value=f"$${value}",
                resolved=False,
                asset_id=value,
                message=str(exc),
            )
        return _resolved_brick_reference("global", f"$${value}", resolved)

    def _set_alias_reference(
        self,
        set_id: str,
        alias: str,
        *,
        syntax: str = "set-alias",
        raw_value: str | None = None,
    ) -> ManualBrickReferenceInspection:
        raw_value = raw_value or f"${set_id}.{alias}"
        for brick_set in self._project.sets:
            if brick_set.id.value != set_id:
                continue
            for brick in brick_set.bricks:
                if brick.alias.value == alias:
                    try:
                        resolved = self._resolver.resolve_materialized_brick(
                            brick.materialized_brick_id
                        )
                    except Exception as exc:
                        return ManualBrickReferenceInspection(
                            syntax=syntax,
                            raw_value=raw_value,
                            resolved=False,
                            set_id=set_id,
                            alias=alias,
                            asset_id=brick.materialized_brick_id,
                            message=str(exc),
                        )
                    return _resolved_brick_reference(
                        syntax,
                        raw_value,
                        resolved,
                        set_id=set_id,
                        alias=alias,
                    )
            break
        return ManualBrickReferenceInspection(
            syntax=syntax,
            raw_value=raw_value,
            resolved=False,
            set_id=set_id,
            alias=alias,
            message=f"Unknown brick alias {set_id}.{alias}",
        )


@dataclasses.dataclass(frozen=True)
class _ScannedStep:
    name: str | None
    label: str
    line: int
    source_range: ManualSourceRange
    body: str
    statements: tuple[str, ...]


_STEP_PATTERN = re.compile(
    r"(^|\n)[ \t]*(?:([A-Za-z_][A-Za-z0-9_]*)[ \t]*=[ \t]*)?step[ \t]*\{",
)


def _scan_step_sources(content: str) -> tuple[_ScannedStep, ...]:
    steps: list[_ScannedStep] = []
    for match in _STEP_PATTERN.finditer(content):
        start = match.start() + (1 if match.group(1) else 0)
        open_brace = content.find("{", start)
        close_brace = _find_matching_brace(content, open_brace)
        end = close_brace + 1 if close_brace >= 0 else match.end()
        source_range = _source_range(content, start, end)
        name = match.group(2)
        label = name or f"Step {len(steps) + 1}"
        body = content[start:end]
        steps.append(
            _ScannedStep(
                name=name,
                label=label,
                line=source_range.start_line,
                source_range=source_range,
                body=body,
                statements=_step_statement_lines(body),
            )
        )
    return tuple(steps)


def _find_matching_brace(content: str, open_brace: int) -> int:
    if open_brace < 0:
        return -1

    depth = 0
    quote: str | None = None
    escaped = False
    index = open_brace
    while index < len(content):
        character = content[index]
        if quote is not None:
            if escaped:
                escaped = False
            elif character == "\\":
                escaped = True
            elif character == quote:
                quote = None
            index += 1
            continue
        if character == "#":
            next_newline = content.find("\n", index)
            if next_newline < 0:
                return -1
            index = next_newline + 1
            continue
        if character in {'"', "'"}:
            quote = character
        elif character == "{":
            depth += 1
        elif character == "}":
            depth -= 1
            if depth == 0:
                return index
        index += 1
    return -1


def _source_range(content: str, start: int, end: int) -> ManualSourceRange:
    start_line, start_column = _line_column(content, start)
    end_line, end_column = _line_column(content, end)
    return ManualSourceRange(
        start_offset=start,
        end_offset=end,
        start_line=start_line,
        start_column=start_column,
        end_line=end_line,
        end_column=end_column,
    )


def _line_column(content: str, offset: int) -> tuple[int, int]:
    line = content.count("\n", 0, offset) + 1
    last_newline = content.rfind("\n", 0, offset)
    column = offset + 1 if last_newline < 0 else offset - last_newline
    return line, column


def _step_statement_lines(body: str) -> tuple[str, ...]:
    statements: list[str] = []
    for line in body.splitlines():
        stripped = line.strip()
        if (
            not stripped
            or stripped in {"{", "}"}
            or stripped.startswith("#")
            or re.search(r"(^|=\s*)step\s*\{$", stripped)
        ):
            continue
        statements.append(stripped)
    return tuple(statements)


def _scanned_step_result(index: int, scanned: _ScannedStep) -> ManualStepInspection:
    return ManualStepInspection(
        key=_step_key(scanned.name, scanned.line),
        index=index,
        label=scanned.label,
        name=scanned.name,
        line=scanned.line,
        source_range=scanned.source_range,
        statements=scanned.statements,
        metadata=None,
    )


def _fallback_scanned_step(index: int, step: StepBlock) -> _ScannedStep:
    line = index + 1
    label = step.name or f"Step {index + 1}"
    return _ScannedStep(
        name=step.name,
        label=label,
        line=line,
        source_range=ManualSourceRange(0, 0, line, 1, line, 1),
        body="",
        statements=(),
    )


def _step_key(name: str | None, line: int) -> str:
    return f"named:{name}" if name else f"anonymous:{line}"


def _parse_error_diagnostic(exc: Exception) -> ManualInspectionDiagnostic:
    cause = exc.__cause__
    detail = str(cause) if cause is not None else str(exc)
    message = "Could not parse manual DSL source"
    if detail:
        message = f"{message}: {detail.splitlines()[0]}"
    return ManualInspectionDiagnostic(
        severity="error",
        message=message,
        line=getattr(cause, "line", None),
        column=getattr(cause, "column", None),
    )


def _document_diagnostics(
    document: ManualDslDocument,
    scanned_steps: tuple[_ScannedStep, ...],
) -> tuple[ManualInspectionDiagnostic, ...]:
    diagnostics: list[ManualInspectionDiagnostic] = []
    if len(document.steps) != len(scanned_steps):
        diagnostics.append(
            ManualInspectionDiagnostic(
                severity="warning",
                message=(
                    "Parsed step count does not match the source-range scanner; "
                    "some editor ranges may be approximate."
                ),
            )
        )
    return tuple(diagnostics)


def _resolved_brick_reference(
    syntax: str,
    raw_value: str,
    resolved: ResolvedMaterializedBrickReference,
    *,
    set_id: str | None = None,
    alias: str | None = None,
) -> ManualBrickReferenceInspection:
    return ManualBrickReferenceInspection(
        syntax=syntax,
        raw_value=raw_value,
        resolved=True,
        library_id=resolved.library_reference_id.value,
        asset_id=resolved.materialized_brick_id.value,
        set_id=set_id,
        alias=alias,
    )


def _dataclass_children(value: object) -> Iterable[object]:
    if not dataclasses.is_dataclass(value):
        return ()
    return (getattr(value, field.name) for field in dataclasses.fields(value))


def _ordered_unique(values: Iterable[str]) -> tuple[str, ...]:
    result: list[str] = []
    for value in values:
        if value not in result:
            result.append(value)
    return tuple(result)
