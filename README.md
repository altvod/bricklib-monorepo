# Bricklib

Build assembly instructions from reusable 3D models. A project links asset libraries,
describes assemblies in BAMS and supplies styles for rendering manuals, documents and video.
Use Studio for interactive editing or run the same engine from the command line.

## Run the example

Install Git, just, uv, Node.js and pnpm. The tested tool versions and native
requirements are in [build tooling](docs/internal/build-tooling.md).

```sh
just setup
just example-check
just local-up
```

Open [Studio](http://127.0.0.1:8764/) and choose **Assets**. Select
`brick-01-default` to inspect its material, geometry and preview. Saving edits
writes to the selected project. Stop the local stack with `just local-down`.

For native development run `just server` and `just studio` in separate terminals.
The CLI also runs independently.

```sh
just cli project --project-dir examples/basic/project manual validate three-block-line
just verify
```

## Repository map

| Area | Start here |
| --- | --- |
| [Documentation](docs/index.md) | Concepts, tutorials, language references and architecture |
| [Contracts](contracts/README.md) | File formats, semantic cases and service communication |
| [Source](src/README.md) | Python libraries, applications and TypeScript Studio |
| [Examples](examples/README.md) | Self-contained library and project |
| [Projects](projects/README.md) | Optional at-sets checkout and local model files |
| [Resources](resources/README.md) | Ownership of artwork and product resources |
| [Infrastructure](infra/README.md) | Local Docker Compose environment |
| [Tools](tools/README.md) | Dependency checks and end-to-end verification |

Run `just` for the command list. Read [development guidance](docs/internal/development.md)
before changing a format or implementation. The [MIT license](LICENSE) covers Bricklib.
External projects and their models retain their own terms.
