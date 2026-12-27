"""Start the HTTP adapter for one filesystem project."""

import argparse
import os
import signal
from pathlib import Path

from bricklib_application.app import BricklibApplication
from bricklib_core.cache_paths import project_preview_cache_dir
from bricklib_execution.config_loader import OrchestrationConfigLoader
from bricklib_server.desktop import Desktop
from bricklib_server.http import BricklibServerConfig
from bricklib_server.server import serve_forever
from bricklib_workspace.project.project_loader import ProjectLoader


def preview_dir(app, override: Path | None, cache_root_dir: Path | None = None) -> Path:
    if override is not None:
        return override.expanduser()
    return project_preview_cache_dir(
        app.registry.id.value,
        cache_root_dir if cache_root_dir is not None else app.cache_root_dir,
    )


def build_parser():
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
    return parser


def main():
    parser = build_parser()
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error("port must be between 1 and 65535")
    if args.cache_root_dir:
        args.cache_root_dir = args.cache_root_dir.expanduser()

    project = args.project_dir.expanduser().resolve()
    registry = ProjectLoader().load_project(str(project))
    app = BricklibApplication(project, registry, cache_root_dir=args.cache_root_dir)
    config = BricklibServerConfig(
        host=args.host,
        desktop=Desktop.from_env(),
        port=args.port,
        serve_ui=args.ui,
        cache_root_dir=args.cache_root_dir,
        render_cache_dir=preview_dir(app, args.render_cache_dir),
        orchestration=OrchestrationConfigLoader().load(project),
    )

    def terminate(signum, frame):
        # Unwind the HTTP context to stop workers and close process queues.
        raise SystemExit(0)

    signal.signal(signal.SIGTERM, terminate)
    try:
        serve_forever(app, config)
    except KeyboardInterrupt:
        pass
