from typing import Any

from marshmallow import Schema, ValidationError, fields, post_load

from bricklib.expression.primitives.base import Expression, Unit
from bricklib.expression.primitives.formula import Formula
from bricklib.expression.primitives.function_call import FunctionCall
from bricklib.expression.primitives.number import Number
from bricklib.expression.primitives.variable import VariableName, VariableReference
from bricklib.serialization.schemas.base import DataclassSchema, TaggedDataclassSchema


class UnitField(fields.Field):
    def _serialize(self, value: Unit, attr: str, obj: Any, **kwargs: Any) -> str:
        if not isinstance(value, Unit):
            raise ValidationError("Expected Unit")

        return value.name

    def _deserialize(
        self,
        value: Any,
        attr: str | None,
        data: Any,
        **kwargs: Any,
    ) -> Unit:
        if isinstance(value, Unit):
            return value

        if isinstance(value, str):
            try:
                return Unit[value]
            except KeyError:
                pass

        if isinstance(value, int):
            try:
                return Unit(value)
            except ValueError:
                pass

        raise ValidationError(f"Unknown unit {value!r}")


class ExpressionSchema(fields.Field):
    _dump_schemas: dict[type[Expression], type[Schema]] = {}
    _load_schemas: dict[str, type[Schema]] = {}

    def _serialize(self, value: Expression, attr: str, obj: Any, **kwargs: Any) -> Any:
        for expression_type, schema_type in self._dump_schemas.items():
            if isinstance(value, expression_type):
                return schema_type().dump(value)

        raise ValidationError(f"Unsupported expression type {type(value).__name__}")

    def _deserialize(
        self,
        value: Any,
        attr: str | None,
        data: Any,
        **kwargs: Any,
    ) -> Expression:
        if not isinstance(value, dict):
            raise ValidationError("Expected expression object")

        expression_type = value.get("type")
        try:
            schema_type = self._load_schemas[expression_type]
        except KeyError:
            raise ValidationError(
                f"Unsupported expression type {expression_type!r}"
            ) from None

        return schema_type().load(value)


class VariableNameSchema(DataclassSchema):
    dataclass_type = VariableName

    name = fields.String(required=True)


class NumberSchema(TaggedDataclassSchema):
    dataclass_type = Number

    type = fields.Constant("number", dump_only=True)
    value = fields.Decimal(required=True, as_string=True, places=None)
    unit = UnitField(required=True)


class VariableReferenceSchema(TaggedDataclassSchema):
    dataclass_type = VariableReference

    type = fields.Constant("variable_reference", dump_only=True)
    variable = fields.Nested(VariableNameSchema, required=True)


class FunctionCallSchema(TaggedDataclassSchema):
    dataclass_type = FunctionCall

    type = fields.Constant("function_call", dump_only=True)
    function_name = fields.String(required=True)
    arguments = fields.List(ExpressionSchema(), required=True)

    @post_load
    def make_dataclass(self, data: dict[str, Any], **kwargs: Any) -> FunctionCall:
        data["arguments"] = tuple(data["arguments"])
        return FunctionCall(**data)


class FormulaSchema(TaggedDataclassSchema):
    dataclass_type = Formula

    type = fields.Constant("formula", dump_only=True)
    body = fields.String(required=True)


ExpressionSchema._dump_schemas = {
    Number: NumberSchema,
    VariableReference: VariableReferenceSchema,
    FunctionCall: FunctionCallSchema,
    Formula: FormulaSchema,
}
ExpressionSchema._load_schemas = {
    "number": NumberSchema,
    "variable_reference": VariableReferenceSchema,
    "function_call": FunctionCallSchema,
    "formula": FormulaSchema,
}
