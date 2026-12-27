"""Exercise the actual Studio API using the basic example."""

import io
import json
import os
import time
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import yaml
from PIL import Image


def request(path, body=None, raw=False):
    data = json.dumps(body).encode() if body else None
    url = os.getenv("BRICKLIB_URL", "http://127.0.0.1:8765") + path
    try:
        with urlopen(
            Request(url, data, {"Content-Type": "application/json"}), timeout=120
        ) as r:
            return r.read() if raw else json.load(r)
    except HTTPError as exc:
        raise RuntimeError(exc.read()[:2000]) from exc


def export(kind, asset_id, options, signature):
    ref = {
        "owner": {"type": "project", "id": "example-project"},
        "kind": kind.split("-")[0],
        "id": asset_id,
    }
    operation = request(
        "/api/operations",
        {"type": "file-export", "export": {"kind": kind, "asset_ref": ref, **options}},
    )
    for _ in range(600):
        status = request("/api/operations/" + operation["operation_id"])
        if status["status"] == "succeeded":
            data = request(status["artifact"]["artifact_url"], raw=True)
            assert signature in data[:16], data[:16]
            print(kind, len(data), "bytes", len(status["tasks"]), "tasks")
            return
        if status["status"] in ("failed", "cancelled"):
            raise RuntimeError(status.get("error", status))
        time.sleep(1)
    raise TimeoutError(kind)


def main():
    for _ in range(30):
        try:
            request("/api/project")
            break
        except OSError, RuntimeError:
            time.sleep(1)
    else:
        raise TimeoutError("Example project unavailable")
    preview = request(
        "/api/previews/asset?library_id=example&asset_type=materialized-brick&asset_id=brick-01-default&preview_width=448&preview_height=112&preview_scale=2"
    )
    assert preview["status"] == "ready", str(preview)[:1200]
    print("Preview ready")
    profile = request(
        "/api/previews/asset/draft",
        {
            "asset_ref": {
                "owner": {"type": "library", "id": "example"},
                "kind": "materialized-brick",
                "id": "brick-03-two-color",
            },
            "updated_content": Path(
                "examples/basic/asset-library/materialized-bricks/brick-03-sliced-block.yaml"
            ).read_text(),
            "brick_profile": {"layout": "square", "connections": "detailed"},
        },
    )
    assert profile["status"] == "ready", str(profile)[:1200]
    png = request(profile["preview_url"], raw=True)
    with Image.open(io.BytesIO(png)) as card:
        assert card.format == "PNG" and card.size == (3000, 3000)
        assert card.mode == "RGB"
        # Inside the upper left corner of each rotation, clear pixels must
        # show the white card even when rendered with OSMesa.
        for x in (1600, 2057, 2514):
            assert card.getpixel((x, 430))[:3] == (255, 255, 255)
    print("Multi-material brick profile ready")
    ports = request(
        "/api/previews/asset/draft",
        {
            "asset_ref": {
                "owner": {"type": "library", "id": "example"},
                "kind": "brick-geometry",
                "id": "brick-01",
            },
            "updated_content": Path(
                "examples/basic/asset-library/brick-geometries/brick-01-block.yaml"
            ).read_text(),
            "preview_view_mode": "object",
            "preview_yaw": 90,
            "port_arrows": {"size": 115},
        },
    )
    assert ports["status"] == "ready", str(ports)[:1200]
    assert len(ports["port_layers"]["ports"]) == 6
    assert ports["port_layers"]["xray"]
    assert all(p["samples"] for p in ports["port_layers"]["ports"])
    print("Rotated port arrows ready")
    material = Path(
        "examples/basic/asset-library/materials/example-material.yaml"
    ).read_text()
    optical = request(
        "/api/previews/asset/draft",
        {
            "asset_ref": {
                "owner": {"type": "library", "id": "example"},
                "kind": "material",
                "id": "example-material",
            },
            "updated_content": material.rstrip()
            + "\n  transmission: {weight: 0.9, ior: 1.47, layer_height_mm: 0.2}\n",
            "preview_width": 320,
            "preview_height": 180,
            "preview_scale": 1,
            "generated_object_shape": "sphere",
            "generated_object_size": 30,
        },
    )
    assert optical["status"] == "ready", str(optical)[:1200]
    assert request(optical["preview_url"], raw=True).startswith(b"\x89PNG")
    print("Transmissive material preview ready")
    manual = {
        "updated_content": Path(
            "examples/basic/project/manuals/three-block-line.bams"
        ).read_text(),
        "steps": [{"step_index": i} for i in (0, 1, 2, 5)],
        "preview_width": 320,
        "preview_height": 180,
    }
    composition = request(
        "/api/manuals/composition",
        {
            "updated_content": manual["updated_content"],
            "composition_id": "sample",
            "group": "subassembly-1",
        },
    )["detail"]
    assert len(composition["instances"]) == 7
    view = request(
        "/api/previews/composition", {"detail": composition, "view_id": "right"}
    )
    assert view["image"].startswith("data:image/png;base64,")
    assert view["crop"]["width_mm"] > 0
    print("Composition export and render ready")
    tour = Path("examples/basic/project/videos/arrangement-tour.yaml").read_text()
    clip = yaml.safe_load(tour)["clips"][0]
    if (os.getenv("BRICKLIB_SCATTERING") or "1") == "1":
        clip["leftovers"].update(shared=False, gravity=True)
    sampled = request(
        "/api/previews/arrangement", dict(clip=clip, frame=6, profile="screen-1080p")
    )
    assert sampled["image"] and len(sampled["markers"]) == 4
    assert (
        sum(r["leftover"] for r in sampled["inventory"] if r["arrangement"] == 1) == 3
    )
    print("Arrangement preview and inventory ready")
    if (os.getenv("BRICKLIB_SCATTERING") or "1") == "1":
        pile = request(
            "/api/sets/scatter",
            {"set_id": "set-001", "composition_id": "pile", "seed": 34},
        )["detail"]
        assert len(pile["instances"]) == 10
        assert pile["floor_position"] == "fixed" and pile["floor_z_mm"] == 0
        pile.update(width_px=320, height_px=240)
        view = request(
            "/api/previews/composition", {"detail": pile, "view_id": "cover"}
        )
        assert view["image"].startswith("data:image/png;base64,")
        print("Scattering generation and render ready")
    cursor = request("/api/manuals/edit", {**manual, "index": 2})
    base = next(
        b
        for b in cursor["bricks"]
        if "top" in b["ports"]
        and "right" not in b["ports"]
        and b["asset"].endswith("01-default")
    )
    scene = {
        "group": base["group"],
        "focus": base["id"],
        "ports": ["top"],
        "port": "top",
    }
    frames = request(
        "/api/previews/manual-editor",
        {
            **manual,
            "index": 2,
            "width": 256,
            "height": 256,
            "views": [{**scene, "pick": True}, {**scene, "isolate": True}],
        },
    )["frames"]
    assert frames[0]["mask"].startswith("data:image/png;base64,")
    assert ["port", "top"] in frames[0]["lookup"]
    assert frames[0]["image"] != frames[1]["image"]
    print("Editor assembly, port mask and thumbnail ready")
    for cached in (False, True):
        response = request("/api/previews/manual-steps", manual)
        assert response["status"] == "ready", response
        assert len(response["previews"]) == 4
        for item in response["previews"]:
            assert item["cache_hit"] == cached
            assert request(item["preview_url"], raw=True).startswith(b"\x89PNG")
    print("Manual batches and cache ready")
    export(
        "manual-draft",
        "three-block-line",
        {
            "updated_content": manual["updated_content"] + "\n# unsaved draft\n",
            "renderer_preset_id": request("/api/project")["studio"]["defaults"][
                "export_renderer_preset_id"
            ],
        },
        b"PK",
    )
    content = next(
        Path("examples/basic/project/sets").glob("*/documents/instruction-book.yaml")
    ).read_text()
    export(
        "document-draft",
        "instruction-book",
        {"updated_content": content, "format": "docx"},
        b"PK",
    )
    export(
        "video-draft",
        "arrangement-tour",
        dict(updated_content=tour, export_profile_id="screen-1080p"),
        b"ftyp",
    )
    export(
        "video",
        "three-block-line-guide",
        {"export_profile_id": "screen-1080p"},
        b"ftyp",
    )


if __name__ == "__main__":
    main()
