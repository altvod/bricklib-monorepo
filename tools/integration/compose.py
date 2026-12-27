"""Run headless integration tests without editing sources or the normal stack."""

import os
import shutil
import subprocess
import tempfile
import uuid
from pathlib import Path

import smoke
import yaml


def main():
    name = "bricklib-test-" + uuid.uuid4().hex[:10]
    command = ["docker", "compose", "-p", name, "-f", "infra/docker/compose.yaml"]
    Path("build").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir="build") as directory:
        source = Path(directory).resolve()
        shutil.copytree("examples/basic", source, dirs_exist_ok=True)
        project = source / "project"
        profile = project / "video-export-profiles/screen-1080p.yaml"
        settings = yaml.safe_load(profile.read_text())
        settings["frame_size"]["height_px"] = 180
        settings["frame_rate"] = 2
        profile.write_text(yaml.safe_dump(settings))
        config = project / "orchestration.yaml"
        settings = yaml.safe_load(config.read_text())
        settings["defaults"]["video-frame-range-size"] = 10
        config.write_text(yaml.safe_dump(settings))
        env = dict(
            os.environ,
            BRICKLIB_ALLOW_3D_EXPORT="0",
            BRICKLIB_EXTERNAL_APPS="",
            BRICKLIB_SOURCE=str(source),
            BRICKLIB_PORT="0",
            STUDIO_PORT="0",
        )

        def compose(*args, capture=False):
            return subprocess.run(
                command + list(args),
                env=env,
                check=True,
                text=True,
                stdout=subprocess.PIPE if capture else None,
            ).stdout

        compose("build", "server")
        try:
            compose("up", "--no-build", "-d")
            address = compose("port", "studio", "80", capture=True).strip()
            os.environ["BRICKLIB_URL"] = "http://" + address
            smoke.main()
        finally:
            compose("down", "-v")


if __name__ == "__main__":
    main()
