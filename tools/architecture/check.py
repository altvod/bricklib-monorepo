"""Check workspace ownership, declared dependencies, and runtime import cycles."""

import ast
import graphlib
import re
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def check_python():
    root = ROOT / "src/python"
    packages = {}
    apps = set()
    modules = {}
    for manifest in root.glob("*/*/pyproject.toml"):
        project = tomllib.loads(manifest.read_text())["project"]
        key = project["name"].replace("-", "_")
        if manifest.parents[1].name == "apps":
            apps.add(key)
        packages[key] = {
            d.replace("-", "_")
            for d in project["dependencies"]
            if d.startswith("bricklib-")
        }
        folder = manifest.parent / "src"
        if not (folder / key / "__init__.py").exists():
            raise ValueError(f"{manifest}: missing package {key}")
        for path in (folder / key).rglob("*.py"):
            modules[".".join(path.relative_to(folder).with_suffix("").parts)] = path
    graphlib.TopologicalSorter(packages).prepare()
    runtime = {}
    for name, deps in packages.items():
        if deps & apps or deps - packages.keys():
            raise ValueError(
                f"{name}: illegal dependency {deps & apps | (deps - packages.keys())}"
            )
    for module, path in modules.items():
        owner = module.split(".")[0]
        tree = ast.parse(path.read_bytes())
        annotations = {
            x
            for n in ast.walk(tree)
            if isinstance(n, ast.If) and ast.unparse(n.test) == "TYPE_CHECKING"
            for x in ast.walk(n)
        }
        runtime[module] = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom):
                if node.level:
                    raise ValueError(f"{path}: use absolute workspace imports")
                imports = [node.module]
            elif isinstance(node, ast.Import):
                imports = [a.name for a in node.names]
            else:
                continue
            for target in imports:
                dep = target.split(".")[0]
                if (
                    dep.startswith("bricklib_")
                    and dep != owner
                    and dep not in packages[owner]
                ):
                    raise ValueError(f"{path}: undeclared dependency {dep}")
                if target in modules and node not in annotations:
                    runtime[module].add(target)
    graphlib.TopologicalSorter(runtime).prepare()
    print(f"Checked {len(packages)} Python packages and {len(modules)} modules")


def check_studio():
    root = ROOT / "src/typescript/apps/studio/src"
    graph = {}
    for path in root.rglob("*"):
        if path.suffix not in (".js", ".ts"):
            continue
        imports = re.findall(
            r"""(?:from\s+|import\s*)["'](\.[^"']+)["']""", path.read_text()
        )
        graph[path] = {(path.parent / name).resolve() for name in imports}
        for target in graph[path]:
            if not target.is_file() or not target.is_relative_to(root):
                raise ValueError(f"{path}: invalid import {target}")
    graphlib.TopologicalSorter(graph).prepare()
    print(f"Checked {len(graph)} Studio modules")


if __name__ == "__main__":
    check_python()
    check_studio()
