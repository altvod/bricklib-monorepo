"""Lossless edits over original BAMS offsets, including normalized separators."""

from __future__ import annotations

import re
from functools import lru_cache

from lark import Tree

from bricklib_manuals.dsl.parser.lark.parser import LarkManualDslParser


@lru_cache(maxsize=1)
def parser():
    return LarkManualDslParser()


def identifier(value):
    if (
        not isinstance(value, str)
        or not re.fullmatch(r"[a-zA-Z_]\w*", value, re.ASCII)
        or value in {"step", "id", "multi_connect", "multi_enact"}
    ):
        raise ValueError(f"Invalid BAMS name {value!r}")
    return value


def unique(name, used):
    candidate = name
    i = 1
    while candidate in used:
        i += 1
        candidate = f"{name}_{i}"
    return candidate


class ManualSource:
    """Parse once and apply non-overlapping edits against this exact revision."""

    def __init__(self, source):
        self.text = source
        self.nl = "\r\n" if "\r\n" in source else "\n"
        self.document, self.tree, self.positions = parser().parse_with_positions(source)
        self.steps = [
            node
            for node in self.tree.children
            if node.data in ("named_step", "anonymous_step")
        ]
        self.names = {
            str(t)
            for t in self.tree.scan_values(
                lambda t: getattr(t, "type", None) == "IDENTIFIER"
            )
        }

    def span(self, node):
        location = node.meta if isinstance(node, Tree) else node
        return self.positions[location.start_pos], self.positions[
            location.end_pos - 1
        ] + 1

    def fragment(self, node):
        start, end = self.span(node)
        return self.text[start:end]

    def statements(self, index):
        block = self.steps[index].children[-1]
        return block.children[0].children if block.children else []

    def apply(self, edits):
        text = self.text
        limit = len(text)
        for start, end, replacement in sorted(edits, reverse=True):
            if end > limit:
                raise ValueError("Overlapping source edits")
            text = text[:start] + replacement + text[end:]
            limit = start
        return text

    def append(self, index, lines):
        block = self.steps[index].children[-1]
        pos = self.span(block)[1] - 1
        statements = self.statements(index)
        indent = "    "
        if statements:
            first = self.span(statements[0])[0]
            prefix = self.text[self.text.rfind("\n", 0, first) + 1 : first]
            if prefix.isspace():
                indent = prefix
        line = (self.nl + indent).join(lines)
        start = self.text.rfind("\n", 0, pos) + 1
        if not self.text[start:pos].strip():
            return start, start, indent + line + self.nl
        return pos, pos, self.nl + indent + line + self.nl

    def insert(self, index, name, lines):
        pos = (
            self.span(self.steps[index])[0]
            if index < len(self.steps)
            else len(self.text)
        )
        separator = self.nl + "    "
        body = separator.join(lines)
        text = f"{identifier(name)} = step {{{separator}{body}{self.nl}}}"
        if pos == len(self.text):
            return (
                pos,
                pos,
                self.nl * (1 if self.text.endswith("\n") else 2) + text + self.nl,
            )
        return pos, pos, text + self.nl * 2

    def remove(self, node):
        start, end = self.span(node)
        if "#" in self.text[start:end]:
            raise ValueError(
                "Remove this commented statement in Source to preserve its notes"
            )
        separator = re.match(r"[ \t]*;", self.text[end:])
        if separator:
            end += separator.end()
        return start, end, ""

    def rename(self, index, name, local=None):
        """Rename unambiguous step and local references, declining shadowed scopes."""
        identifier(name)
        step = self.steps[index]
        if local is None and step.data == "anonymous_step":
            if name in self.names:
                raise ValueError("Name already present in this manual")
            pos = self.span(step)[0]
            return self.apply([(pos, pos, name + " = ")])
        old = local or str(step.children[0])
        if old == name:
            return self.text
        if name in self.names:
            raise ValueError("Name already present in this manual")
        if local:
            assignments = [
                s
                for s in self.statements(index)
                if s.data == "assignment" and str(s.children[0]) == local
            ]
            if len(assignments) != 1 or step.data == "anonymous_step":
                raise ValueError("Name the step first or rename in Source")
            targets = [assignments[0].children[0]]
            for node in step.find_data("variable_reference"):
                if node.children[0] == old:
                    if self.span(node)[0] < self.span(assignments[0])[1]:
                        raise ValueError("Ambiguous binding. Rename in Source")
                    targets.append(node.children[0])
            for node in self.tree.find_data("attribute_expression"):
                subject, key = node.children
                if key == old:
                    if self.fragment(subject) != str(step.children[0]):
                        raise ValueError(
                            "Indirect references require renaming in Source"
                        )
                    targets.append(key)
        else:
            targets = [step.children[0]]
            for node in self.tree.find_data("variable_reference"):
                if node.children[0] == old:
                    targets.append(node.children[0])
        if any(
            s.children[0] == old and s.children[0] is not targets[0]
            for s in self.tree.find_data("assignment")
        ):
            if not local or any(
                s.children[0] == old and s.children[0] is not targets[0]
                for s in step.find_data("assignment")
            ):
                raise ValueError("Shadowed name. Rename in Source")
        return self.apply([(*self.span(t), name) for t in targets])

    def description(self, node):
        """Describe common actions without changing the editable source."""
        for call in node.find_data("function_call"):
            name = call.children[0]
            args = call.children[1].children if len(call.children) > 1 else []
            values = [self.fragment(arg) for arg in args]
            target = str(node.children[0]) if node.data == "assignment" else ""
            if name in ("connect", "enact") and len(values) >= 2:
                verb = "Connect" if name == "connect" else "Enact"
                return f"{verb} {values[1]} → {values[0]}"
            if name == "new_subassembly" and values:
                return f"Start {target or 'subassembly'} with {values[0]}"
            if name == "rotate" and len(values) >= 3:
                return f"Rotate {values[0]} · {values[-1]}"
            if name == "repeat" and values:
                return f"Repeat {values[0]} × {values[1] if len(values) > 1 else 1}"
            if name == "allocate" and values:
                return f"Allocate {target} · " + ", ".join(values)
            if name == "continue_all_enactments":
                return "Continue all enactments"
            if name == "continue_enactment" and values:
                return f"Continue {values[0]}"
            if name in ("exhausted", "assert_exhausted"):
                return "Check buffer empty"
        return self.fragment(node)

    def controls(self, node):
        """Expose editable tokens without reprinting a multiline expression."""
        result = []
        for port in node.find_data("port_reference"):
            result.append(("Port", port.children[-1]))
        for call in node.find_data("function_call"):
            if call.children[0] in ("discrete_rotation", "continuous_rotation"):
                for kind in ("integer_literal", "formula_literal"):
                    for value in call.find_data(kind):
                        result.append(("Rotation", value))
        return sorted(result, key=lambda item: self.span(item[1]))

    def remove_action(self, index, node):
        edits = [self.remove(node)]
        name = self.document.steps[index].name
        # Only reclaim a scalar allocation if it feeds this action alone.
        parts = name + "_parts" if name else None
        for call in node.find_data("function_call"):
            if call.children[0] not in ("new_subassembly", "connect", "enact"):
                continue
            args = call.children[1].children
            arg = args[0 if call.children[0] == "new_subassembly" else 1].children[-1]
            if arg.data == "port_reference":
                arg = arg.children[0]
            if arg.data == "variable_reference":
                key = arg.children[0]
                statements = self.statements(index)
                position = statements.index(node)
                if not position:
                    continue
                candidates = [statements[position - 1]]
                references = self.steps[index].find_data("variable_reference")
                if sum(t.children[0] == key for t in references) != 1:
                    continue
                if any(
                    t.children[1] == key
                    for t in self.tree.find_data("attribute_expression")
                ):
                    continue
            elif (
                arg.data == "attribute_expression"
                and index
                and parts
                and self.document.steps[index - 1].name == parts
                and self.fragment(arg.children[0]) == parts
            ):
                key = arg.children[1]
                candidates = self.statements(index - 1)
                if (
                    sum(
                        self.fragment(t) == self.fragment(arg)
                        for t in self.tree.find_data("attribute_expression")
                    )
                    != 1
                ):
                    continue
            else:
                continue
            for stmt in candidates:
                if stmt.data != "assignment" or stmt.children[0] != key:
                    continue
                value = stmt.children[1]
                if (
                    value.data == "function_call"
                    and value.children[0] == "allocate"
                    and len(value.children[1].children) == 1
                    and "#" not in self.fragment(stmt)
                ):
                    edits.append(self.remove(stmt))
        return self.apply(edits)

    def change(self, index, action):
        statements = self.statements(index)
        number = action["statement"]
        if not 0 <= number < len(statements):
            raise ValueError("Unknown statement")
        node = statements[number]
        if action["type"] == "remove":
            return self.remove_action(index, node)
        if action["type"] == "adjust":
            edits = []
            for (label, token), value in zip(
                self.controls(node), action["values"], strict=True
            ):
                if label == "Port" and not re.fullmatch(
                    r"[a-zA-Z_][a-zA-Z0-9_-]*", value
                ):
                    raise ValueError("Invalid port")
                if label == "Rotation":
                    if token.data == "integer_literal":
                        value = str(int(value))
                    elif not re.fullmatch(r'"[^"\\]*"', value):
                        raise ValueError("Enter a quoted angle formula")
                edits.append((*self.span(token), value))
            return self.apply(edits)
        if action["type"] == "rename-local":
            if node.data != "assignment":
                raise ValueError("Select an assignment")
            return self.rename(index, action["name"], str(node.children[0]))
        if action["type"] == "edit":
            replacement = action["statement_text"]
            if "#" in self.fragment(node):
                raise ValueError("Edit this commented expression in Source")
            parsed = ManualSource("step {" + self.nl + replacement + self.nl + "}")
            if len(parsed.tree.children) != 1 or len(parsed.statements(0)) != 1:
                raise ValueError("Enter one statement")
            return self.apply([(*self.span(node), replacement)])
        raise ValueError("Unknown change")
