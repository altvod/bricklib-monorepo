from __future__ import annotations

import dataclasses
import re

from bricklib_core.ids.project import ManualId
from bricklib_manuals.dsl.ast import (
    AssignmentStatement,
    FunctionArgument,
    GlobalAssignment,
    IdReferenceExpression,
    ManualDslDocument,
    ManualDslNode,
    StepBlock,
    VariableReferenceExpression,
)

_MANUAL_ID_TARGET = "id"
_MANUAL_ID_DECLARATION_RE = re.compile(r"^id\s*=\s*\$\$([A-Za-z0-9_:-]+)\s*;?\s*$")


class ManualMetadataError(ValueError):
    """
    Raised when a BAMS manual metadata declaration is invalid.
    """


def extract_manual_id_from_source(source: str) -> ManualId:
    """
    Extract the manual ID declaration from the first meaningful source line.
    """
    for line in source.splitlines():
        candidate = _strip_line_comment(line).strip()
        if not candidate:
            continue
        match = _MANUAL_ID_DECLARATION_RE.match(candidate)
        if match is None:
            raise ManualMetadataError(
                "Manual scripts must start with an 'id = $$manual-id' declaration"
            )
        return ManualId(match.group(1))

    raise ManualMetadataError(
        "Manual scripts must start with an 'id = $$manual-id' declaration"
    )


def manual_id_from_document(document: ManualDslDocument) -> ManualId:
    """
    Return the manual ID declared by the first document item.
    """
    declaration = _manual_id_declaration(document)
    return ManualId(declaration.value.value)


def executable_manual_document(document: ManualDslDocument) -> ManualDslDocument:
    """
    Return a manual document with metadata stripped and reserved-ID usage checked.
    """
    _manual_id_declaration(document)
    items = document.items[1:]
    for item in items:
        _validate_no_reserved_id_usage(item)
    return ManualDslDocument(items)


def _manual_id_declaration(document: ManualDslDocument) -> GlobalAssignment:
    if not document.items:
        raise ManualMetadataError(
            "Manual scripts must start with an 'id = $$manual-id' declaration"
        )
    first = document.items[0]
    if not isinstance(first, GlobalAssignment) or first.target != _MANUAL_ID_TARGET:
        raise ManualMetadataError(
            "Manual scripts must start with an 'id = $$manual-id' declaration"
        )
    if not isinstance(first.value, IdReferenceExpression):
        raise ManualMetadataError("Manual IDs must be declared as 'id = $$manual-id'")
    ManualId(first.value.value)
    return first


def _validate_no_reserved_id_usage(node: ManualDslNode | FunctionArgument) -> None:
    if isinstance(node, GlobalAssignment) and node.target == _MANUAL_ID_TARGET:
        raise ManualMetadataError("Manual ID can only be assigned once")
    if isinstance(node, AssignmentStatement) and node.target == _MANUAL_ID_TARGET:
        raise ManualMetadataError("'id' is reserved for manual metadata")
    if isinstance(node, StepBlock) and node.name == _MANUAL_ID_TARGET:
        raise ManualMetadataError("'id' is reserved for manual metadata")
    if isinstance(node, VariableReferenceExpression) and node.name == _MANUAL_ID_TARGET:
        raise ManualMetadataError("'id' cannot be referenced inside a manual")
    if (
        isinstance(node, FunctionArgument)
        and getattr(node, "name", None) == _MANUAL_ID_TARGET
    ):
        raise ManualMetadataError("'id' is reserved for manual metadata")

    if not dataclasses.is_dataclass(node):
        return
    for field in dataclasses.fields(node):
        value = getattr(node, field.name)
        _validate_child(value)


def _validate_child(value) -> None:
    if isinstance(value, (ManualDslNode, FunctionArgument)):
        _validate_no_reserved_id_usage(value)
        return
    if isinstance(value, tuple):
        for item in value:
            _validate_child(item)


def _strip_line_comment(line: str) -> str:
    return line.split("#", 1)[0]
