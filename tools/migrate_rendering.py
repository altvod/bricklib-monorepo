"""Plan or apply the v2 migration to a project and its linked library files."""

import argparse
import tempfile
from pathlib import Path

import yaml

from bricklib_workspace.project.studio import (
    EXPORT,
    PREVIEW,
    config_references,
    parse_config,
)


def read(path):
    data = yaml.safe_load(path.read_text())
    if not isinstance(data, dict):
        raise ValueError(f"Expected a mapping in {path}")
    return data


def plan(root, mapping=None):
    """Return all changes together. Never infer a context from an asset name."""
    libraries = [
        (root / item["path"]).resolve()
        for item in read(root / "project.yaml")["libraries"]
    ]
    ids = {}
    changes = {}
    linked_scenes = False
    roles = set()
    for library in libraries:
        for kind in (
            "scene-preset",
            "renderer-preset",
            "camera-preset",
            "lighting-preset",
        ):
            for path in sorted((library / (kind + "s")).rglob("*")):
                if path.suffix not in (".yaml", ".yml") or not path.is_file():
                    continue
                data = read(path)
                key = kind, data["id"]
                if key in ids:
                    raise ValueError(f"Ambiguous {key!r}")
                ids[key] = path
                if kind != "scene-preset":
                    continue
                linked = PREVIEW in data or EXPORT in data
                preview = data.pop(PREVIEW, None)
                roles.add((preview, data.pop(EXPORT, None) or preview))
                if linked:
                    linked_scenes = True
                    changes[path] = data
    for preview, export in roles:
        for ref in (preview, export):
            if ref is not None and ("renderer-preset", ref) not in ids:
                raise ValueError(f"Unknown renderer {ref!r}")
    for name in ("studio", "cli"):
        path = root / (name + ".yaml")
        data = read(path) if path.exists() else {"version": 1}
        parse_config(yaml.safe_dump(data), cli=name == "cli")
        original = yaml.safe_dump(data)
        data["version"] = 2
        for group, values in (mapping or {}).items():
            for field, value in values.items():
                data.setdefault(group, {}).setdefault(field, value)
        if linked_scenes:
            for field, values in zip(
                (PREVIEW, EXPORT), zip(*roles, strict=True), strict=True
            ):
                choices = set(values)
                if len(choices) > 1 and field not in data.get("defaults", {}):
                    raise ValueError(
                        f"{path}: conflicting {field}: {choices}. "
                        "Supply --mapping with defaults and context choices."
                    )
                if len(choices) == 1 and None not in choices:
                    data.setdefault("defaults", {}).setdefault(field, choices.pop())
        parse_config(yaml.safe_dump(data), cli=name == "cli")
        for field, kind, value in config_references(data):
            if (kind, value) not in ids:
                raise ValueError(f"{path} {field}: unknown {kind} {value!r}")
        if yaml.safe_dump(data) != original:
            changes[path] = data
    return changes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path)
    parser.add_argument("--mapping", type=Path)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    changes = plan(args.project, read(args.mapping) if args.mapping else None)
    for path, data in changes.items():
        print(path)
        if path.name in ("studio.yaml", "cli.yaml"):
            print(yaml.safe_dump(data, sort_keys=False))
    if args.apply:
        # Publish configuration before removing the old asset references.
        for path, data in reversed(changes.items()):
            with tempfile.NamedTemporaryFile(
                mode="w", dir=path.parent, delete=False
            ) as out:
                yaml.safe_dump(data, out, sort_keys=False)
            staged = Path(out.name)
            staged.chmod(path.stat().st_mode if path.exists() else 0o644)
            staged.replace(path)


if __name__ == "__main__":
    main()
