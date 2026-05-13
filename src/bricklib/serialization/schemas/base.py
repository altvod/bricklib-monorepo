from typing import Any

from marshmallow import EXCLUDE, Schema, post_load


class DataclassSchema(Schema):
    dataclass_type: type

    @post_load
    def make_dataclass(self, data: dict[str, Any], **_: Any) -> Any:
        return self.dataclass_type(**data)


class TaggedDataclassSchema(DataclassSchema):
    class Meta:
        unknown = EXCLUDE
