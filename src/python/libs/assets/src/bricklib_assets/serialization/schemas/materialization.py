from typing import Any

from marshmallow import Schema, ValidationError, fields

from bricklib_assets.asset_library.materialization import (
    Materialization,
    MultiMaterial,
    SingleMaterial,
)
from bricklib_core.serialization.schemas.base import (
    DataclassSchema,
    TaggedDataclassSchema,
)
from bricklib_core.serialization.schemas.ids import MaterialIdSchema


class SingleMaterialSchema(TaggedDataclassSchema):
    """
    Marshmallow schema for single-material brick materialization.
    """

    dataclass_type = SingleMaterial

    type = fields.Constant("single", dump_only=True)
    material_id = MaterialIdSchema(required=True)


class MaterializedPartSchema(DataclassSchema):
    """
    Marshmallow schema for a named materialized part.
    """

    dataclass_type = MultiMaterial.MaterializedPart

    part_id = fields.String(required=True)
    material_id = MaterialIdSchema(required=True)


class MultiMaterialSchema(TaggedDataclassSchema):
    """
    Marshmallow schema for multi-material brick materialization.
    """

    dataclass_type = MultiMaterial

    type = fields.Constant("multi", dump_only=True)
    materialized_parts = fields.List(
        fields.Nested(MaterializedPartSchema), required=True
    )


class MaterializationSchema(fields.Field):
    """
    Polymorphic field for materialization strategies.
    """

    _dump_schemas: dict[type[Materialization], type[Schema]] = {
        SingleMaterial: SingleMaterialSchema,
        MultiMaterial: MultiMaterialSchema,
    }
    _load_schemas = {
        "single": SingleMaterialSchema,
        "multi": MultiMaterialSchema,
    }

    def _serialize(
        self, value: Materialization, attr: str, obj: Any, **kwargs: Any
    ) -> Any:
        for materialization_type, schema_type in self._dump_schemas.items():
            if isinstance(value, materialization_type):
                return schema_type().dump(value)

        raise ValidationError(
            f"Unsupported materialization type {type(value).__name__}"
        )

    def _deserialize(
        self,
        value: Any,
        attr: str | None,
        data: Any,
        **kwargs: Any,
    ) -> Materialization:
        if not isinstance(value, dict):
            raise ValidationError("Expected materialization object")

        materialization_type = value.get("type")
        try:
            schema_type = self._load_schemas[materialization_type]
        except KeyError:
            raise ValidationError(
                f"Unsupported materialization type {materialization_type!r}"
            ) from None

        return schema_type().load(value)
