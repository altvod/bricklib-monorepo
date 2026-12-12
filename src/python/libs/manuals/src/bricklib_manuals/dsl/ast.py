from __future__ import annotations

import abc
import dataclasses

from bricklib_expressions.evaluation.nodes import FormulaSourceSpan


class ManualDslNode(abc.ABC):
    """
    Base class for manual DSL syntax tree nodes.
    """

    @abc.abstractmethod
    def __init__(self) -> None:
        """
        Initialize a manual DSL syntax tree node.
        """


@dataclasses.dataclass(frozen=True)
class ManualDslDocument(ManualDslNode):
    """
    Parsed manual DSL document containing ordered document items.
    """

    items: tuple[DocumentItem, ...]

    def __post_init__(self) -> None:
        object.__setattr__(self, "items", tuple(self.items))
        if not self.items:
            raise ValueError("Manual DSL document must contain at least one step")

    @property
    def steps(self) -> tuple[StepBlock, ...]:
        """
        Return the step blocks contained in this document.
        """
        return tuple(item for item in self.items if isinstance(item, StepBlock))


class DocumentItem(ManualDslNode):
    """
    Base class for ordered top-level manual DSL items.
    """


@dataclasses.dataclass(frozen=True)
class StepBlock(DocumentItem):
    """
    Parsed manual DSL step block with optional assigned name.
    """

    name: str | None
    statements: tuple[Statement, ...] = ()

    def __post_init__(self) -> None:
        if self.name == "":
            raise ValueError("Manual DSL step name cannot be empty")
        object.__setattr__(self, "statements", tuple(self.statements))


class Statement(ManualDslNode):
    """
    Base class for statements inside a manual DSL step block.
    """


@dataclasses.dataclass(frozen=True)
class AssignmentStatement(Statement):
    """
    Statement assigning an expression value to a step-local variable.
    """

    target: str
    value: Expression

    def __post_init__(self) -> None:
        if not self.target:
            raise ValueError("Manual DSL assignment target cannot be empty")


@dataclasses.dataclass(frozen=True)
class GlobalAssignment(DocumentItem):
    """
    Top-level alias assignment evaluated between manual steps.
    """

    target: str
    value: Expression

    def __post_init__(self) -> None:
        if not self.target:
            raise ValueError("Manual DSL global assignment target cannot be empty")


@dataclasses.dataclass(frozen=True)
class SubassemblyBindingsStatement(Statement):
    """
    Assign persistent local brick names to a subassembly.
    """

    subject: Expression
    bindings: tuple[AssignmentStatement, ...]

    def __post_init__(self) -> None:
        object.__setattr__(self, "bindings", tuple(self.bindings))
        if not self.bindings:
            raise ValueError("Subassembly bindings cannot be empty")


@dataclasses.dataclass(frozen=True)
class ExpressionStatement(Statement):
    """
    Statement evaluating one expression for its action side effect.
    """

    expression: Expression


class Expression(ManualDslNode):
    """
    Base class for manual DSL expressions.
    """


@dataclasses.dataclass(frozen=True)
class VariableReferenceExpression(Expression):
    """
    Expression referencing a regular variable in the current DSL scope.
    """

    name: str

    def __post_init__(self) -> None:
        if not self.name:
            raise ValueError("Manual DSL variable name cannot be empty")


@dataclasses.dataclass(frozen=True)
class SpecialReferenceExpression(Expression):
    """
    Expression referencing a built-in dotted DSL variable such as .last.
    """

    name: str

    def __post_init__(self) -> None:
        if not self.name:
            raise ValueError("Manual DSL special reference name cannot be empty")


class ReferenceExpression(Expression):
    """
    Base class for BAMS asset reference expressions.
    """


@dataclasses.dataclass(frozen=True)
class IdReferenceExpression(ReferenceExpression):
    """
    Expression referencing an asset by ID with $$ syntax.
    """

    value: str
    source_span: FormulaSourceSpan | None = dataclasses.field(
        default=None,
        compare=False,
    )

    def __post_init__(self) -> None:
        if not self.value:
            raise ValueError("Manual DSL ID reference cannot be empty")


@dataclasses.dataclass(frozen=True)
class LocalAliasReferenceExpression(ReferenceExpression):
    """
    Expression referencing a local alias with $ syntax.
    """

    alias: str
    source_span: FormulaSourceSpan | None = dataclasses.field(
        default=None,
        compare=False,
    )

    def __post_init__(self) -> None:
        if not self.alias:
            raise ValueError("Manual DSL local alias cannot be empty")


@dataclasses.dataclass(frozen=True)
class SetAliasReferenceExpression(ReferenceExpression):
    """
    Expression referencing an alias from an explicit set.
    """

    set_id: str
    alias: str
    source_span: FormulaSourceSpan | None = dataclasses.field(
        default=None,
        compare=False,
    )

    def __post_init__(self) -> None:
        if not self.set_id:
            raise ValueError("Manual DSL set reference set ID cannot be empty")
        if not self.alias:
            raise ValueError("Manual DSL set alias cannot be empty")


@dataclasses.dataclass(frozen=True)
class FormulaLiteralExpression(Expression):
    """
    Expression holding raw formula source from a quoted DSL literal.
    """

    source: str


@dataclasses.dataclass(frozen=True)
class StringLiteralExpression(Expression):
    """
    Expression holding raw string text from a single-quoted DSL literal.
    """

    value: str


@dataclasses.dataclass(frozen=True)
class IntegerLiteralExpression(Expression):
    """
    Expression holding an integer literal.
    """

    value: int


@dataclasses.dataclass(frozen=True)
class FunctionCallExpression(Expression):
    """
    Expression calling one built-in or future user-defined DSL function.
    """

    name: str
    arguments: tuple[FunctionArgument, ...] = ()

    def __post_init__(self) -> None:
        if not self.name:
            raise ValueError("Manual DSL function name cannot be empty")
        object.__setattr__(self, "arguments", tuple(self.arguments))


@dataclasses.dataclass(frozen=True)
class MethodCallExpression(Expression):
    """
    Expression calling a named method on another expression value.
    """

    subject: Expression
    name: str
    arguments: tuple[FunctionArgument, ...] = ()

    def __post_init__(self) -> None:
        if not self.name:
            raise ValueError("Manual DSL method name cannot be empty")
        object.__setattr__(self, "arguments", tuple(self.arguments))


@dataclasses.dataclass(frozen=True)
class ArrayLiteralExpression(Expression):
    """
    Expression containing an ordered non-empty sequence of values.
    """

    items: tuple[Expression, ...]

    def __post_init__(self) -> None:
        object.__setattr__(self, "items", tuple(self.items))
        if not self.items:
            raise ValueError("Manual DSL array literal cannot be empty")


@dataclasses.dataclass(frozen=True)
class ConcatExpression(Expression):
    """
    Expression concatenating ordered sequence values.
    """

    terms: tuple[Expression, ...]

    def __post_init__(self) -> None:
        object.__setattr__(self, "terms", tuple(self.terms))
        if len(self.terms) < 2:
            raise ValueError("Manual DSL concatenation requires at least two terms")


@dataclasses.dataclass(frozen=True)
class MultiConnectionBlockExpression(Expression):
    """
    Expression grouping connection or enactment calls into one multi operation.
    """

    kind: str
    statements: tuple[Statement, ...] = ()

    def __post_init__(self) -> None:
        if self.kind not in {"connect", "enact"}:
            raise ValueError("Unknown multi connection block kind")
        object.__setattr__(self, "statements", tuple(self.statements))
        if not self.statements:
            raise ValueError("Multi connection block cannot be empty")


class FunctionArgument(ManualDslNode):
    """
    Base class for positional and keyword manual DSL function arguments.
    """


@dataclasses.dataclass(frozen=True)
class PositionalArgument(FunctionArgument):
    """
    Positional argument in a manual DSL function call.
    """

    value: Expression


@dataclasses.dataclass(frozen=True)
class KeywordArgument(FunctionArgument):
    """
    Keyword argument in a manual DSL function call.
    """

    name: str
    value: Expression

    def __post_init__(self) -> None:
        if not self.name:
            raise ValueError("Manual DSL keyword argument name cannot be empty")


@dataclasses.dataclass(frozen=True)
class IndexExpression(Expression):
    """
    Expression indexing into another expression with an integer index.
    """

    subject: Expression
    index: int


@dataclasses.dataclass(frozen=True)
class AttributeExpression(Expression):
    """
    Expression selecting a named attribute from another expression.
    """

    subject: Expression
    attribute: str

    def __post_init__(self) -> None:
        if not self.attribute:
            raise ValueError("Manual DSL attribute name cannot be empty")


@dataclasses.dataclass(frozen=True)
class PortReferenceExpression(Expression):
    """
    Expression selecting a connection port from a brick-valued expression.
    """

    subject: Expression
    port_name: str

    def __post_init__(self) -> None:
        if not self.port_name:
            raise ValueError("Manual DSL port name cannot be empty")
