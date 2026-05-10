from __future__ import annotations

import abc
import dataclasses
from typing import Callable, TypeVar, Any

from bricklib.expression.expression import Expression, Number


GEOMETRY_TV = TypeVar("GEO_TV", bound="Geometry")


@dataclasses.dataclass(frozen=True)
class Geometry(abc.ABC):
    def get_nested_geometries(self) -> dict[str, Geometry]:
        """
        Return a dict of nested `Geometry` objects.
        :return: dict with attribute/field names as keys and the respective instances as values
        """
        raise NotImplementedError("TODO: Implement me!")

    def get_nested_expressions(self) -> dict[str, Expression]:
        """
        Return a dict of nested `Expression` objects.
        :return: dict with attribute/field names as keys and the respective instances as values
        """
        raise NotImplementedError("TODO: Implement me!")

    def copy(self: GEOMETRY_TV, **kwargs: Any) -> GEOMETRY_TV:
        """
        Make a copy of this geometry.
        :param kwargs: the fields to replace
        :return: a copy with replace fields
        """
        return dataclasses.replace(self, **kwargs)
