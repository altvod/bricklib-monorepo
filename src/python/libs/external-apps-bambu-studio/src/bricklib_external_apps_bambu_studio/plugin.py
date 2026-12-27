"""Generate unsliced desktop projects with the installed Bambu Studio CLI."""

import json
import os
import re
import shutil
import subprocess
import tempfile
import time
from functools import lru_cache
from pathlib import Path
from zipfile import ZipFile

import numpy as np
import trimesh

from bricklib_external_apps.api import ExternalApp


class Profiles:
    """Resolve inherited system presets from the local installation."""

    def __init__(self, root, printer):
        self.root = root
        self.printer = printer
        self.machine = self.load("machine", printer)
        self.process = self.load("process", self.machine["default_print_profile"])
        codes = json.loads((root / "filament/filaments_color_codes.json").read_text())[
            "data"
        ]
        self.codes = {row["fila_color_code"]: row for row in codes}

    def load(self, kind, name):
        if Path(name).name != name:
            raise ValueError("Invalid system profile name")
        data = json.loads((self.root / kind / (name + ".json")).read_text())
        parent = data.pop("inherits", None)
        return self.load(kind, parent) | data if parent else data

    def filament(self, material):
        info = None
        if (
            material
            and (material.vendor_name or "").lower().replace(" ", "") == "bambulab"
        ):
            info = self.codes.get(material.vendor_material_id)
        if info:
            family = "Bambu " + info["fila_type"] + " @"
            candidates = [
                p.stem
                for p in (self.root / "filament").glob("*.json")
                if p.stem.startswith(family) and p.stem != family + "base"
            ]
            for name in sorted(
                candidates,
                key=lambda s: (
                    self.printer.removeprefix("Bambu Lab ") not in s,
                    len(s),
                    s,
                ),
            ):
                profile = self.load("filament", name)
                if (
                    self.printer in profile.get("compatible_printers", [])
                    and profile.get("filament_id") == info["fila_id"]
                ):
                    color = info["fila_color"][0][:7]
                    return profile | dict(
                        filament_colour=[color], default_filament_colour=[color]
                    ), False
        return self.load(
            "filament", self.machine["default_filament_profile"][0]
        ), material is not None


def _write(path, data):
    path.write_text(json.dumps(data, allow_nan=False))
    return path.name


def _meshes(scene):
    for index, item in enumerate(scene.instances, 1):
        for part in scene.models[item.model]:
            points = (
                part.triangles.reshape(-1, 3) @ item.transform[:3, :3].T
                + item.transform[:3, 3]
            )
            yield index, item.name, part.material, points


class BambuStudio(ExternalApp):
    """macOS Bambu Studio project writer and desktop launcher."""

    name = "Bambu Studio"

    def __init__(self):
        self.bundle = Path(
            os.getenv("BRICKLIB_BAMBU_STUDIO_PATH", "/Applications/BambuStudio.app")
        )
        self.executable = self.bundle / "Contents/MacOS/BambuStudio"
        home = Path.home() / "Library/Application Support/BambuStudio"
        self.root = home / "system/BBL"
        if not (self.root / "filament/filaments_color_codes.json").exists():
            self.root = self.bundle / "Contents/Resources/profiles/BBL"
        self.config = home / "BambuStudio.conf"

    def available(self):
        return self.executable.is_file() and self.root.is_dir()

    def profiles(self):
        config = json.loads(self.config.read_text()) if self.config.is_file() else {}
        printer = os.getenv("BRICKLIB_BAMBU_PRINTER") or config.get("presets", {}).get(
            "machine"
        )
        if not printer:
            raise ValueError(
                "Select a printer in Bambu Studio or set BRICKLIB_BAMBU_PRINTER."
            )
        return Profiles(self.root, printer)

    def export(self, scene, work, check_cancelled):
        profiles = self.profiles()
        machine = profiles.machine
        process = profiles.process
        _write(
            work / "machine.json", machine | dict(printer_settings_id=machine["name"])
        )
        _write(work / "process.json", process | dict(print_settings_id=process["name"]))
        bed = np.array([p.split("x") for p in machine["printable_area"]], dtype=float)
        low = np.full(3, np.inf)
        high = -low
        for _, _, _, points in _meshes(scene):
            low = np.minimum(low, points.min(axis=0))
            high = np.maximum(high, points.max(axis=0))
        offset = np.r_[
            (bed.min(axis=0) + bed.max(axis=0) - low[:2] - high[:2]) / 2, -low[2]
        ]
        warnings = []
        if np.any((high - low)[:2] > np.ptp(bed, axis=0)) or high[2] - low[2] > float(
            machine["printable_height"]
        ):
            warnings.append(
                "Layout exceeds the build volume. Check placement before slicing."
            )
        objects = []
        filaments = {}
        resolve = lru_cache(None)(profiles.filament)
        for group, name, material, points in _meshes(scene):
            check_cancelled()
            profile, fallback = resolve(material)
            if fallback:
                warnings.append(f"{material.name} uses the default filament.")
            key = (profile["name"], tuple(profile.get("filament_colour", [])))
            if key not in filaments:
                number = len(filaments) + 1
                filaments[key] = number
                _write(
                    work / f"f{number}.json",
                    profile | dict(filament_settings_id=[profile["name"]]),
                )
            filename = (
                f"{len(objects) + 1}-"
                + re.sub("[^a-zA-Z0-9_-]", "_", name)[:80]
                + ".stl"
            )
            mesh = trimesh.Trimesh(
                vertices=points + offset,
                faces=np.arange(len(points)).reshape(-1, 3),
                process=False,
            )
            mesh.export(work / filename)
            obj = dict(path=filename, count=1, filaments=[filaments[key]])
            if (
                scene.assembled
                or len(scene.models[scene.instances[group - 1].model]) > 1
            ):
                obj["assemble_index"] = [1 if scene.assembled else group]
            objects.append(obj)
        _write(
            work / "layout.json",
            dict(
                plates=[
                    dict(plate_name="Bricklib", need_arrange=False, objects=objects)
                ]
            ),
        )
        project = work / "Bricklib.3mf"
        check_cancelled()
        result = subprocess.run(
            [
                self.executable,
                "--load-settings",
                "machine.json;process.json",
                "--load-filaments",
                ";".join(f"f{i}.json" for i in filaments.values()),
                "--load-assemble-list",
                "layout.json",
                "--arrange",
                "0",
                "--orient",
                "0",
                "--export-3mf",
                project,
            ],
            cwd=work,
            capture_output=True,
            timeout=120,
        )
        if result.returncode or not project.is_file():
            raise ValueError(
                "Bambu Studio could not export this layout. "
                + result.stderr.decode(errors="replace")[-500:]
            )
        with ZipFile(project) as archive:
            settings = json.loads(archive.read("Metadata/project_settings.config"))
            if settings["filament_settings_id"] != [k[0] for k in filaments]:
                raise ValueError(
                    "Bambu Studio did not retain the selected filament presets."
                )
        return project, " ".join(dict.fromkeys(warnings))

    def open_scene(self, scene, check_cancelled):
        root = Path.home() / "Library/Caches/Bricklib/BambuStudio"
        root.mkdir(parents=True, exist_ok=True, mode=0o700)
        for old in root.glob("project-*"):
            if not old.is_symlink() and old.stat().st_mtime < time.time() - 86400:
                shutil.rmtree(old, ignore_errors=True)
        with tempfile.TemporaryDirectory(dir=root) as folder:
            project, message = self.export(scene, Path(folder), check_cancelled)
            check_cancelled()
            target = Path(tempfile.mkdtemp(prefix="project-", dir=root)) / project.name
            project.replace(target)
            subprocess.run(
                ["/usr/bin/open", "-n", "-a", self.bundle, "--args", target],
                check=True,
                timeout=15,
            )
            return message
