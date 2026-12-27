"""Private per-launch Compose mailbox. No executable, path or pickle crosses it."""

import base64
import json
import time
import uuid
from dataclasses import asdict
from pathlib import Path

import numpy as np

from bricklib_external_apps.api import Instance, Material, Part, Scene, describe

_TIMEOUT = 150


def encode(scene):
    def part(p):
        return dict(
            name=p.name,
            material=asdict(p.material) if p.material else None,
            triangles=base64.b64encode(
                np.asarray(p.triangles, dtype="<f8").tobytes()
            ).decode("ascii"),
        )

    return dict(
        models=[[part(p) for p in model] for model in scene.models],
        instances=[
            dict(name=i.name, model=i.model, transform=i.transform.tolist())
            for i in scene.instances
        ],
        assembled=scene.assembled,
    )


def decode(payload):
    def part(p):
        triangles = np.frombuffer(
            base64.b64decode(p["triangles"], validate=True), dtype="<f8"
        ).reshape(-1, 3, 3)
        return Part(
            p["name"], triangles, Material(**p["material"]) if p["material"] else None
        )

    return Scene(
        tuple(tuple(part(p) for p in model) for model in payload["models"]),
        tuple(
            Instance(i["name"], i["model"], np.asarray(i["transform"], dtype=float))
            for i in payload["instances"]
        ),
        payload["assembled"],
    )


def _publish(path, data):
    staging = path.with_suffix(".tmp")
    try:
        with staging.open("x") as f:
            json.dump(data, f, allow_nan=False)
        staging.replace(path)
    finally:
        staging.unlink(missing_ok=True)


def catalog(root: Path):
    try:
        return json.loads((root / "apps.json").read_text())
    except FileNotFoundError:
        return []


def submit(root, app_id, scene, check_cancelled):
    key = uuid.uuid4().hex
    request = root / f"{key}.request"
    reply = root / f"{key}.reply"
    expires = time.time() + _TIMEOUT
    try:
        _publish(request, dict(id=app_id, scene=encode(scene), expires=expires))
        while time.time() < expires:
            check_cancelled()
            if reply.exists():
                result = json.loads(reply.read_text())
                if "error" in result:
                    raise ValueError(result["error"])
                return result["message"]
            time.sleep(0.15)
        raise TimeoutError("Desktop helper timed out. Restart with just docker-up.")
    finally:
        request.unlink(missing_ok=True)
        reply.unlink(missing_ok=True)


def serve(root, apps, running):
    """Run on the desktop only for the lifetime of the selected container."""
    _publish(root / "apps.json", describe(apps))
    while running():
        for request in root.glob("*.request"):
            reply = request.with_suffix(".reply")
            if reply.exists() or request.is_symlink() or not request.is_file():
                continue
            try:
                payload = json.loads(request.read_text())

                def check(request=request, payload=payload):
                    if (
                        not request.exists()
                        or not running()
                        or time.time() >= payload["expires"]
                    ):
                        raise ValueError("Desktop request expired.")

                check()
                message = apps[payload["id"]].open_scene(
                    decode(payload["scene"]), check
                )
                result = dict(message=message)
            except Exception as exc:
                result = dict(error=str(exc))
            if request.exists():
                _publish(reply, result)
        time.sleep(0.2)
