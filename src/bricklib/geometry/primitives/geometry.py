from __future__ import annotations

import dataclasses
from collections.abc import Mapping, Sequence
from typing import Any, TypeVar

from bricklib.expression.primitives.base import Expression

ATTRIBUTE_TV = TypeVar("ATTRIBUTE_TV")
GEOMETRY_TV = TypeVar("GEO_TV", bound="Geometry")


@dataclasses.dataclass(frozen=True)
class Geometry:
    def _get_nested_attributes_of_type(
        self, requested_type: type[ATTRIBUTE_TV]
    ) -> dict[str, ATTRIBUTE_TV]:
        nested_attributes: dict[str, ATTRIBUTE_TV] = {}

        def collect(value: Any, path: str) -> None:
            if isinstance(value, requested_type):
                nested_attributes[path] = value
                return

            if dataclasses.is_dataclass(value):
                for field in dataclasses.fields(value):
                    collect(getattr(value, field.name), f"{path}.{field.name}")
                return

            if isinstance(value, Mapping):
                for key, item in value.items():
                    collect(item, f"{path}[{key!r}]")
                return

            if isinstance(value, Sequence) and not isinstance(
                value, str | bytes | bytearray
            ):
                for index, item in enumerate(value):
                    collect(item, f"{path}[{index}]")

        for field in dataclasses.fields(self):
            collect(getattr(self, field.name), field.name)

        return nested_attributes

    def get_nested_geometries(self) -> dict[str, Geometry]:
        """
        Return a dict of nested `Geometry` objects.
        :return: dict with attribute/field names as keys
            and the respective instances as values
        """
        return self._get_nested_attributes_of_type(Geometry)

    def get_nested_expressions(self) -> dict[str, Expression]:
        """
        Return a dict of nested `Expression` objects.
        :return: dict with attribute/field names as keys
            and the respective instances as values
        """
        return self._get_nested_attributes_of_type(Expression)

    def is_evaluated(self) -> bool:
        """
        Check if all expressions in this geometry are evaluated.
        This includes all nested geometries.
        :return: True is all expressions are evaluated, False otherwise
        """
        return all(
            expression.is_evaluated()
            for expression in self.get_nested_expressions().values()
        ) and all(
            geometry.is_evaluated()
            for geometry in self.get_nested_geometries().values()
        )

    def copy(self: GEOMETRY_TV, **kwargs: Any) -> GEOMETRY_TV:
        """
        Make a copy of this geometry.
        :param kwargs: the fields to replace
        :return: a copy with replace fields
        """
        return dataclasses.replace(self, **kwargs)
