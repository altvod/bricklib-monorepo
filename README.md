# bricklib

`bricklib` is a library for organizing 3d model "bricks" and generation of assemblies

## Structure

### User-Defined Primitives

The library manages a registry of the following user-defined entities:
- `ConnectionPrimitive`
- `ConnectionProvider`
- `BrickGeometry`
- `Material`
- `MaterializedBrick`
- `VariableDefinition`

Connection entities (`ConnectionPrimitive` and `ConnectionProvider`) describe the ways 
in which two bricks may be connected into an assembly

A `BrickGeometry` specifies a 3D model, transformations that need to be applied to it 
and connections that are available for this brick.

`Material` specifies a physical and visual material that can be applied to a brick.

A `MaterializedBrick` is a brick with one or multiple materials applied to it
in a certain manner (materialization).

### Complex user-defined entities
*TODO: They are not implemented yet*
- `BrickCollection`
- `AssemblyManual`


## Contribute

Feel free to contribute. I can't guarantee I'll review PRs fast, but I'll do my best.

### Setup

For local development, create a virtual environment and install the development extras:
```bash
python -m venv .venv
.venv/bin/python -m pip install -e ".[dev]"
```

If your tools live somewhere else, copy `.make.env.example` to `.make.env` and adjust the paths:
```bash
cp .make.env.example .make.env
```

The local `.make.env` file is ignored by git and can contain machine-specific values:
```make
PYTHON = venv-bricklib-3.14/bin/python
RUFF = venv-bricklib-3.14/bin/ruff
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
