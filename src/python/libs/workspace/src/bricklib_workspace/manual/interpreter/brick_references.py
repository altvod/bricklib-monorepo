from __future__ import annotations

import dataclasses
import enum
from collections.abc import Mapping
from types import MappingProxyType

from bricklib_core.ids.asset_library import MaterializedBrickId
from bricklib_core.models.asset_reference import MaterializedBrickAssetReference
from bricklib_manuals.dsl.ast import (
    IdReferenceExpression,
    LocalAliasReferenceExpression,
    ReferenceExpression,
    SetAliasReferenceExpression,
)
from bricklib_workspace.project.asset_resolver import ProjectAssetResolver


class ManualBrickReferenceMode(enum.Enum):
    """
    Controls which BAMS brick reference syntaxes may be used.
    """

    GLOBAL = "global"
    SET = "set"
    MIXED = "mixed"


class ManualBrickReferenceError(Exception):
    """
    Raised when a BAMS brick reference cannot be resolved.
    """


@dataclasses.dataclass(frozen=True)
class ManualSetBrickReferences:
    """
    Set-local alias table used by the manual interpreter.
    """

    set_id: str
    aliases: Mapping[str, str]

    def __post_init__(self) -> None:
        if not self.set_id:
            raise ValueError("Manual set reference ID cannot be empty")

        object.__setattr__(self, "aliases", MappingProxyType(dict(self.aliases)))


@dataclasses.dataclass(frozen=True)
class ManualBrickReferenceResolver:
    """
    Resolves BAMS brick references to materialized brick asset references.
    """

    asset_resolver: ProjectAssetResolver | None = None
    mode: ManualBrickReferenceMode = ManualBrickReferenceMode.GLOBAL
    current_set_id: str | None = None
    sets: Mapping[str, ManualSetBrickReferences] = dataclasses.field(
        default_factory=dict
    )

    def __post_init__(self) -> None:
        object.__setattr__(self, "sets", MappingProxyType(dict(self.sets)))

    def resolve(
        self,
        expression: ReferenceExpression,
    ) -> MaterializedBrickAssetReference:
        """
        Resolve one parsed BAMS brick reference expression.
        """
        if isinstance(expression, IdReferenceExpression):
            return self._resolve_global(expression.value)

        if isinstance(expression, LocalAliasReferenceExpression):
            return self._resolve_local_alias(expression.alias)

        if isinstance(expression, SetAliasReferenceExpression):
            return self._resolve_set_alias(expression.set_id, expression.alias)

        raise ManualBrickReferenceError(
            f"Unsupported brick reference {type(expression).__name__}"
        )

    def _resolve_global(self, value: str) -> MaterializedBrickAssetReference:
        if self.mode == ManualBrickReferenceMode.SET:
            raise ManualBrickReferenceError("Global brick references are disabled")

        if self.asset_resolver is None:
            return MaterializedBrickId(value)

        return self.asset_resolver.resolve_materialized_brick(value)

    def _resolve_local_alias(self, alias: str) -> MaterializedBrickAssetReference:
        if self.mode == ManualBrickReferenceMode.GLOBAL:
            raise ManualBrickReferenceError("Set-local brick aliases are disabled")

        if self.current_set_id is None:
            raise ManualBrickReferenceError("No current brick set is configured")

        return self._resolve_alias(self.current_set_id, alias)

    def _resolve_set_alias(
        self, set_id: str, alias: str
    ) -> MaterializedBrickAssetReference:
        if self.mode == ManualBrickReferenceMode.GLOBAL:
            raise ManualBrickReferenceError("Set brick aliases are disabled")
        if self.mode == ManualBrickReferenceMode.SET:
            raise ManualBrickReferenceError(
                "Set-qualified aliases are disabled outside mixed mode"
            )

        return self._resolve_alias(set_id, alias)

    def _resolve_alias(
        self, set_id: str, alias: str
    ) -> MaterializedBrickAssetReference:
        try:
            reference = self.sets[set_id].aliases[alias]
        except KeyError:
            raise ManualBrickReferenceError(
                f"Unknown brick alias {set_id}.{alias}"
            ) from None

        if self.asset_resolver is None:
            return MaterializedBrickId(reference)

        return self.asset_resolver.resolve_materialized_brick(reference)
