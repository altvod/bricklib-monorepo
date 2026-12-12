# Command-Line Interface

`brickcli` is the command-line tool for `bricklib`. It can run a project-backed
HTTP API server, validate projects, evaluate formulas, render bricks and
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
brickcli server [--project-dir PROJECT_DIR] [--host HOST] [--port PORT] [--cache-root-dir DIR] [--render-cache-dir DIR] [--ui]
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
- `--ui`: serve the bundled web UI at `/` in addition to the API.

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
brickcli server --project-dir examples/basic/project
brickcli server --project-dir examples/basic/project --ui
brickcli server --project-dir examples/basic/project --host 0.0.0.0 --port 9000
```

Without `--ui`, console output looks like:

```text
Serving bricklib API at http://127.0.0.1:8765/api
```

With `--ui`, console output includes both links:

```text
Serving bricklib UI at http://127.0.0.1:8765/
Serving bricklib API at http://127.0.0.1:8765/api
```

Initial API endpoints:

| Endpoint | Description |
| --- | --- |
| `GET /api/health` | Server health and loaded project ID. |
| `GET /api/project` | Project overview, linked libraries, and counts. |
| `GET /api/project/tree` | Project tree for navigation panels. |
| `GET /api/libraries/assets` | Asset list filtered by `asset_type`, `library_id`, and repeated `tag` query parameters. |
| `GET /api/previews/capabilities` | Preview availability by editor mode and resolved render cache directory. |
| `GET /api/previews/asset` | Render or reuse cached asset previews. Supports materialized bricks and brick geometries; brick geometries accept `preview_color=#RRGGBB`. |
| `POST /api/previews/asset/draft` | Render or reuse a cached preview from unsaved asset content. Supports materialized bricks and brick geometries. |
| `POST /api/previews/brick-geometry/ports/options` | List compatible brick-geometry matches for a draft brick geometry's ports. |
| `POST /api/previews/brick-geometry/ports/draft` | Render or reuse a cached draft brick-geometry port preview. Supports selected matches, opacities, colors, preview view, and `enact=true` to show matching bricks at their last enactment step. |
| `POST /api/previews/cache/clear` | Clear server-generated UI preview images. |
| `POST /api/operations` | Start a generic background operation, including async file exports. |
| `GET /api/operations/{operation_id}` | Poll a background operation's status. |
| `GET /api/operations/{operation_id}/artifact` | Download the file artifact produced by a successful operation. |
| `GET /api/assets/content` | Asset source content by `owner_type`, `owner_id`, `kind`, and `id`. |
| `GET /api/assets/metadata` | Asset metadata, dependencies, and reverse usages by `owner_type`, `owner_id`, `kind`, and `id`. |
| `GET /api/assets/details` | Asset-specific details by `owner_type`, `owner_id`, `kind`, and `id`. |
| `GET /api/assets/model-parts` | Inspected brick-geometry model parts by `owner_type`, `owner_id`, `kind=brick-geometry`, and `id`. |
| `POST /api/assets/check-update` | Validate edited asset content without saving. |
| `POST /api/assets/save-update` | Validate and save edited asset content, then reload the project. |
| `GET /api/config-files/content` | Editable project config source content by `kind` and `id`. |
| `POST /api/config-files/check-update` | Validate edited project config content without saving. |
| `POST /api/config-files/save-update` | Validate and save edited project config content, then reload the project. |

File export operations currently support document draft exports for single-file
formats, such as `pdf` and `docx`. Multi-file document image export stays a CLI
rendering workflow.

Studio lists background work in its Operations panel. Operations with worker
tasks have an expandable task view showing the task hierarchy, current stage,
progress, worker assignment, retries, duration, and task errors. The collapsed
card continues to show operation-wide aggregate progress.

Variable and material items returned by `GET /api/libraries/assets` include a
`preview` object for web UI preview cards. Variable previews contain the raw
formula, evaluated value, formatted value, and any evaluation error. Material
previews contain the material color hex value, opacity, metallic coefficient,
and roughness coefficient.

Asset update requests use an `asset_ref` object:

```json
{
  "asset_ref": {
    "owner": {"type": "project", "id": "example-project"},
    "kind": "manual",
    "id": "three-block-line"
  },
  "content": "..."
}
```

Config-file update requests use a separate `config_ref` object:

```json
{
  "config_ref": {"kind": "project-config", "id": "project"},
  "content": "..."
}
```

Editable root config files use these refs:

| File | `config_ref.kind` | `config_ref.id` |
| --- | --- | --- |
| `project.yaml` | `project-config` | `project` |
| `cli.yaml` | `cli-config` | `cli` |
| `orchestration.yaml` | `orchestration-config` | `orchestration` |

## Project Commands

```text
brickcli project [--project-dir PROJECT_DIR] {validate,library,set,formula,render,manual,document} ...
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
brickcli project set {validate} ...
```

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
[Architecture](architecture/index.md#manual-runtime) for contributor-oriented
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
