import unittest
from pathlib import Path


class CachePolicyTest(unittest.TestCase):
    """
    Guards the repository-wide cache location policy.
    """

    def test_source_and_docs_do_not_define_project_local_cache_files(self) -> None:
        repo_root = Path(__file__).resolve().parents[1]
        forbidden = (
            "." + "bricklib-cache",
            "server" + ".yaml",
        )
        roots = (
            repo_root / "src",
            repo_root / "docs",
            repo_root / "examples",
            repo_root / "projects" / "at-sets" / "project",
        )

        offenders: list[str] = []
        for root in roots:
            for path in root.rglob("*"):
                if (
                    {".venv", "node_modules", "dist"}.intersection(path.parts)
                    or not path.is_file()
                    or path.suffix
                    not in {
                        ".css",
                        ".html",
                        ".js",
                        ".md",
                        ".py",
                        ".yaml",
                        ".yml",
                    }
                ):
                    continue
                text = path.read_text(encoding="utf-8")
                for marker in forbidden:
                    if marker in text:
                        offenders.append(f"{path.relative_to(repo_root)}: {marker}")

        self.assertEqual(offenders, [])
