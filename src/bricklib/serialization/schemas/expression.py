from typing import Any

from marshmallow import ValidationError, fields

from bricklib.formula.formula import Formula
from bricklib.formula.variable import VariableName


class FormulaField(fields.Field):
    """
    Marshmallow field for serializing only formula expressions.
    """

    def _serialize(self, value: Formula, attr: str, obj: Any, **kwargs: Any) -> str:
        if not isinstance(value, Formula):
            raise ValidationError("Only Formula expressions can be serialized")

        return value.body

    def _deserialize(
        self,
        value: Any,
        attr: str | None,
        data: Any,
        **kwargs: Any,
    ) -> Formula:
        if not isinstance(value, str):
            raise ValidationError("Expected formula string")

        return Formula(value)


class VariableNameSchema(fields.Field):
    """
    Marshmallow field for variable names.
    """

    def _serialize(
        self,
        value: VariableName,
        attr: str,
        obj: Any,
        **kwargs: Any,
    ) -> str:
        if not isinstance(value, VariableName):
            raise ValidationError(f"Expected VariableName, got {type(value).__name__}")
        return value.name

    def _deserialize(
        self,
        value: Any,
        attr: str | None,
        data: Any,
        **kwargs: Any,
    ) -> VariableName:
        if not isinstance(value, str):
            raise ValidationError("Expected variable name string")
        return VariableName(value)
