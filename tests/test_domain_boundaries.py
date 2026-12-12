import ast
import unittest
from pathlib import Path

_SOURCE_ROOT = Path(__file__).resolve().parents[1] / "src" / "bricklib"


class DomainBoundariesTest(unittest.TestCase):
    def test_assembly_domain_does_not_import_asset_library_or_rendering(self) -> None:
        forbidden_imports = (
            "bricklib.asset_library",
            "bricklib.converters",
            "bricklib.project",
            "bricklib.rendering",
        )

        self.assertEqual(
            _find_forbidden_imports(_SOURCE_ROOT / "assembly", forbidden_imports),
            [],
        )

    def test_rendering_domain_does_not_import_asset_library_or_assembly(self) -> None:
        forbidden_imports = (
            "bricklib.assembly",
            "bricklib.asset_library",
            "bricklib.converters",
            "bricklib.project",
        )

        self.assertEqual(
            _find_forbidden_imports(_SOURCE_ROOT / "rendering", forbidden_imports),
            [],
        )


def _find_forbidden_imports(
    package_path: Path,
    forbidden_imports: tuple[str, ...],
) -> list[str]:
    violations = []
    for source_path in package_path.rglob("*.py"):
        tree = ast.parse(source_path.read_text(), filename=str(source_path))
        for node in ast.walk(tree):
            imported_module = _imported_module(node)
            if imported_module is None:
                continue

            if imported_module.startswith(forbidden_imports):
                relative_path = source_path.relative_to(_SOURCE_ROOT.parents[0])
                violations.append(f"{relative_path}: {imported_module}")

    return sorted(violations)


def _imported_module(node: ast.AST) -> str | None:
    if isinstance(node, ast.Import):
        return node.names[0].name

    if isinstance(node, ast.ImportFrom):
        return node.module

    return None
