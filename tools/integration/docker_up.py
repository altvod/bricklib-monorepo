"""Start Compose and, when explicitly enabled, a desktop companion on the host."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from bricklib_external_apps.api import discover
from bricklib_external_apps.bridge import serve

COMPOSE = ["docker", "compose", "-f", "infra/docker/compose.yaml"]


def start():
    config = json.loads(
        subprocess.check_output([*COMPOSE, "config", "--format", "json"])
    )
    env = config["services"]["server"]["environment"]
    enabled = env.get("BRICKLIB_EXTERNAL_APPS", "")
    up = [*COMPOSE, "up", "-d", "--no-build"]
    if env.get("BRICKLIB_ALLOW_3D_EXPORT") != "1" or not enabled:
        subprocess.run(up, check=True)
        return
    root = Path(tempfile.mkdtemp(prefix="bricklib-desktop-")).resolve()
    try:
        os.environ["BRICKLIB_DESKTOP_SHARE"] = str(root)
        subprocess.run(up, check=True)
        container = subprocess.check_output(
            [*COMPOSE, "ps", "-q", "server"], text=True
        ).strip()
        if not container:
            raise RuntimeError("Server container did not start.")
        with (root / "desktop.log").open("w") as log:
            subprocess.Popen(
                [sys.executable, __file__, str(root), container, enabled],
                stdin=subprocess.DEVNULL,
                stdout=log,
                stderr=log,
                start_new_session=True,
            )
        print(f"Desktop integration log: {root}/desktop.log")
    except Exception:
        shutil.rmtree(root, ignore_errors=True)
        raise


def companion(root, container, enabled):
    if (
        root.parent != Path(tempfile.gettempdir()).resolve()
        or not root.name.startswith("bricklib-desktop-")
        or root.is_symlink()
    ):
        raise ValueError("Expected a private launcher directory.")
    apps = discover({x.strip() for x in enabled.split(",")})
    try:
        with subprocess.Popen(["docker", "wait", container]) as waiter:
            serve(root, apps, lambda: waiter.poll() is None)
    finally:
        shutil.rmtree(root, ignore_errors=True)


if __name__ == "__main__":
    if len(sys.argv) == 1:
        start()
    else:
        companion(Path(sys.argv[1]), *sys.argv[2:])
