"""Verify repository links and the fixed-path portion of the Studio API table."""

import ast
import re
from pathlib import Path


def check_links():
    pages = [Path("README.md"), Path("AGENTS.md")]
    for folder in (
        "docs",
        "contracts",
        "tools",
        "infra",
        "tests",
        "examples",
        "resources",
    ):
        pages.extend(Path(folder).rglob("*.md"))
    pages.extend(Path("src").glob("*/README.md"))
    pages.extend(Path("src").glob("*/*/*/README.md"))
    for page in pages:
        for target in re.findall(r"\]\(([^)]+)\)", page.read_text()):
            path = target.split("#")[0]
            if path and "://" not in path and not (page.parent / path).exists():
                raise ValueError(f"{page}: missing {target}")
    print(f"Checked links in {len(pages)} documents")


def check_routes():
    source = Path("src/python/apps/server/src/bricklib_server/server.py")
    routes = set()
    for node in ast.walk(ast.parse(source.read_bytes())):
        if isinstance(node, ast.FunctionDef) and node.name in (
            "handle_get",
            "handle_post",
        ):
            method = node.name.split("_")[1].upper()
            for item in ast.walk(node):
                if (
                    isinstance(item, ast.Compare)
                    and ast.unparse(item.left) == "parsed.path"
                ):
                    for value in ast.walk(item.comparators[0]):
                        if isinstance(value, ast.Constant) and value.value.startswith(
                            "/api/"
                        ):
                            routes.add((method, value.value))
    contract = Path("contracts/api/README.md").read_text()
    table = set(re.findall(r"\x60(GET|POST) (/api/[^\x60{]+)\x60", contract))
    if routes != table:
        raise ValueError(f"API table mismatch: {routes ^ table}")
    print(f"Checked {len(routes)} fixed API routes")


if __name__ == "__main__":
    check_links()
    check_routes()
