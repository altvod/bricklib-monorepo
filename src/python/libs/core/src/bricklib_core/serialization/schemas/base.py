from typing import Any

from marshmallow import EXCLUDE, Schema, post_load


class DataclassSchema(Schema):
    """
    Base Marshmallow schema that loads data into a configured dataclass type.
    """

    dataclass_type: type

    @post_load
    def make_dataclass(self, data: dict[str, Any], **_: Any) -> Any:
        return self.dataclass_type(**data)


class TaggedDataclassSchema(DataclassSchema):
    """
    Dataclass schema that ignores tag fields during deserialization.
    """

    class Meta:
        """
        Marshmallow options for tagged dataclass schemas.
        """

        unknown = EXCLUDE
