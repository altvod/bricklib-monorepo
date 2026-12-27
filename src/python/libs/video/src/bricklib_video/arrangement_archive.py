"""Portable per-export arrangement plans shared by frame workers."""

import dataclasses
import json
from collections import Counter

import numpy as np

from bricklib_manuals.prepared import _decode, _encode, atomic_output
from bricklib_video.arrangement_timing import Schedule, Sequence
from bricklib_video.arrangements import Brick, Scene
from bricklib_video.serialization.schemas.video import ArrangementClipSchema


def save(path, clip, sequence):
    scene = sequence.scene

    def brick(x):
        return dict(
            key=x.key,
            kind=x.kind,
            pose=x.pose.tolist(),
            parent=x.parent,
            order=x.order,
            copied=x.copied,
            reserve=x.reserve,
            direction=x.direction,
            enactment=_encode(x.enactment),
        )

    content = dict(
        version=1,
        clip=ArrangementClipSchema().dump(clip),
        settings=scene.settings,
        boxes={k: b.tolist() for k, b in scene.boxes.items()},
        axes=[a.tolist() for a in scene.axes],
        stock=scene.stock,
        states=[[[k, brick(v)] for k, v in state.items()] for state in scene.states],
        schedules=[_encode(dataclasses.asdict(s)) for s in sequence.schedules],
        holds=sequence.holds,
        reverse=sequence.reverse,
    )
    with atomic_output(path) as output:
        output.write_text(json.dumps(content, allow_nan=False), encoding="utf-8")


def load(path, clip):
    data = json.loads(path.read_text(encoding="utf-8"))
    if data["version"] != 1 or ArrangementClipSchema().load(data["clip"]) != clip:
        raise ValueError("Video changed after planning. Start a new export.")

    def brick(row):
        return Brick(
            **(
                row
                | dict(pose=np.array(row["pose"]), enactment=_decode(row["enactment"]))
            )
        )

    states = tuple({tuple(k): brick(x) for k, x in state} for state in data["states"])
    scene = Scene(
        states,
        Counter(data["stock"]),
        {k: np.array(b) for k, b in data["boxes"].items()},
        tuple(data["settings"]),
        tuple(map(np.array, data["axes"])),
    )
    return Sequence(
        scene,
        tuple(Schedule(**_decode(s)) for s in data["schedules"]),
        tuple(data["holds"]),
        data["reverse"],
    )
