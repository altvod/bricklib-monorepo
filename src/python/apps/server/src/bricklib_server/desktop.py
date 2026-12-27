"""Deployment-only authorization and dispatch of local desktop launches."""

import os
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlparse

from bricklib_application.external_apps import build_scene
from bricklib_external_apps import bridge
from bricklib_external_apps.api import ExternalApp, describe, discover


@dataclass(frozen=True)
class Desktop:
    """A closed-by-default export policy with an explicit target allowlist."""

    allow_3d_export: bool = False
    enabled: tuple[str, ...] = ()
    apps: dict[str, ExternalApp] = field(default_factory=dict)
    directory: Path | None = None

    @classmethod
    def from_env(cls):
        if os.getenv("BRICKLIB_ALLOW_3D_EXPORT") != "1":
            return cls()
        ids = tuple(
            x.strip()
            for x in os.getenv("BRICKLIB_EXTERNAL_APPS", "").split(",")
            if x.strip()
        )
        if directory := os.getenv("BRICKLIB_DESKTOP_DIR"):
            return cls(True, ids, directory=Path(directory))
        return cls(True, ids, discover(ids))

    def catalog(self):
        if not self.allow_3d_export or not self.enabled:
            return []
        choices = (
            bridge.catalog(self.directory) if self.directory else describe(self.apps)
        )
        return [app for app in choices if app["id"] in self.enabled]

    def trusted(self, headers, peer):
        host = headers.get("Host", "")
        return (
            headers.get_content_type() == "application/json"
            and headers.get("Origin") in ("http://" + host, "https://" + host)
            and urlparse("//" + host).hostname in ("localhost", "127.0.0.1", "::1")
            and (self.directory is not None or peer in ("127.0.0.1", "::1"))
        )

    def start(self, app, manager, payload):
        target = next(
            (x for x in self.catalog() if x["id"] == payload.get("application_id")),
            None,
        )
        if not target:
            raise PermissionError("External application is disabled or unavailable.")
        scene = payload.get("scene")
        if (
            not isinstance(scene, dict)
            or scene.get("kind") not in target["capabilities"]
        ):
            raise ValueError("Unsupported external scene.")

        def run(folder, progress, token):
            progress.stage("prepare", "Preparing scene")
            resolved = build_scene(app, scene)
            token.raise_if_cancelled()
            progress.stage("open", "Opening " + target["name"])
            key = target["id"]
            if self.directory:
                message = bridge.submit(
                    self.directory, key, resolved, token.raise_if_cancelled
                )
            else:
                message = self.apps[key].open_scene(resolved, token.raise_if_cancelled)
            progress.stage("opened", "Opened " + target["name"], message=message)

        return manager.start("open-external-app", "Open in " + target["name"], run)
