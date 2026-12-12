"""Portable, random-access snapshots for manual preview workers."""

import dataclasses
import enum
import json
from collections.abc import Mapping
from contextlib import contextmanager
from decimal import Decimal
from pathlib import Path
from tempfile import NamedTemporaryFile
from zipfile import ZIP_DEFLATED, ZipFile

from bricklib_core.colors import model as colors
from bricklib_core.geometry.primitives import (
    axis,
    point,
    quantity,
    transformation,
    vector,
)
from bricklib_core.ids import assembly, asset_library, project
from bricklib_core.models import asset_reference, reference
from bricklib_manuals import buffer, handles, output
from bricklib_manuals.rendering import config, request
from bricklib_rendering import camera, framing, lighting, scene
from bricklib_rendering import output as sizes
from bricklib_rendering.composition import model as composition

# Only value types from these modules can appear on the wire. Never import
# modules or look up arbitrary attributes named by an artifact.
_TYPES = {
    cls.__name__: cls
    for module in (
        colors,
        axis,
        point,
        quantity,
        transformation,
        vector,
        assembly,
        asset_library,
        project,
        asset_reference,
        reference,
        buffer,
        handles,
        output,
        config,
        request,
        camera,
        framing,
        lighting,
        scene,
        sizes,
        composition,
    )
    for cls in vars(module).values()
    if isinstance(cls, type)
    and cls.__module__ == module.__name__
    and (dataclasses.is_dataclass(cls) or issubclass(cls, enum.Enum))
}


def _encode(value):
    if isinstance(value, Decimal):
        return {"decimal": str(value)}
    if isinstance(value, Mapping):
        return {"pairs": [[_encode(k), _encode(v)] for k, v in value.items()]}
    if isinstance(value, tuple):
        return [_encode(item) for item in value]
    if type(value) in (str, int, float, bool, type(None)):
        return value
    name = type(value).__name__
    if _TYPES.get(name) is not type(value):
        raise TypeError(f"Unsupported prepared value {name}")
    if isinstance(value, enum.Enum):
        return {"enum": name, "name": value.name}
    return {
        "type": name,
        "fields": {
            field.name: _encode(getattr(value, field.name))
            for field in dataclasses.fields(value)
            if field.init
        },
    }


def _decode(value):
    if isinstance(value, list):
        return tuple(_decode(item) for item in value)
    if not isinstance(value, dict):
        return value
    if "decimal" in value:
        return Decimal(value["decimal"])
    if "pairs" in value:
        return {_decode(k): _decode(v) for k, v in value["pairs"]}
    if "enum" in value:
        return _TYPES[value["enum"]][value["name"]]
    return _TYPES[value["type"]](**{k: _decode(v) for k, v in value["fields"].items()})


@contextmanager
def atomic_output(path: Path):
    """Publish only a complete file, even if a retry overlaps a stale attempt."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, delete=False) as handle:
        temporary = Path(handle.name)
    try:
        yield temporary
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def write_prepared(path: Path, steps):
    """Store independent declarative requests, indexed by zero-based step."""
    with (
        atomic_output(path) as temporary,
        ZipFile(temporary, "w", ZIP_DEFLATED) as archive,
    ):
        for index, (result, render_request) in enumerate(steps):
            archive.writestr(
                f"{index}.json",
                json.dumps(
                    {"name": result.step_name, "request": _encode(render_request)},
                    allow_nan=False,
                    separators=(",", ":"),
                ),
            )


def read_prepared(path: Path, indices):
    """Read only the steps requested by this batch."""
    with ZipFile(path) as archive:
        for index in indices:
            if not 0 <= index < len(archive.infolist()):
                raise ValueError(f"Manual step index {index} is out of range")
            data = json.loads(archive.read(f"{index}.json"))
            yield (index, data["name"]), _decode(data["request"])
