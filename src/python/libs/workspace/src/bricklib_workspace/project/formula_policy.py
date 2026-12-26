import dataclasses
from collections.abc import Iterator
from pathlib import Path

from bricklib_assets.asset_library.model import AssetLibrary
from bricklib_assets.editing.model import AssetEditDiagnostic
from bricklib_assets.evaluation.geometry_evaluator import GeometryEvaluator
from bricklib_core.exc import EvaluationError
from bricklib_core.formula.formula import Formula
from bricklib_expressions.evaluation.nodes import contains_distance_literal
from bricklib_expressions.evaluation.parser.lark.parser import LarkFormulaParser
from bricklib_manuals.dsl.ast import FormulaLiteralExpression, ManualDslDocument
from bricklib_manuals.dsl.errors import ManualDslParseError
from bricklib_manuals.dsl.parser.lark.parser import LarkManualDslParser
from bricklib_workspace.project.formula_evaluator import ProjectFormulaEvaluator
from bricklib_workspace.project.model.policies import ProjectPolicies
from bricklib_workspace.project.model.project import Project


def iter_formula_fields(value: object, path: str = "") -> Iterator[tuple[str, Formula]]:
    """Walk authored formula fields, excluding derived indexes and metadata."""
    if isinstance(value, Formula):
        yield path, value
    elif isinstance(value, FormulaLiteralExpression):
        yield path, Formula(value.source)
    elif dataclasses.is_dataclass(value) and not isinstance(value, type):
        for field in dataclasses.fields(value):
            if field.init and field.name != "source_filename":
                key = f"{path}.{field.name}" if path else field.name
                yield from iter_formula_fields(getattr(value, field.name), key)
    elif isinstance(value, tuple | list):
        for index, item in enumerate(value):
            yield from iter_formula_fields(item, f"{path}[{index}]")


def _check_fields(
    value: object, path: str, parser: LarkFormulaParser
) -> Iterator[AssetEditDiagnostic]:
    for key, formula in iter_formula_fields(value, path):
        try:
            node = parser.parse(formula)
        except EvaluationError as exc:
            yield AssetEditDiagnostic("error", f"{key}: {exc}", key)
            continue
        if contains_distance_literal(node):
            yield AssetEditDiagnostic(
                "error",
                f"{key}: distance literal in {formula.body!r} violates "
                "policies.distance_literals (variables-only). Define the distance "
                "in a variable or use unitless 0 for a zero offset.",
                key,
            )


def library_policy_diagnostics(
    library: AssetLibrary, policies: ProjectPolicies, library_id: str
) -> Iterator[AssetEditDiagnostic]:
    """Check each authored collection in its original library namespace."""
    parser = None
    for field in dataclasses.fields(library):
        if not field.init or policies.allows_distance_literals(field.name):
            continue
        parser = parser or LarkFormulaParser()
        for asset in getattr(library, field.name):
            yield from _check_fields(
                asset, f"{library_id}.{field.name}[{asset.id.value}]", parser
            )


def manual_policy_diagnostics(
    document: ManualDslDocument, policies: ProjectPolicies, path: str = "bams"
) -> Iterator[AssetEditDiagnostic]:
    """Check even unused assignments while ignoring comments and string literals."""
    if not policies.allows_distance_literals("bams"):
        yield from _check_fields(document, path, LarkFormulaParser())


def project_policy_diagnostics(
    project: Project, root: Path
) -> Iterator[AssetEditDiagnostic]:
    """Validate linked libraries and both project and set manuals."""
    for library in project.asset_libraries:
        yield from library_policy_diagnostics(
            library.library, project.policies, library.reference.id.value
        )
    # Validate even unused geometries, including formulas that resolve to zero.
    evaluator = GeometryEvaluator(
        ProjectFormulaEvaluator(project.asset_library.variable_definitions)
    )
    for geometry in project.asset_library.brick_geometries:
        if geometry.print_direction is not None:
            try:
                evaluator.model_reference(geometry)
            except (EvaluationError, ValueError, ArithmeticError) as exc:
                path = f"{geometry.id.value}.print_direction"
                yield AssetEditDiagnostic("error", f"{path}: {exc}", field_path=path)
    yield from manual_source_diagnostics(project, root, project.policies)


def manual_source_diagnostics(
    project: Project, root: Path, policies: ProjectPolicies
) -> Iterator[AssetEditDiagnostic]:
    """Check all manual sources against the current or proposed project rules."""
    if policies.allows_distance_literals("bams"):
        return
    parser = LarkManualDslParser()
    for owner in (project, *project.sets):
        for manual in owner.manuals:
            try:
                document = parser.parse(
                    (root / manual.path).read_text(encoding="utf-8")
                )
            except ManualDslParseError as exc:
                yield AssetEditDiagnostic(
                    "error", f"{manual.path}: {exc}", str(manual.path)
                )
                continue
            yield from manual_policy_diagnostics(document, policies, str(manual.path))
