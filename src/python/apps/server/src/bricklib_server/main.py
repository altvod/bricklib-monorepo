"""Start the HTTP adapter for one filesystem project."""

import argparse
import os
from pathlib import Path

from bricklib_application.app import BricklibApplication
from bricklib_core.cache_paths import project_preview_cache_dir
from bricklib_execution.config import OrchestrationConfigLoader
from bricklib_server.server import BricklibServerConfig, serve_forever
from bricklib_workspace.project.project_loader import ProjectLoader


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--project-dir", type=Path, default=Path(os.getenv("BRICKLIB_PROJECT_DIR", "."))
    )
    parser.add_argument(
        "--cache-root-dir", type=Path, default=os.getenv("BRICKLIB_CACHE_ROOT")
    )
    parser.add_argument("--render-cache-dir", type=Path)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--ui", action="store_true")
    args = parser.parse_args()
    project = args.project_dir.expanduser().resolve()
    registry = ProjectLoader().load_project(str(project))
    app = BricklibApplication(project, registry, cache_root_dir=args.cache_root_dir)
    config = BricklibServerConfig(
        host=args.host,
        port=args.port,
        serve_ui=args.ui,
        cache_root_dir=args.cache_root_dir,
        render_cache_dir=args.render_cache_dir
        or project_preview_cache_dir(registry.id.value, args.cache_root_dir),
        orchestration=OrchestrationConfigLoader().load(project),
    )
    serve_forever(app, config)
