# bricklib

`bricklib` is a Python library for organizing reusable 3D brick definitions,
assembling them through typed connection ports, and rendering images for assembly
instructions.

The project is early-stage, but the current toolkit already includes:

- YAML loading for reusable asset libraries, project-level manuals, and brick
  sets.
- A formula language for configurable dimensions and transformations.
- Assembly geometry processing for absolute placement, connected placement, and
  connection enactments.
- Rendering interfaces plus a `trimesh` + `pyrender` backend.
- BAMS manual scripts for step-by-step assembly instructions.
- Project video source assets, video export profiles, and manual animation
  style configuration.
- A `brickcli` command-line tool for validating projects and sets, rendering
  images, compiling manuals, and running the HTTP API server.

## Documentation

Start with the [documentation index](docs/index.md).

- [Project configuration](docs/project-configuration.md)
- [Formula syntax](docs/formula.md)
- [Rendering concepts](docs/rendering.md)
- [BAMS manual scripts](docs/bams.md)
- [Video configuration](docs/video.md)
- [Command-line interface](docs/cli.md)
- [Architecture](docs/architecture/index.md)

## Contribute

Feel free to contribute. I can't guarantee I'll review PRs fast, but I'll do my
best.

### Setup

For local development, create a virtual environment and install the development
extras:

```bash
python -m venv .venv
.venv/bin/python -m pip install -e ".[dev]"
```

If your tools live somewhere else, copy `.make.env.example` to `.make.env` and
adjust the paths:

```bash
cp .make.env.example .make.env
```

The local `.make.env` file is ignored by git and can contain machine-specific
values:

```make
PYTHON = .venv/bin/python
RUFF = .venv/bin/ruff
```

### Checking

Before opening a pull request, run:

```bash
make test
```

`make test` first runs `make format-check`, then runs the unit tests.
To fix lint and formatting issues automatically, run:

```bash
make format
```

You can also run the validation step directly:

```bash
make format-check
```
