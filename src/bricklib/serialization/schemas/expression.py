from typing import Any

from marshmallow import ValidationError, fields

from bricklib.expression.primitives.formula import Formula
from bricklib.expression.primitives.variable import VariableName
from bricklib.serialization.schemas.base import DataclassSchema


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


class VariableNameSchema(DataclassSchema):
    """
    Marshmallow schema for variable names.
    """

    dataclass_type = VariableName

    name = fields.String(required=True)
