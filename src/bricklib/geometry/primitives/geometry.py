from __future__ import annotations

import abc
import dataclasses
from collections.abc import Callable, Mapping, Sequence
from typing import Any, TypeVar

from bricklib.expression.primitives.base import Expression

ATTRIBUTE_TV = TypeVar("ATTRIBUTE_TV")
GEOMETRY_TV = TypeVar("GEOMETRY_TV", bound="Geometry")


@dataclasses.dataclass(frozen=True)
class Geometry(abc.ABC):
    """
    Base class for geometry objects containing nested geometry or expressions.
    """

    @abc.abstractmethod
    def __init__(self) -> None:
        """
        Initialize a geometry object.
        """

    def _get_nested_attributes_of_type(
        self, requested_type: type[ATTRIBUTE_TV]
    ) -> list[ATTRIBUTE_TV]:
        nested_attributes: list[ATTRIBUTE_TV] = []

        def collect(value: Any) -> None:
            if isinstance(value, requested_type):
                nested_attributes.append(value)
                return

            if dataclasses.is_dataclass(value):
                for field in dataclasses.fields(value):
                    collect(getattr(value, field.name))
                return

            if isinstance(value, Mapping):
                for item in value.values():
                    collect(item)
                return

            if isinstance(value, Sequence) and not isinstance(
                value, str | bytes | bytearray
            ):
                for item in value:
                    collect(item)

        for field in dataclasses.fields(self):
            collect(getattr(self, field.name))

        return nested_attributes

    def get_nested_geometries(self) -> list[Geometry]:
        """
        Return a list of nested `Geometry` objects.
        :return: list of the respective instances
        """
        return self._get_nested_attributes_of_type(Geometry)

    def get_nested_expressions(self) -> list[Expression]:
        """
        Return a list of nested `Expression` objects.
        :return: list of the respective instances
        """
        return self._get_nested_attributes_of_type(Expression)

    def is_evaluated(self) -> bool:
        """
        Check if all expressions in this geometry are evaluated.
        This includes all nested geometries.
        :return: True is all expressions are evaluated, False otherwise
        """
        return all(
            expression.is_evaluated() for expression in self.get_nested_expressions()
        ) and all(geometry.is_evaluated() for geometry in self.get_nested_geometries())

    def apply_to_nested_geometries(
        self: GEOMETRY_TV, func: Callable[[Geometry], Geometry]
    ) -> GEOMETRY_TV:
        """
        Apply the given function to all nested `Geometry` objects.
        :return: a copy of this `Geometry` object with updated nested geometries
        """
        return self._apply_to_nested_attributes_of_type(Geometry, func)

    def apply_to_nested_expressions(
        self: GEOMETRY_TV, func: Callable[[Expression], Expression]
    ) -> GEOMETRY_TV:
        """
        Apply the given function to all nested `Expression` objects.
        :return: a copy of this `Geometry` object with updated nested expressions
        """
        return self._apply_to_nested_attributes_of_type(Expression, func)

    def _apply_to_nested_attributes_of_type(
        self: GEOMETRY_TV,
        requested_type: type[ATTRIBUTE_TV],
        func: Callable[[ATTRIBUTE_TV], ATTRIBUTE_TV],
    ) -> GEOMETRY_TV:
        def apply(value: Any) -> Any:
            if isinstance(value, requested_type):
                return func(value)

            if dataclasses.is_dataclass(value):
                field_updates = {
                    field.name: apply(getattr(value, field.name))
                    for field in dataclasses.fields(value)
                }

                if isinstance(value, Geometry):
                    return value.copy(**field_updates)

                return dataclasses.replace(value, **field_updates)

            if isinstance(value, Mapping):
                return type(value)((key, apply(item)) for key, item in value.items())

            if isinstance(value, Sequence) and not isinstance(
                value, str | bytes | bytearray
            ):
                items = [apply(item) for item in value]
                if isinstance(value, tuple):
                    return tuple(items)

                return type(value)(items)

            return value

        return self.copy(
            **{
                field.name: apply(getattr(self, field.name))
                for field in dataclasses.fields(self)
            }
        )

    def copy(self: GEOMETRY_TV, **kwargs: Any) -> GEOMETRY_TV:
        """
        Make a copy of this geometry.
        :param kwargs: the fields to replace
        :return: a copy with replace fields
        """
        return dataclasses.replace(self, **kwargs)
