"""Check that each referenced external model is locally available."""

import sys
from pathlib import Path

import yaml


def check(library):
    geometries = sorted((library / "brick-geometries").glob("*.yaml"))
    if not geometries:
        raise SystemExit(
            f"No geometry definitions in {library}. Run just submodules-init."
        )
    missing = []
    for path in geometries:
        model = library / yaml.safe_load(path.read_text())["filename"]
        if not model.is_file():
            missing.append(model)
    if missing:
        raise SystemExit(
            f"Missing {len(missing)} models, e.g. {missing[0]}. See projects/README.md"
        )
    print(f"Found model files for all {len(geometries)} definitions")


if __name__ == "__main__":
    check(Path(sys.argv[1]))
