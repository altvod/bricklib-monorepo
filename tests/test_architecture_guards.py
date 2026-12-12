from __future__ import annotations

import ast
import unittest
from pathlib import Path


class ArchitectureGuardTest(unittest.TestCase):
    def test_manual_animation_compilation_cannot_render_pixels(self) -> None:
        source_path = (
            Path(__file__).resolve().parents[1]
            / "src"
            / "bricklib"
            / "application"
            / "videos.py"
        )
        tree = ast.parse(source_path.read_text(encoding="utf-8"))
        guarded = {
            "_compile_manual_clip",
            "_run_manual_plan_for_animation_sources",
        }
        functions = {
            node.name: node
            for node in ast.walk(tree)
            if isinstance(node, ast.FunctionDef) and node.name in guarded
        }

        self.assertEqual(set(functions), guarded)
        for function in functions.values():
            calls = {
                node.func.attr
                for node in ast.walk(function)
                if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
            }
            self.assertFalse(
                calls.intersection({"render", "begin_session"}),
                f"{function.name} must compile geometry without raster rendering.",
            )

    def test_manual_video_runtime_has_no_step_image_bundle(self) -> None:
        source_path = (
            Path(__file__).resolve().parents[1]
            / "src"
            / "bricklib"
            / "videos"
            / "manual_rendering.py"
        )
        tree = ast.parse(source_path.read_text(encoding="utf-8"))
        class_names = {
            node.name for node in ast.walk(tree) if isinstance(node, ast.ClassDef)
        }

        self.assertNotIn("ManualStepFrame", class_names)

    def test_video_application_rendering_does_not_use_thread_pool(self) -> None:
        source_path = (
            Path(__file__).resolve().parents[1]
            / "src"
            / "bricklib"
            / "application"
            / "videos.py"
        )
        tree = ast.parse(source_path.read_text(encoding="utf-8"))

        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom):
                imported = {alias.name for alias in node.names}
                self.assertFalse(
                    node.module == "concurrent.futures"
                    and "ThreadPoolExecutor" in imported,
                    "Video rendering must use process workers, not thread pools.",
                )
            elif isinstance(node, ast.Name):
                self.assertNotEqual(
                    node.id,
                    "ThreadPoolExecutor",
                    "Video rendering must use process workers, not thread pools.",
                )

    def test_worker_task_handlers_do_not_depend_on_api_operations(self) -> None:
        source_path = (
            Path(__file__).resolve().parents[1]
            / "src"
            / "bricklib"
            / "api"
            / "worker_tasks.py"
        )
        tree = ast.parse(source_path.read_text(encoding="utf-8"))

        imported_modules = {
            node.module for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)
        }
        self.assertNotIn(
            "bricklib.api.operations",
            imported_modules,
            "Worker task handlers must report through orchestration, "
            "not API operations.",
        )


if __name__ == "__main__":
    unittest.main()
