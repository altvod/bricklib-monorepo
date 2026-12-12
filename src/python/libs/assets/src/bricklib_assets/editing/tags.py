from __future__ import annotations

import yaml


def source_with_tags(source: str, tags: list[str] | tuple[str, ...]) -> str:
    """
    Return YAML source with its top-level tags field replaced.
    """
    normalized_tags = tuple(tags)
    document = yaml.compose(source)
    if document is None:
        raise ValueError("Updated content is empty")
    if not isinstance(document, yaml.MappingNode):
        raise ValueError("Updated content must be a YAML object")

    tags_span = _top_level_key_span(document, "tags")
    replacement = _tags_block(normalized_tags)
    if tags_span is not None:
        return _replace_source_span(source, tags_span, replacement)

    insert_at = _top_level_insert_index(document, "id")
    return _insert_source_block(source, insert_at, replacement)


def _top_level_key_span(
    document: yaml.MappingNode,
    key: str,
) -> tuple[int, int] | None:
    for key_node, value_node in document.value:
        if key_node.value == key:
            return key_node.start_mark.index, value_node.end_mark.index
    return None


def _top_level_insert_index(document: yaml.MappingNode, after_key: str) -> int:
    for key_node, value_node in document.value:
        if key_node.value == after_key:
            return value_node.end_mark.index
    return 0


def _replace_source_span(
    source: str,
    span: tuple[int, int],
    replacement: str,
) -> str:
    start, end = span
    suffix_separator = (
        "" if end >= len(source) or source[end : end + 1] == "\n" else "\n"
    )
    return f"{source[:start]}{replacement}{suffix_separator}{source[end:]}"


def _insert_source_block(source: str, index: int, block: str) -> str:
    if not source:
        return f"{block}\n"
    if index <= 0:
        suffix = "" if source.startswith("\n") else "\n"
        return f"{block}{suffix}{source}"
    prefix_separator = "" if source[index - 1 : index] == "\n" else "\n"
    suffix_separator = "" if source[index : index + 1] == "\n" else "\n"
    return (
        f"{source[:index]}{prefix_separator}{block}{suffix_separator}{source[index:]}"
    )


def _tags_block(tags: tuple[str, ...]) -> str:
    if not tags:
        return "tags: []"
    return "tags:\n" + "\n".join(f"  - {tag}" for tag in tags)
