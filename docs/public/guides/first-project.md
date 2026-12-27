# Your first manual

Start at the repository root after `just setup`. No external project is required.

```sh
just example-check
just cli project --project-dir examples/basic/project manual validate three-block-line --syntax-only
just cli project --project-dir examples/basic/project manual validate three-block-line
```

The first manual command checks the grammar. The second resolves references and
executes the assembly plan without rendering images. Compare the
[variable](../../../examples/basic/asset-library/variables/block_size.yaml),
[port](../../../examples/basic/asset-library/connection-ports/connector-half.yaml)
and [script](../../../examples/basic/project/manuals/three-block-line.bams).
Trace how the variable controls the initial separation of the connector and block.

With native OpenGL available, render one brick and compile the manual.

```sh
just test-render
just cli project --project-dir examples/basic/project manual compile three-block-line --output-dir build/first-manual
```

Inspect `build/native.png` and `build/first-manual/manual-manifest.yaml`.
The manifest associates ordered steps with output files. The example also has
a set-scoped manual. Use `--set set-001` for that context.

For a headless workflow use `just docker-up`, then follow the [Studio guide](studio.md).
Learn how [document layouts](../reference/document-configuration.md) and
[video clips](../reference/video.md) reuse manual content.
