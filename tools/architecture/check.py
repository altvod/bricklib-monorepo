"""Check workspace ownership, declared dependencies, and runtime import cycles."""

import ast
import graphlib
import re
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


ID_TYPES = {
    cls.name
    for name in ("asset_library", "project")
    for cls in ast.parse(
        (ROOT / f"src/python/libs/core/src/bricklib_core/ids/{name}.py").read_bytes()
    ).body
    if isinstance(cls, ast.ClassDef)
}
REFERENCE = re.compile(
    r"(?:asset|library|project|material|geometry|materialized_brick|manual|document|"
    r"composition|video|set|scene|camera|lighting|preset|style|profile|"
    r"\w+_(?:preset|style|profile|geometry|port|primitive|format|template))_id$"
)


def check_identifiers(tree, path):
    """Reject literal asset identities in production code."""

    def literal(node):
        if isinstance(node, ast.Constant):
            return isinstance(node.value, str) and bool(node.value)
        if isinstance(node, ast.JoinedStr):
            # A dot joining two IDs is the qualified reference syntax.
            return any(
                isinstance(part, ast.Constant) and part.value != "."
                for part in node.values
            )
        if isinstance(node, ast.IfExp):
            return literal(node.body) or literal(node.orelse)
        if isinstance(node, ast.BoolOp):
            return any(map(literal, node.values))
        return (
            isinstance(node, ast.BinOp)
            and isinstance(node.op, ast.Add)
            and (literal(node.left) or literal(node.right))
        )

    def reference(node):
        if isinstance(node, ast.Subscript):
            return getattr(node.slice, "value", "")
        if isinstance(node, ast.Attribute) and node.attr == "value":
            return reference(node.value)
        return getattr(node, "attr", getattr(node, "id", ""))

    for node in ast.walk(tree):
        pairs = []
        if isinstance(node, ast.Call):
            name = reference(node.func)
            if name in ID_TYPES | {"AssetRef", "LibraryRef", "ProjectRef"}:
                if node.args and (name != "AssetRef" or len(node.args) == 3):
                    pairs.append(("asset_id", node.args[-1]))
                pairs.extend(
                    ("asset_id", kw.value)
                    for kw in node.keywords
                    if kw.arg in {"value", "id"}
                )
            if isinstance(node.func, ast.Attribute) and name in {
                "startswith",
                "endswith",
            }:
                pairs.extend((reference(node.func.value), arg) for arg in node.args)
            pairs.extend((kw.arg, kw.value) for kw in node.keywords)
        elif isinstance(node, ast.Dict):
            pairs.extend(
                (getattr(key, "value", None), value)
                for key, value in zip(node.keys, node.values, strict=True)
            )
        elif isinstance(node, ast.Compare):
            for other in node.comparators:
                pairs.extend(
                    [(reference(node.left), other), (reference(other), node.left)]
                )
        elif isinstance(node, ast.Assign):
            pairs.extend((reference(target), node.value) for target in node.targets)
        elif isinstance(node, ast.AnnAssign):
            pairs.append((reference(node.target), node.value))
        elif isinstance(node, ast.arguments):
            for arg, default in zip(node.kwonlyargs, node.kw_defaults, strict=True):
                if REFERENCE.fullmatch(arg.arg) and literal(default):
                    raise ValueError(f"{path}:{arg.lineno}: literal reference default")
            for arg, default in zip(
                reversed(node.posonlyargs + node.args),
                reversed(node.defaults),
                strict=False,
            ):
                if REFERENCE.fullmatch(arg.arg) and literal(default):
                    raise ValueError(f"{path}:{arg.lineno}: literal reference default")
        for key, value in pairs:
            if isinstance(key, str) and REFERENCE.fullmatch(key) and literal(value):
                raise ValueError(f"{path}:{node.lineno}: literal reference for {key}")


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
        check_identifiers(tree, path)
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
                if (
                    module.startswith("bricklib_application.scattering.")
                    and target.startswith("bricklib_")
                    and not target.startswith(
                        (
                            "bricklib_application.scattering.",
                            "bricklib_core.orchestration.",
                        )
                    )
                    and target != "bricklib_application.scattering"
                ):
                    raise ValueError(f"{path}: scattering cannot depend on {target}")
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
