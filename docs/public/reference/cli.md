# Command-Line Interface

`brickcli` is the command-line tool for `bricklib`. It can validate projects, evaluate formulas, render bricks and
connections, compile BAMS manuals, and export configured documents.

## Project Selection

Project and server commands currently work against one project directory.

Project directory precedence:

1. command-level `--project-dir`
2. `BRICKLIB_PROJECT_DIR`
3. the current working directory

Examples:

```bash
brickcli project --project-dir examples/basic/project validate
BRICKLIB_PROJECT_DIR=examples/basic/project brickcli project validate
cd examples/basic/project && brickcli project validate
```

Project commands that build cache artifacts also accept `--cache-root-dir`.
Runtime cache root precedence is:

1. command-level `--cache-root-dir`
2. `BRICKLIB_CACHE_ROOT`
3. `~/.bricklib/cache`

## Server Command

```text
brickserver [--project-dir PROJECT_DIR] [--host HOST] [--port PORT] [--cache-root-dir DIR] [--render-cache-dir DIR] [--ui]
```

Runs the project-backed HTTP API server. The server is a thin HTTP wrapper over
the same application layer used by the CLI. API routes are served under `/api`.

Options:

- `--project-dir PROJECT_DIR`: project directory. Defaults to
  `BRICKLIB_PROJECT_DIR` when set, otherwise the current working directory.
- `--host HOST`: bind host. Defaults to `127.0.0.1`.
- `--port PORT`: bind port. Defaults to `8765`.
- `--cache-root-dir DIR`: root directory for bricklib-managed caches during this
  run. If omitted, `bricklib` uses `BRICKLIB_CACHE_ROOT` when set, otherwise
  `~/.bricklib/cache`.
- `--render-cache-dir DIR`: explicit UI preview cache directory for
  server-generated previews. This overrides the project-first cache layout for
  previews only.
- `--ui`: serve a prebuilt Studio bundle (run `just studio-build`) at `/` in addition to the API.

By default, caches use a project-first layout below the cache root:

```text
<cache-root>/projects/<project-id>/previews/ui
<cache-root>/projects/<project-id>/manuals
<cache-root>/projects/<project-id>/documents
```

The web UI renders asset, BAMS step, and document preview images through the
`previews/ui` cache. Brick-geometry previews use the UI-configured preview
color, defaulting to `#E19F5A`.

Preview rendering and Studio file exports are dispatched to worker pools while
the server is running. Configure those pools in the project-level
`orchestration.yaml`; if the file is absent, the server uses built-in `render`
and `video` pools.
Render-capable pools can set `opengl-platform: native|egl|osmesa`; native
macOS rendering requires display access, while `egl` and `osmesa` require
matching system libraries.

Examples:

```bash
brickserver --project-dir examples/basic/project
brickserver --project-dir examples/basic/project --ui
brickserver --project-dir examples/basic/project --host 0.0.0.0 --port 9000
```

Studio normally runs independently on port 8764. For single-process hosting,
set `BRICKLIB_STUDIO_DIR` to an absolute Studio build directory or use the
default checkout location. See the [API contract](../../../contracts/api/README.md).

## Project Commands

```text
brickcli project [--project-dir PROJECT_DIR] {validate,library,set,formula,render,manual,document,video} ...
```

### `validate`

Loads the project and resolves the configured data that can be checked without
rendering an image.

```bash
brickcli project --project-dir examples/basic/project validate
```

Successful output looks like:

```text
Project is valid: 3 materialized bricks, 3 brick geometries, 2 connection ports, 1 scene presets, 1 manual styles, 1 page formats, 0 documents.
```

## Library Commands

```text
brickcli project library [--library-id LIBRARY_ID] {validate,list} ...
```

Library commands inspect the asset libraries linked by the project. Without
`--library-id`, all linked libraries are included. With `--library-id`, results
are limited to that project-local library reference.

### `library validate`

Validates linked library assets and their references.

```text
brickcli project library validate
```

Example:

```bash
brickcli project --project-dir examples/basic/project library validate
brickcli project --project-dir examples/basic/project library --library-id example validate
```

### `library list`

Lists loaded assets of one type. Repeated `--tag` arguments apply an
intersection filter: an asset must have every requested tag.

```text
brickcli project library list ASSET_TYPE [--tag TAG ...]
```

Asset types are `connection-primitive`, `connection-port`, `brick-geometry`,
`material`, `materialized-brick`, `camera-preset`, `lighting-preset`,
`scene-preset`, `transform-template`, and `variable`.

Example:

```bash
brickcli project --project-dir examples/basic/project library list materialized-brick
brickcli project --project-dir examples/basic/project library list materialized-brick --tag block
brickcli project --project-dir examples/basic/project library --library-id example list materialized-brick --tag starter
```

## Set Commands

```text
brickcli project set {validate,scatter} ...
```

### `set scatter`

Generate a set-owned Composition from the saved inventory with the optional
scattering extra. Choose an unused ID for a new file.

```bash
just scatter-cli project --project-dir examples/basic/project set scatter set-001 pile --seed 34
just cli project --project-dir examples/basic/project render composition pile --output-dir build/pile
```

The default seed is 0. Use `--include-extras` to add spare pieces and
`--scene-preset ID` to select the initial look. New compositions use
the first available scene when the option is omitted. An explicit
`--update` replaces placements and sets the floor to Z = 0 while preserving
views and rendering settings. The target must belong to this set.

### `set validate`

Validates one project brick set, including its aliases and discovered set-local
manuals.

```text
brickcli project set validate SET_ID
```

Example:

```bash
brickcli project --project-dir examples/basic/project set validate set-001
```

## Formula Commands

```text
brickcli project formula {evaluate} ...
```

Formula commands evaluate expressions with the loaded project's variable
definitions. Formula strings usually need shell quotes when they contain spaces,
brackets, or operators.

### `formula evaluate`

Evaluates one formula and prints the raw result with its unit, if any.

```text
brickcli project formula evaluate FORMULA
```

The alias `formula eval` is also supported.

Examples:

```bash
brickcli project --project-dir examples/basic/project formula evaluate "[block_size] / 2"
brickcli project --project-dir examples/basic/project formula evaluate "sin(90 deg)"
brickcli project --project-dir examples/basic/project formula eval "asin_deg(1)"
```

## Render Commands

```text
brickcli project render {brick,connection,enactment,all} ...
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
- `--opengl-platform PLATFORM`: choose the pyrender OpenGL context platform.
  Values are `native`, `egl`, and `osmesa`. Use `egl` or `osmesa` only on
  systems with the corresponding system OpenGL libraries installed.
- `--background COLOR`: set scene background color. Use `#RRGGBBAA`, or
  comma-separated RGB/RGBA float components.
- `--margin-ratio VALUE`: frame visible objects with a proportional margin.
- `--width-px N` and `--height-px N`: render to pixel dimensions.
- `--padding-px N`: add equal pixel padding on all sides.
- `--width-mm N`, `--height-mm N`, and `--dpi N`: render for physical output.
- `--padding-mm N`: add equal physical padding on all sides. Requires physical
  output options.

Pixel and physical output sizing are mutually exclusive.

If no output size is configured, the CLI uses a default pixel output. If no
framing is configured, it fits the camera to visible objects.

### Renderer selection

Brick, batch, connection, enactment and composition rendering, manual compilation,
document compilation and rendering, and video rendering use the
[context defaults](project-configuration.md#rendering-contexts) in `cli.yaml`.
An explicit command-line selection wins, followed by an explicitly selected
`--render-preset`, the context section and then `defaults`. An automatically
selected named render preset supplies any remaining scene or renderer choice.
Pass `--verbose` to see the renderer selection and fallback scene.
Use `--render-role preview` or `--render-role export` (default), or select
`--renderer-preset ID`. See [renderer presets](rendering.md#renderer-presets).

```sh
just cli project --project-dir examples/basic/project render brick brick-01-default --render-role preview --output-file build/brick.png
```

### `render brick`

Renders one materialized brick in its initial orientation.

```text
brickcli project render brick MATERIALIZED_BRICK_REFERENCE [options]
```

The reference can be an unqualified materialized brick ID, or
`library-id.materialized-brick-id` when a project links multiple asset
libraries.

Single-image options:

- `--output-file PATH`: output file path. Defaults to `out.png`.
- `--open`: open the rendered image in the system default viewer.

Examples:

```bash
brickcli project --project-dir examples/basic/project render brick brick-01-default
brickcli project --project-dir examples/basic/project render brick brick-03-two-color --output-file sliced.png
brickcli project --project-dir examples/basic/project render brick brick-02-default --width-px 800 --height-px 600 --open
```

### `render connection`

Renders two materialized bricks in the final connected state.

```text
brickcli project render connection --base BRICK@PORT --moving BRICK@PORT [options]
```

Connection references use:

```text
<materialized-brick-reference>@<connection-name>
```

If the materialized brick reference is library-qualified, dots stay inside the
brick reference, for example `example.brick-01-default@right`.

Connection-specific options:

- `--base BRICK@PORT`: already-placed reference brick and port.
- `--moving BRICK@PORT`: brick and port to connect to the base.
- `--rotation-index N`: discrete rotation choice for a discrete symmetry.
- `--rotation-angle-deg N`: continuous rotation choice in degrees.

Single-image options:

- `--output-file PATH`: output file path. Defaults to `out.png`.
- `--open`: open the rendered image in the system default viewer.

Examples:

```bash
brickcli project --project-dir examples/basic/project render connection \
  --base brick-03-two-color@top \
  --moving brick-02-default@bottom

brickcli project --project-dir examples/basic/project render connection \
  --base brick-01-default@right \
  --moving brick-02-default@top \
  --rotation-index 2 \
  --output-file connected.png
```

### `render enactment`

Renders one step of an explicit connection enactment.

```text
brickcli project render enactment --base BRICK@PORT --moving BRICK@PORT --step N [options]
```

Step `0` is the initial shown state. Each later step advances one configured
enactment transformation toward the final connected state.

Connection enactments are defined on connection ports in project configuration.
They are written in the port's local coordinate system and interpreted as play
steps from the initial shown placement to the connected placement.

Connection-specific options:

- `--base BRICK@PORT`: already-placed reference brick and port.
- `--moving BRICK@PORT`: brick and port to connect to the base.
- `--step N`: non-negative enactment step index to render.
- `--rotation-index N`: discrete rotation choice for a discrete symmetry.
- `--rotation-angle-deg N`: continuous rotation choice in degrees.

Single-image options:

- `--output-file PATH`: output file path. Defaults to `out.png`.
- `--open`: open the rendered image in the system default viewer.

Examples:

```bash
brickcli project --project-dir examples/basic/project render enactment \
  --base brick-03-two-color@top \
  --moving brick-02-default@bottom \
  --step 0

brickcli project --project-dir examples/basic/project render enactment \
  --base brick-01-default@right \
  --moving brick-02-default@top \
  --step 0 \
  --output-file enactment-start.png \
  --open
```

### `render all`

Renders every materialized brick in the project.

```text
brickcli project render all --output-dir DIR [options]
```

Each output file is named from the materialized brick ID:

```text
<output-dir>/<materialized-brick-id>.png
```

Examples:

```bash
brickcli project --project-dir examples/basic/project render all --output-dir renders
brickcli project --project-dir examples/basic/project render all --output-dir renders --render-preset manual-step
```

`render all` does not currently support `--open`; it writes a batch of files.

## Manual Commands

```text
brickcli project manual {validate,compile} ...
```

Manual commands operate on `.bams` scripts. Source paths are project-relative
unless an absolute path is supplied.

See [BAMS manual scripts](bams.md) for the script syntax and
[Architecture](../../internal/architecture/index.md#manual-runtime) for contributor-oriented
details about manual compilation.

### `manual validate`

Validates a BAMS manual script.

```text
brickcli project manual validate SOURCE_FILE [--syntax-only] [--manual-style ID] [--set SET_ID] [--mixed]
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
brickcli project --project-dir examples/basic/project manual validate three-block-line --syntax-only
brickcli project --project-dir examples/basic/project manual validate three-block-line
brickcli project --project-dir examples/basic/project manual validate \
  set-001-three-block-line \
  --set set-001
```

### `manual compile`

Compiles a BAMS manual script into a reusable image bundle.

```text
brickcli project manual compile MANUAL_ID --output-dir DIR [--manual-style ID] [--set SET_ID] [--mixed]
```

Arguments:

- `MANUAL_ID`: ID declared by the BAMS script.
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
brickcli project --project-dir examples/basic/project manual compile \
  three-block-line \
  --manual-style default-manual \
  --output-dir reports/three-block-line-manual
```

## Document Commands

```text
brickcli project document {validate,compile-manuals,render} ...
```

Document commands operate on YAML files discovered in project-level
`documents/` directories or set-level `documents/` directories. Use `--set` when
the document belongs to a brick set.

See [Document configuration](document-configuration.md) for the YAML format.

### Common Document Build Arguments

These arguments are available on `compile-manuals` and `render`:

- `--compiled-manuals-dir DIR`: base directory for compiled manual bundles. If
  omitted, `bricklib` uses
  `~/.bricklib/cache/projects/<project-id>/manuals`.
- `--manual-compilation MODE`: controls manual-source handling. Supported modes
  are `compile-only`, `require-compiled`, `compile-if-stale`, and
  `force-compile`.

`cli.yaml` may provide `document-output-dir` and `manual-compilation` defaults.
Command-line arguments override `cli.yaml`.

### `document validate`

Validates one configured document without reading or requiring compiled manual
artifacts.

```text
brickcli project document validate DOCUMENT_ID [--set SET_ID]
```

Example:

```bash
brickcli project --project-dir examples/basic/project document validate instruction-book --set set-001
```

### `document compile-manuals`

Compiles manuals referenced by one document, without exporting the document.

```text
brickcli project document compile-manuals DOCUMENT_ID [--set SET_ID] [build options]
```

Example:

```bash
brickcli project --project-dir examples/basic/project document compile-manuals instruction-book --set set-001
```

### `document render`

Renders a configured document to the selected output format.

```text
brickcli project document render DOCUMENT_ID (--document-format images|pdf|docx | --export-profile PROFILE_ID) [--output-dir DIR] [--set SET_ID] [build options]
```

`--output-dir` is the base output directory for every format. When omitted, the
CLI uses `reports/documents`, or the configured `document-output-dir`.

Output paths are derived from the output directory, document ID, and selected
format:

```text
images -> <output-dir>/<document-id>/
pdf    -> <output-dir>/<document-id>.pdf
docx   -> <output-dir>/<document-id>.docx
```

`--export-profile` selects reusable format-specific settings from
`document-export-profiles/` and infers the output format. If a profile is
configured as the default for an explicitly selected format in `cli.yaml`, it
is applied automatically.

Example:

```bash
brickcli project --project-dir examples/basic/project document render instruction-book --set set-001 --document-format pdf
brickcli project --project-dir examples/basic/project document render instruction-book --set set-001 --document-format images --output-dir reports/manual-test
```

## Video Commands

Video commands operate on project-level YAML files discovered in `videos/`.
Render commands select a reusable export profile from `video-export-profiles/`.

See [Video configuration](video.md) for the YAML format.

### `video render`

Renders a configured video using the selected export profile.

```text
brickcli project video render VIDEO_ID --export-profile PROFILE_ID [--output FILE] [--frames-dir DIR] [--keep-frames] [--ffmpeg PATH]
```

When `--output` is omitted, the CLI writes to the project video cache under
`~/.bricklib/cache/projects/<project-id>/videos`. Frame files are temporary
unless `--keep-frames` is set. Use `--frames-dir` with `--keep-frames` to choose
where those numbered frame images are retained.

Example:

```bash
brickcli project --project-dir examples/basic/project video render three-block-line-guide \
  --export-profile screen-1080p \
  --output reports/three-block-line-guide.mp4
```

## Viewer Support

The `--open` flag uses the operating system's default viewer:

- macOS: `open`
- Windows: `os.startfile`
- Linux: `xdg-open`, with `gio open` as a fallback

If no opener is available, the render still produces the image, then the CLI
reports the open failure.

## Compositions

Render all saved views as named PNGs or select one with `--view right`.

```sh
just cli project --project-dir examples/basic/project render composition assembled-line --output-dir build/line
```

Use `--render-role preview` to check the preview settings or omit it to use
the composition export renderer. Use `--renderer-preset ID` to select one renderer
for all views. Either flag overrides the `renderer-preset` field of a named
CLI render preset selected with `--render-preset NAME`.
The composition retains its own framing, lighting and output dimensions.

To create a composition beside a manual, use its ID and a new composition ID.
If multiple groups remain, the command lists the choices for `--group`.
Add `--manual-style` to select the initial style or `--update` to refresh
placements in an existing composition while retaining its views.

```sh
just cli project --project-dir examples/basic/project manual export-composition three-block-line showcase --group subassembly-1
```
