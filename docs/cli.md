# Command-Line Interface

`brickcli` is the project-scoped command-line tool for `bricklib`. It validates
projects, renders bricks and connections, compiles BAMS manuals, and exports
configured documents.

## Project Selection

Every command works against one project directory.

Project directory precedence:

1. `--project-dir` or `--project-path`
2. `BRICKLIB_PROJECT_DIR`
3. the current working directory

Examples:

```bash
brickcli --project-dir example/project validate
BRICKLIB_PROJECT_DIR=example/project brickcli validate
cd example/project && brickcli validate
```

## Top-Level Commands

```text
brickcli [--project-dir PROJECT_DIR] {validate,set,render,manual,document} ...
```

### `validate`

Loads the project and resolves the configured data that can be checked without
rendering an image.

```bash
brickcli --project-dir example/project validate
```

Successful output looks like:

```text
Project is valid: 3 materialized bricks, 3 brick geometries, 2 connection ports, 1 scene presets, 1 manual styles.
```

## Set Commands

```text
brickcli set {validate} ...
```

### `set validate`

Validates one project brick set, including its aliases and discovered set-local
manuals.

```text
brickcli set validate SET_ID
```

Example:

```bash
brickcli --project-dir example/project set validate set-001
```

## Render Commands

```text
brickcli render {brick,connection,enactment,all} ...
```

All render commands use the same renderer option model:

- Defaults come from built-in CLI defaults.
- `cli.yaml` can define named `render-presets`.
- CLI arguments override `cli.yaml`.

See [Project CLI configuration](project-configuration.md#project-cli-configuration)
for the `cli.yaml` format.

### Common Render Arguments

These arguments are available on all render subcommands:

- `--render-preset NAME`: use a named project-level CLI render preset.
- `--scene-preset ID`: choose an asset-library scene preset.
- `--camera ID`: override the camera preset used by the scene preset.
- `--lighting ID`: override the lighting preset used by the scene preset.
- `--background COLOR`: set scene background color. Use `#RRGGBB` or
  `#RRGGBBAA`.
- `--margin-ratio VALUE`: frame visible objects with a proportional margin.
- `--width-px N` and `--height-px N`: render to pixel dimensions.
- `--padding-px N`: add equal pixel padding on all sides.
- `--width-mm N`, `--height-mm N`, and `--dpi N`: render for physical output.
- `--padding-mm N`: add equal physical padding on all sides. Requires physical
  output options.

Pixel and physical output sizing are mutually exclusive.

If no output size is configured, the CLI uses a default pixel output. If no
framing is configured, it fits the camera to visible objects.

### `render brick`

Renders one materialized brick in its initial orientation.

```text
brickcli render brick MATERIALIZED_BRICK_REFERENCE [options]
```

The reference can be an unqualified materialized brick ID, or
`library-id.materialized-brick-id` when a project links multiple asset
libraries.

Single-image options:

- `--output-file PATH`: output file path. Defaults to `out.png`.
- `--open`: open the rendered image in the system default viewer.

Examples:

```bash
brickcli --project-dir example/project render brick brick-01-default
brickcli --project-dir example/project render brick brick-03-two-color --output-file sliced.png
brickcli --project-dir example/project render brick brick-02-default --width-px 800 --height-px 600 --open
```

### `render connection`

Renders two materialized bricks in the final connected state.

```text
brickcli render connection --base BRICK.PORT --moving BRICK.PORT [options]
```

Connection references use:

```text
<materialized-brick-reference>.<connection-name>
```

If the materialized brick reference is library-qualified, the final dot still
separates the connection name, for example `example.brick-01-default.right`.

Connection-specific options:

- `--base BRICK.PORT`: already-placed reference brick and port.
- `--moving BRICK.PORT`: brick and port to connect to the base.
- `--rotation-index N`: discrete rotation choice for a discrete symmetry.
- `--rotation-angle-deg N`: continuous rotation choice in degrees.

Single-image options:

- `--output-file PATH`: output file path. Defaults to `out.png`.
- `--open`: open the rendered image in the system default viewer.

Examples:

```bash
brickcli --project-dir example/project render connection \
  --base brick-03-two-color.top \
  --moving brick-02-default.bottom

brickcli --project-dir example/project render connection \
  --base brick-01-default.right \
  --moving brick-02-default.top \
  --rotation-index 2 \
  --output-file connected.png
```

### `render enactment`

Renders one step of an explicit connection enactment.

```text
brickcli render enactment --base BRICK.PORT --moving BRICK.PORT --step N [options]
```

Step `0` is the initial shown state. Each later step advances one configured
enactment transformation toward the final connected state.

Connection enactments are defined on connection ports in project configuration.
They are written in the port's local coordinate system and interpreted as play
steps from the initial shown placement to the connected placement.

Connection-specific options:

- `--base BRICK.PORT`: already-placed reference brick and port.
- `--moving BRICK.PORT`: brick and port to connect to the base.
- `--step N`: non-negative enactment step index to render.
- `--rotation-index N`: discrete rotation choice for a discrete symmetry.
- `--rotation-angle-deg N`: continuous rotation choice in degrees.

Single-image options:

- `--output-file PATH`: output file path. Defaults to `out.png`.
- `--open`: open the rendered image in the system default viewer.

Examples:

```bash
brickcli --project-dir example/project render enactment \
  --base brick-03-two-color.top \
  --moving brick-02-default.bottom \
  --step 0

brickcli --project-dir example/project render enactment \
  --base brick-01-default.right \
  --moving brick-02-default.top \
  --step 0 \
  --output-file enactment-start.png \
  --open
```

### `render all`

Renders every materialized brick in the project.

```text
brickcli render all --output-dir DIR [options]
```

Each output file is named from the materialized brick ID:

```text
<output-dir>/<materialized-brick-id>.png
```

Examples:

```bash
brickcli --project-dir example/project render all --output-dir renders
brickcli --project-dir example/project render all --output-dir renders --render-preset manual-step
```

`render all` does not currently support `--open`; it writes a batch of files.

## Manual Commands

```text
brickcli manual {validate,compile} ...
```

Manual commands operate on `.bams` scripts. Source paths are project-relative
unless an absolute path is supplied.

See [BAMS manual scripts](bams.md) for the script syntax and
[Architecture](architecture/index.md#manual-runtime) for contributor-oriented
details about manual compilation.

### `manual validate`

Validates a BAMS manual script.

```text
brickcli manual validate SOURCE_FILE [--syntax-only] [--manual-style ID] [--set SET_ID] [--mixed]
```

Arguments:

- `SOURCE_FILE`: project-relative or absolute path to a `.bams` script.
- `--syntax-only`: check only the BAMS syntax, without checking project
  references or assembly behavior.
- `--manual-style ID`: use a named project manual style when interpreting
  style-dependent defaults.
- `--set SET_ID`: resolve `$alias` brick references against the selected set.
- `--mixed`: allow both `$$global` and `$set.alias` references. When combined
  with `--set`, plain `$alias` references use that set.

Without `--syntax-only`, validation also checks unknown variables, brick
reference errors, invalid port names, connection placement errors, enactment
errors, and buffer exhaustion failures. It does not render images.

Examples:

```bash
brickcli --project-dir example/project manual validate manuals/three-block-line.bams --syntax-only
brickcli --project-dir example/project manual validate manuals/three-block-line.bams
brickcli --project-dir example/project manual validate \
  sets/set-001-basic-bricks/manuals/three-block-line.bams \
  --set set-001
```

### `manual compile`

Compiles a BAMS manual script into a reusable image bundle.

```text
brickcli manual compile SOURCE_FILE --output-dir DIR [--manual-style ID] [--set SET_ID] [--mixed]
```

Arguments:

- `SOURCE_FILE`: project-relative or absolute path to a `.bams` script.
- `--output-dir DIR`: directory where the compiled bundle should be written.
- `--manual-style ID`: use a named project manual style. When omitted, the first
  style in `manual-styles/` is used.
- `--set SET_ID`: resolve `$alias` brick references against the selected set.
- `--mixed`: allow both `$$global` and `$set.alias` references. When combined
  with `--set`, plain `$alias` references use that set.

The output directory contains `manual-manifest.yaml` and an `images/`
subdirectory. These compiled images can later be reused by document generators
without re-rendering the 3D scenes.

Example:

```bash
brickcli --project-dir example/project manual compile \
  manuals/three-block-line.bams \
  --manual-style default-manual \
  --output-dir reports/three-block-line-manual
```

## Document Commands

```text
brickcli document {validate,compile-manuals,render-images,export-pdf,export-docx} ...
```

Document commands operate on YAML files discovered in project-level
`documents/` directories or set-level `documents/` directories. Use `--set` when
the document belongs to a brick set.

See [Document configuration](document-configuration.md) for the YAML format.

### Common Document Build Arguments

These arguments are available on `compile-manuals`, `render-images`,
`export-pdf`, and `export-docx`:

- `--compiled-manuals-dir DIR`: base directory for compiled manual bundles. If
  omitted, `bricklib` uses `~/.bricklib/cache/manuals/<project-id>`.
- `--manual-compilation MODE`: controls manual-source handling. Supported modes
  are `compile-only`, `require-compiled`, `compile-if-stale`, and
  `force-compile`.

`cli.yaml` may provide `document-output-dir`, `compiled-manuals-dir`, and
`manual-compilation` defaults. Command-line arguments override `cli.yaml`.

### `document validate`

Validates one configured document without reading or requiring compiled manual
artifacts.

```text
brickcli document validate DOCUMENT_ID [--set SET_ID]
```

Example:

```bash
brickcli --project-dir example/project document validate instruction-book --set set-001
```

### `document compile-manuals`

Compiles manual sources referenced by one document, without exporting the
document.

```text
brickcli document compile-manuals DOCUMENT_ID [--set SET_ID] [build options]
```

Example:

```bash
brickcli --project-dir example/project document compile-manuals instruction-book --set set-001
```

### `document render-images`

Renders a configured document to one image per page.

```text
brickcli document render-images DOCUMENT_ID [--output-dir DIR] [--set SET_ID] [build options]
```

When `--output-dir` is omitted, output goes under
`reports/documents/<document-id>/images`, or under the configured
`document-output-dir`.

Example:

```bash
brickcli --project-dir example/project document render-images instruction-book --set set-001
```

### `document export-pdf`

Exports a configured document as a PDF. The exporter writes native PDF page,
image, and text drawing commands rather than wrapping each page as one raster
image.

```text
brickcli document export-pdf DOCUMENT_ID [--output-file PATH] [--set SET_ID] [build options]
```

When `--output-file` is omitted, output goes to
`reports/documents/<document-id>.pdf`, or under the configured
`document-output-dir`.

Example:

```bash
brickcli --project-dir example/project document export-pdf instruction-book --set set-001
```

### `document export-docx`

Exports a configured document as DOCX. Image tiles and text layers are inserted
as separate document objects, so DOCX layout may differ slightly from image and
PDF exports.

```text
brickcli document export-docx DOCUMENT_ID [--output-file PATH] [--set SET_ID] [build options]
```

When `--output-file` is omitted, output goes to
`reports/documents/<document-id>.docx`, or under the configured
`document-output-dir`.

Example:

```bash
brickcli --project-dir example/project document export-docx instruction-book --set set-001
```

## Viewer Support

The `--open` flag uses the operating system's default viewer:

- macOS: `open`
- Windows: `os.startfile`
- Linux: `xdg-open`, with `gio open` as a fallback

If no opener is available, the render still produces the image, then the CLI
reports the open failure.
