from __future__ import annotations

import dataclasses
from typing import Any, TypeVar

from bricklib.expression.base import Expression

GEOMETRY_TV = TypeVar("GEO_TV", bound="Geometry")


@dataclasses.dataclass(frozen=True)
class Geometry:
    def get_nested_geometries(self) -> dict[str, Geometry]:
        """
        Return a dict of nested `Geometry` objects.
        :return: dict with attribute/field names as keys
            and the respective instances as values
        """
        raise NotImplementedError("TODO: Implement me!")

    def get_nested_expressions(self) -> dict[str, Expression]:
        """
        Return a dict of nested `Expression` objects.
        :return: dict with attribute/field names as keys
            and the respective instances as values
        """
        raise NotImplementedError("TODO: Implement me!")

    def is_evaluated(self):
        """
        Check if all expressions in this geometry are evaluated.
        This includes all nested geometries.
        :return: True is all expressions are evaluated, False otherwise
        """
        raise NotImplementedError("TODO: Implement me!")

    def copy(self: GEOMETRY_TV, **kwargs: Any) -> GEOMETRY_TV:
        """
        Make a copy of this geometry.
        :param kwargs: the fields to replace
        :return: a copy with replace fields
        """
        return dataclasses.replace(self, **kwargs)
