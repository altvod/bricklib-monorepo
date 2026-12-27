"""Manage a checkout's native Studio and server from the repository root."""

import fcntl
import os
import signal
import socket
import subprocess
import sys
import time
from contextlib import ExitStack
from pathlib import Path
from urllib.request import urlopen

ROOT = Path("build/native")
STATE = ROOT / "status"
STOP = ROOT / "stop"
LOG = ROOT / "launcher.log"
STUDIO = Path("src/typescript/apps/studio")
HOST = "127.0.0.1"


def configuration():
    source = os.getenv("BRICKLIB_SOURCE") or "../../examples/basic"
    project = (Path("infra/native") / Path(source).expanduser() / "project").resolve()
    if not (project / "project.yaml").is_file():
        raise ValueError(f"Missing project.yaml in {project}. Check BRICKLIB_SOURCE.")
    api = int(os.getenv("BRICKLIB_PORT") or 8765)
    studio = int(os.getenv("STUDIO_PORT") or 8764)
    if api == studio or not all(1 <= port <= 65535 for port in (api, studio)):
        raise ValueError("Choose distinct server and Studio ports from 1 to 65535.")
    return project, api, studio


def shutdown(process):
    if process.poll() is None:
        process.terminate()
        try:
            process.wait(timeout=30)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
            process.wait()


def supervise():
    # The supervisor inherits the locked file descriptor. Only it signals children.
    signal.signal(signal.SIGTERM, lambda *_: STOP.touch())
    project, api, studio = configuration()
    for port in (api, studio):
        with socket.socket() as probe:
            probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            probe.bind((HOST, port))

    sync = ["uv", "sync", "--locked", "--project", "src/python", "--all-packages"]
    if os.getenv("BRICKLIB_SCATTERING", "1") != "0":
        sync.extend(["--extra", "scattering"])
    subprocess.run(sync, check=True)
    env = dict(os.environ, BRICKLIB_PORT=str(api), STUDIO_PORT=str(studio))
    for key in ("BRICKLIB_TASK_PORT", "BRICKLIB_DESKTOP_DIR"):
        env.pop(key, None)
    url = f"http://{HOST}:{studio}"
    with ExitStack() as stack:
        server = subprocess.Popen(
            [
                Path(sys.executable).with_name("brickserver"),
                "--project-dir",
                project,
                "--host",
                HOST,
                "--port",
                str(api),
            ],
            env=env,
            start_new_session=True,
        )
        stack.callback(shutdown, server)
        vite = subprocess.Popen(
            ["node", "node_modules/vite/bin/vite.js"],
            cwd=STUDIO,
            env=env,
            start_new_session=True,
        )
        stack.callback(shutdown, vite)
        ready = False
        while not STOP.exists():
            for child in (server, vite):
                if child.poll() is not None:
                    raise RuntimeError(
                        f"{child.args[0]} exited with {child.returncode}"
                    )
            if not ready:
                try:
                    with socket.create_connection((HOST, api), timeout=1):
                        pass
                    with urlopen(url + "/api/health", timeout=1) as response:
                        ready = response.status == 200
                except OSError:
                    pass
                if ready:
                    STATE.write_text(f"Studio {url}/  Server http://{HOST}:{api}/")
            time.sleep(0.25)


def running(lock):
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        return True
    return False


def manage(action):
    ROOT.mkdir(parents=True, exist_ok=True)
    with (ROOT / "lock").open("a") as lock:
        active = running(lock)
        if action == "status" or (action == "up" and active):
            print(STATE.read_text() if active else "Native stack stopped")
            return
        if action == "down":
            if active:
                STOP.touch()
                for _ in range(300):
                    if not running(lock):
                        break
                    time.sleep(0.25)
                else:
                    sys.exit(f"Timed out stopping native stack. See {LOG}")
            print("Native stack stopped")
            return
        STOP.unlink(missing_ok=True)
        STATE.write_text("Starting native stack")
        with LOG.open("w") as log:
            supervisor = subprocess.Popen(
                [sys.executable, "-u", __file__, "supervise"],
                start_new_session=True,
                pass_fds=(lock.fileno(),),
                stdin=subprocess.DEVNULL,
                stdout=log,
                stderr=subprocess.STDOUT,
            )
    for _ in range(480):
        if supervisor.poll() is not None:
            sys.exit(f"Native startup failed. See {LOG}\n{LOG.read_text()[-1500:]}")
        status = STATE.read_text()
        if status.startswith("Studio "):
            print(status)
            return
        time.sleep(0.25)
    manage("down")
    sys.exit(f"Native startup timed out. See {LOG}")


if __name__ == "__main__":
    if sys.argv[1] == "supervise":
        supervise()
    else:
        manage(sys.argv[1])
