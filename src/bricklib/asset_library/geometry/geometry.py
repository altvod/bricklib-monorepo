from __future__ import annotations

import abc
import dataclasses
from collections.abc import Callable, Mapping, Sequence
from typing import Any, TypeVar

RAW_GEOMETRY_TV = TypeVar("RAW_GEOMETRY_TV", bound="RawGeometry")


@dataclasses.dataclass(frozen=True)
class RawGeometry(abc.ABC):
    """
    Base class for formula-based geometry definitions.
    """

    @abc.abstractmethod
    def __init__(self) -> None:
        """
        Initialize a raw geometry object.
        """

    def get_nested_geometries(self) -> list[RawGeometry]:
        """
        Return nested raw geometry objects.
        """
        nested_geometries: list[RawGeometry] = []

        def collect(value: Any) -> None:
            if isinstance(value, RawGeometry):
                nested_geometries.append(value)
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

        return nested_geometries

    def apply_to_nested_geometries(
        self: RAW_GEOMETRY_TV,
        func: Callable[[RawGeometry], RawGeometry],
    ) -> RAW_GEOMETRY_TV:
        """
        Apply a function to nested raw geometry objects.
        """

        def apply(value: Any) -> Any:
            if isinstance(value, RawGeometry):
                return func(value)

            if dataclasses.is_dataclass(value):
                return dataclasses.replace(
                    value,
                    **{
                        field.name: apply(getattr(value, field.name))
                        for field in dataclasses.fields(value)
                    },
                )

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

    def copy(self: RAW_GEOMETRY_TV, **kwargs: Any) -> RAW_GEOMETRY_TV:
        """
        Make a copy of this raw geometry object.
        """
        return dataclasses.replace(self, **kwargs)
