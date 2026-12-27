# Project Configuration

A `bricklib` project points to one or more reusable asset libraries and adds
manual-specific project data on top. Asset libraries contain reusable bricks,
materials, connection ports, cameras, lights, and scene styles. Projects contain
`project.yaml`, CLI defaults, manual styles, manuals, and optional brick sets.

The [basic example](../../../examples/basic) is the best executable reference for
the current format. Its project root is [`../../../examples/basic/project`](../../../examples/basic/project)
and its linked asset library is
[`../../../examples/basic/asset-library`](../../../examples/basic/asset-library).

## Startup files

Edit `project.yaml` and optional `orchestration.yaml` on disk, then restart
`brickserver` to load the project and initialize the scheduler with the new
settings. Studio and the configuration API support editing `studio.yaml` and
`cli.yaml` only. In Docker, Compose controls worker process counts.

## Studio defaults

Save shared Studio selections in [studio.yaml](../../../examples/basic/project/studio.yaml)
beside `project.yaml`. The file is optional. Only `version` is required when present.
All values below refer to presets in the example library. Pick any valid ID of the
corresponding kind in your project.

```yaml
version: 2
defaults:
  preview_renderer_preset_id: standard
  export_renderer_preset_id: standard
  scene_preset_id: default-trimetric
  camera_preset_id: default-trimetric
  lighting_preset_id: default-studio
brick_profile:
  scene_preset_id: default-trimetric-flat
composition:
  scene_preset_id: default-trimetric
```

- **Default scene** supplies Studio asset previews and the initial scene for
  renderer previews and geometry stashes. Without a configured scene, Studio
  uses the first available scene. An explicit selection takes precedence.
- **Camera and lighting** initialize new scene presets. If omitted, the editor
  uses the first available preset of the corresponding kind. Existing scenes
  change only when you edit them.
- **Brick Profile** selects the scene for geometry and materialized brick cards,
  including expanded previews and PNG downloads. Profile layout, auxiliary views,
  background and disabled floor and shadows retain their own rules.
- **Composition** sets the initial scene for new compositions, including
  empty compositions and those created from sets or materialized brick stashes.
  A stash uses its selected scene. Manual export uses the manual style's scene
  when available. Choose another scene in either workflow to override it.
  Updating an existing composition preserves its scene and views.

### Rendering contexts

Use the same flat sections in `studio.yaml` and `cli.yaml`. Each application
reads its own file. All three fields inherit independently from `defaults`.
An unset renderer uses built-in Pyrender. An explicitly missing reference is an error.

| Sections | Supported fields |
| --- | --- |
| `materialized_brick`, `brick_profile`, `composition`, `manual`, `document`, `video`, `connection`, `enactment` | `scene_preset_id`, `preview_renderer_preset_id`, `export_renderer_preset_id` |
| `brick_geometry`, `material`, `connection_port`, `camera_preset`, `lighting_preset`, `stash` | Scene and preview renderer |
| `scene_preset` | Preview renderer for the scene being edited |
| `renderer_preset` | Scene for the renderer being edited |

The outer operation chooses the renderer for all its images. A video can
render a manual with a different engine from standalone manual compilation.
Authored views, panels and clips keep their own scenes. Explicit runtime
selections override the applicable defaults for that request only.

### Migrate from version 1

Review the project and any other projects sharing its libraries together.
Run the following command from the repository root to inspect proposed changes.

```sh
just _run python tools/migrate_rendering.py path/to/project
```

If scene assignments disagree, supply `--mapping path/to/choices.yaml`
with a `defaults` section and any context overrides using the fields above.
Existing explicit config selections take precedence. Review mixed-scene exports
carefully, since one renderer now applies across views and clips.
Repeat with `--apply` to update both files and remove renderer references
from the linked scenes. The utility serializes changed YAML files again,
so review formatting and comments in version control. Repeating the migration
with the same inputs makes no further changes.

## Model directories

Each library can supply one or more directories relative to its own root.

```yaml
libraries:
  - id: example
    path: ../asset-library
    model_directories: [bricks, incoming]
    geometry_id_pattern: '^([A-Z]+[0-9]+)(?:_|$)'
```

Studio scans these directories recursively for `.3mf` files, ignoring extension
case. The optional regular expression uses its first capture from the filename
stem for the initial geometry ID. For example, `AT123_corner.3mf` suggests `AT123`.
Without a match Studio uses the stem. Suggestions replace punctuation with hyphens
and avoid occupied IDs and source names.

When directories are configured, validation requires every brick geometry filename
to resolve to a file within them. Each directory must exist inside the library.
Geometry filenames remain relative to the library, for example `bricks/block.3mf`.
Multiple definitions may share a file. Omitting the list or using an empty list
keeps the free-text filename editor and disables discovery and directory validation
for that library. See [Studio](studio.md#define-geometry-for-a-model).

## Materialized brick IDs

In [Studio's Materializations pane](studio.md#create-materialized-bricks), the default
suggestion joins the geometry and material IDs with a hyphen. To shorten material
names, configure the library that owns the geometry.

```yaml
libraries:
  - id: at
    path: ../assets
    materialized_brick_id:
      template: '{geometry_id}-{material_code}'
      material_pattern: '^filament-([0-9]+)$'
      material_replacement: 'f\1'
```

This example suggests `AT10001-f001` for `AT10001` and `filament-001`. Use single
quotes to keep the backreference intact. Supply the pattern and replacement
together. The first regular expression match is replaced to obtain
`{material_code}`. With no match or no substitution rule, the code is the full
material ID. The template can also use `{material_id}` for the unchanged ID.
Studio adds `-2`, `-3` and so on for occupied IDs or filenames. These settings
only affect suggestions.

## Directory Layout

```text
examples/basic/
  asset-library/
    variables/
      block_size.yaml
    bricks/
      block.3mf
      connector.3mf
    connection-primitives/
      keyed-star-8.yaml
    connection-ports/
      block-socket.yaml
      connector-half.yaml
    brick-geometries/
      brick-01-block.yaml
    materials/
      example-material.yaml
    materialized-bricks/
      brick-01-block.yaml
    camera-presets/
      default-trimetric.yaml
    renderer-presets/
    lighting-presets/
      default-studio.yaml
    scene-presets/
      default-trimetric.yaml
    transform-templates/
      block-half-up.yaml
  project/
    project.yaml
    cli.yaml
    orchestration.yaml
    manual-styles/
      default-manual.yaml
    page-formats/
      a5-landscape-booklet.yaml
    document-export-profiles/
      screen-pdf.yaml
    transition-styles/
    video-export-profiles/
      h264-1080p.yaml
    manual-animation-styles/
      default-motion.yaml
    compositions/
      assembled-line.yaml
    manuals/
      three-block-line.bams
    documents/
      instruction-book.yaml
    videos/
      build-guide.yaml
    sets/
      set-001-basic-bricks/
        set.yaml
        manuals/
          three-block-line.bams
        documents/
          set-booklet.yaml
```

## Project Root

Every structured project has a root-level `project.yaml`:

```yaml
id: example-project
description: Example project using the bundled brick asset library.
libraries:
  - id: example
    path: ../asset-library
    description: Example brick assets used by the demo manuals.
```

`libraries[*].id` is a project-local library reference and must be unique within
one project. `libraries[*].path` is relative to the project root unless
absolute.

Cache directories are runtime/user settings, not project configuration. When no
cache root is configured at runtime, `bricklib` uses `~/.bricklib/cache`.
Project-scoped caches live below `projects/<project-id>/`, with UI previews in
`previews/ui`, compiled manuals in `manuals`, and document caches in
`documents`.
The brick-geometry preview color is a browser UI setting, not a project
configuration field; the UI default is `#E19F5A`.

Project-level manuals live in `manuals/`. Project-level document configurations
live in `documents/`. Project-level manual styles live in `manual-styles/`.
Reusable page formats live in `page-formats/`. Sets live in `sets/`, with one
folder per set. Reusable format-specific document export settings live in
`document-export-profiles/`. Video compositions live in `videos/`, reusable
video export settings live in `video-export-profiles/`, and reusable manual
animation styles live in `manual-animation-styles/`.
Manual-animation overlay font sizes, placement offsets, and slide distances use
ratios of the shorter video frame edge rather than pixels; see
`docs/video.md#manual-animation-styles` for the asset syntax.
A set folder's name is only a storage path; the set ID comes
from `set.yaml`, so folders may use human-friendly names such as
`set-001-skyscraper`.

### Distance literals

To require named distances, add the following to `project.yaml`.

```yaml
policies:
  distance_literals: variables-only
```

The default, `unrestricted`, allows literal distances wherever the formula
accepts a length. With `variables-only`, only library variable definitions may
contain numbers with `mm` or `m` units. The rule applies to every linked
library, including geometry offsets, ports and transform templates, and to
project and set BAMS formulas. Each project applies its own policy to shared
libraries.

For example, replace `[width] + 2 mm` with `[width] + [clearance]` and define
`clearance` in the library. Replace `0 mm` with `0`. Unitless factors and
angles such as `22.5 deg` remain valid. See the [formula guide](formula.md#variables).

Run `brickcli project --project-dir PATH validate` to check the project.
Studio checks proposed policy changes and staged asset edits before saving.

## Asset Library

Reusable asset items live in their own file inside a type-specific subdirectory.

Every library-level asset may define optional `tags`, a list of strings used for
project-scoped library searches:

```yaml
id: brick-01-default
tags:
  - block
  - starter
```

Required asset-library sections:

| Path | Contents |
| --- | --- |
| `variables/` | Shared formula variables for this asset library. |
| `connection-primitives/` | Atomic connection capabilities and rotation symmetry. |
| `connection-ports/` | Provided and accepted primitives, plus optional enactments. |
| `brick-geometries/` | Model file references, model offsets, and named connections. |
| `materials/` | Visual material definitions. |
| `materialized-bricks/` | Brick geometries with materials applied. |
| `camera-presets/` | Reusable camera definitions. |
| `renderer-presets/` | Rendering engines and their settings. |
| `lighting-presets/` | Reusable lighting definitions. |
| `scene-presets/` | Reusable visual scene styles. |
| `transform-templates/` | Reusable copy-by-value transformation templates. |

Optional project-level configuration:

| Path | Contents |
| --- | --- |
| `cli.yaml` | CLI defaults and named CLI render presets. |
| `orchestration.yaml` | Server worker pools and worker capabilities for preview and export tasks. |
| `compositions/` | [Saved brick arrangements and views](#compositions), also available in a set. |
| `manual-styles/` | Reusable visual styles for compiled manual images. |
| `transition-styles/` | Reusable [arrangement animation](video.md#arrangement-animations) motion settings. |
| `manual-animation-styles/` | Reusable motion and overlay styles for manual-derived video clips. |
| `page-formats/` | Reusable physical page sizes, margins, bleed, safe area, and document DPI. |
| `document-export-profiles/` | Reusable format-specific document export settings. |
| `video-export-profiles/` | Reusable technical video export settings such as frame size, frame rate, container, and codec. |

Optional manual source files:

| Path | Contents |
| --- | --- |
| `manuals/` | BAMS manual scripts with the `.bams` extension. |

Optional document configuration files:

| Path | Contents |
| --- | --- |
| `documents/` | YAML document configurations with document IDs and paged layout settings. |
| `videos/` | YAML video compositions with video IDs and ordered clip settings. |

## Brick Sets

A brick set is a project-local subset of materialized bricks. It maps
set-local aliases to materialized brick references, records the number of
physical bricks included for each alias, and may contain set-local manuals.

```yaml
id: set-001
description: Basic example set with block, connector, and two-color block bricks.
bricks:
  - alias: block
    materialized_brick_id: brick-01-default
    count: 4
  - alias: connector
    materialized_brick_id: brick-02-default
    count: 4
  - alias: two-color-block
    materialized_brick_id: brick-03-two-color
    count: 2
```

Each row requires a non-negative integer `count`. Zero keeps the alias
available for drafting. Add an optional non-negative integer `extra_count`
for replacement parts. It defaults to zero. A row with `count: 4` and
`extra_count: 2` provides four copies for building and six for packing.

Set-local manuals live in the set folder's `manuals/` directory. They reference
aliases with `$alias`, for example `$block`. Project-level manuals normally use
global materialized brick references with `$$materialized-brick-id`.

Set-local documents live in the set folder's `documents/` directory. Document
paths in document YAML files are relative to the project root, including manual
script paths and image source paths.

Aliases must be unique within one set. Set IDs must be unique within one project.

When a project links multiple libraries, global references may be qualified with
the project-local library reference: `$$library-id.materialized-brick-id`.
Set-qualified aliases in mixed mode use `$set-id.alias`.

IDs are serialized as flat strings:

```yaml
id: brick-01
```

not as nested objects.

## Documents

Document YAML files describe paged output such as instruction books. They can
live at project level or inside a brick set. The ID is read from the YAML file,
not from the filename. Physical page details should usually live in reusable
project-level `page-formats/` files:

```yaml
id: booklet
page_size:
  width: {value: "210", unit: millimeters}
  height: {value: "297", unit: millimeters}
resolution:
  dpi: 300
margins:
  default:
    top: {value: "12", unit: millimeters}
    right: {value: "12", unit: millimeters}
    bottom: {value: "12", unit: millimeters}
    left: {value: "12", unit: millimeters}
```

Documents reference page formats by ID:

```yaml
id: instruction-book
description: Example instruction book.
spec:
  page_format: booklet
  page_count_policy:
    multiple_of: 4
  sections:
    - name: build
      type: manual
      manual:
        id: three-block-line
      manual_style:
        id: default-manual
      layout:
        type: grid
        columns: 2
        rows: 2
        image_scaling:
          mode: fit
        require_aspect_match: false
```

Supported document section types include manual sections, gallery sections,
layered pages, and set inventory sections. Manual sections are referenced by
manual asset ID. Gallery sections read passive image sources such as image
directories and explicit image lists. Compiled manual cache directories and
compilation behavior are command inputs, not portable project configuration.
Supported layouts currently include fixed grids and layered pages.

## Variables

Each file in `variables/` defines one shared formula variable.

```yaml
id: block_size
value: 20 mm
```

Formulas reference variable IDs with bracket syntax:

```yaml
dz: "[block_size] / 2"
```

See [Formula syntax](formula.md) for operators, units, and supported functions.

## Transformations

Transformations are used for brick model offsets, connection offsets, and
transform templates. A transformation is always a flat sequence of atomic steps:

```yaml
steps:
  - type: translation
    vector:
      dx: "0"
      dy: "0"
      dz: "[block_size] / 2"
  - type: rotation
    axis:
      origin:
        x: "0"
        y: "0"
        z: "0"
      vector:
        dx: "1"
        dy: "0"
        dz: "0"
    angle: 180 deg
```

An identity step is available when an explicit no-op step is useful:

```yaml
steps:
  - type: identity
```

Translation step:

```yaml
- type: translation
  vector:
    dx: "0"
    dy: "0"
    dz: "[block_size] / 2"
```

Rotation step:

```yaml
- type: rotation
  axis:
    origin:
      x: "0"
      y: "0"
      z: "0"
    vector:
      dx: "1"
      dy: "0"
      dz: "0"
  angle: 180 deg
```

Connection enactments store the same atomic step objects directly in their
`steps` list.

## Transform Templates

Each file in `transform-templates/` defines one reusable transformation template.
Templates are assets for browsing, tagging, and editing, but they are intended to
be copied into other editable fields rather than referenced by ID.

```yaml
id: block-half-up
transformation:
  steps:
    - type: translation
      vector:
        dx: "0"
        dy: "0"
        dz: "[block_size] / 2"
tags:
  - placement
  - block
```

## Connection Primitives

A connection primitive defines an atomic compatibility capability. Rotation
symmetry controls the valid rotation choices when two compatible ports connect.

Discrete rotation symmetry:

```yaml
id: keyed-star-8
rotation_symmetry:
  type: discrete
  rotation_count: 8
```

Continuous rotation symmetry:

```yaml
id: free-pin
rotation_symmetry:
  type: continuous
```

## Connection Ports

A connection port describes what a brick connection can provide or accept.

```yaml
id: connector-half
provided_primitives:
  - primitive_id: keyed-star-8
    frame:
      origin: {x: "0", y: "0", z: "0"}
      direction: {dx: "0", dy: "0", dz: "1"}
      reference_direction: {dx: "1", dy: "0", dz: "0"}
    rotation_offset: 0 deg
accepted_primitives: []
```

An accepting socket uses the same primitive under `accepted_primitives`. Its
frame direction should face the matching provider direction:

```yaml
id: block-socket
provided_primitives: []
accepted_primitives:
  - primitive_id: keyed-star-8
    frame:
      origin: {x: "0", y: "0", z: "0"}
      direction: {dx: "0", dy: "0", dz: "-1"}
      reference_direction: {dx: "1", dy: "0", dz: "0"}
    rotation_offset: 0 deg
```

The placement `frame` locates and orients the primitive inside the port's local
coordinates:

- `origin` is the primitive center point in port coordinates.
- `direction` is the mating axis direction. Provider and acceptor placements for
  the same primitive should generally point in opposite directions.
- `reference_direction` is a second perpendicular direction that resolves the
  port's clocking around `direction`.
- `rotation_offset` rotates the primitive around `direction` after the frame is
  aligned.

### Connection Enactments

Ports may define enactment steps for showing how a connection is made.

```yaml
enactments:
  - subject_role: provider
    steps:
      - type: translation
        vector:
          dx: "0"
          dy: "0"
          dz: "[block_size]"
```

Important details:

- The first enactment in a port's list is its default. Its `name` may be omitted
  or may name the default for explicit selection.
- Additional named enactments are selectable from BAMS with
  `enactment = 'name'`.
- Implicit and named selection checks the provider port first, then the acceptor
  port when it is a different port type.
- Steps are written in the defining port's local coordinate system.
- Steps describe motion from the initial shown placement to the connected
  placement.
- If the enactment is defined for the opposite participant role, the steps are
  applied inverted.
- `subject_role` is `provider` or `acceptor`.

## Brick Geometries

A brick geometry points to a model file and names the connection locations on
that model.

```yaml
id: brick-02
filename: bricks/connector.3mf
offset:
  steps:
    - type: identity
connections:
  - name: top
    offset:
      steps:
        - type: identity
    connection_port_id: connector-half
  - name: bottom
    offset:
      steps:
        - type: rotation
          axis:
            origin: {x: "0", y: "0", z: "0"}
            vector: {dx: "1", dy: "0", dz: "0"}
          angle: 180 deg
    connection_port_id: connector-half
```

`filename` is relative to the asset library root. When a project links an asset
library, the loader resolves model paths so renderers can still load the files
from the project root.

The brick geometry `offset` transforms the raw model file coordinates into the
brick-local coordinate system used by assembly placement. Connection offsets are
authored relative to that offset brick-local coordinate system.

The connection `offset` transforms from the offset brick-local coordinates to
the connection port's local coordinates.

### Print direction

Optional `bevel_radius_mm` overrides the material's simulated edge rounding
for every part of this geometry. Omit it to inherit each material's radius.
Use `bevel_radius_mm: 0` for sharp edges, even on a rounded material.

Optional `print_direction` sets the build direction for every material with
print layers enabled on this geometry. Omit it to use each material's default.
Use the original model coordinates, before the geometry offset. The direction
rotates with the brick and leaves placement, ports and model files unchanged.

For a window lying flat with its broad face in the XZ plane, use
`print_direction: {dx: 0, dy: 1, dz: 0}`. For an inclined face, use unitless
numbers or project formulas. For example, a 30° tilt from Z toward Y uses

```yaml
print_direction:
  dx: "0"
  dy: "sin(30 deg)"
  dz: "cos(30 deg)"
```

Both renderers normalize the evaluated vector. Its magnitude does not
change layer spacing. Zero-length vectors and components with units are invalid.

## Materials

Materials describe renderable appearance.

```yaml
id: example-material
type: pla
vendor_info:
  vendor_name: null
  vendor_material_id: null
  vendor_material_name: null
representation:
  color: "#3094ff"
  opacity: 1
  metallic: 0
  roughness: 0.65
  surface_texture:
    enabled: true
    scale_mm: 0.15
    color_variation: 0.055
    roughness_variation: 0.055
    normal_strength: 0.045
  specks:
    - color: "#152030"
      size: 0.35
      coverage: 0.04
    - color: "#FFFFFF"
      size: 0.18
      coverage: 0.08
```

`opacity`, `metallic`, and `roughness` are optional. `opacity` defaults to
`1.0`, `metallic` defaults to `0.0`, and `roughness` defaults to `0.65`.

Optional `representation.bevel_radius_mm` sets the simulated edge radius in
millimeters. Use a finite nonnegative number. Zero disables rounding and
omitting the field uses 0.12 mm. A brick geometry can override this value.

Optional `specular_strength` controls nonmetallic reflections on opaque and
transmissive materials. The range is 0 to 1. The default of 0.5 gives the
natural reflectance for the index of refraction. At normal incidence, 1
doubles that reflectance. Use lower roughness for sharper reflections.

Use optional `transmission` for clear or frosted plastic. This example
models an ice-blue printed insert with a 0.2 mm layer pitch.

```yaml
representation:
  color: "#C6E2F6"
  opacity: 1
  metallic: 0
  roughness: 0.08
  specular_strength: 0.5
  bevel_radius_mm: 0.20
  transmission:
    weight: 0.92
    ior: 1.47
    haze: 0.25
  print_layers:
    enabled: true
    layer_height_mm: 0.2
    strength: 0.12
    direction: {dx: 0, dy: 0, dz: 1}
```

- `weight` is required within `transmission`. It ranges from 0 to 1.
  Zero or omission of the section disables transmission.
- `ior` is the index of refraction, from 1 to 3. It defaults to 1.47.
- `haze` ranges from 0 to 1 and defaults to 0. It adds blur through the
  plastic while preserving the sharpness of front surface reflections.
  Surface roughness and print layers can still distort the view at zero haze.
- Optional `print_layers` works independently of grain and transmission.
  The example shows its defaults. Use `enabled: false` to retain settings
  without rendering ridges. Height is the pitch in mm (0.001 to 10).
  Strength ranges from 0 to 5. Zero removes the effect. Higher values
  accentuate the ridges without changing layer spacing.
  Direction is a nonzero vector with three finite numeric components.
  The default is local Z. Axis shorthand (`x`, `y`, `z`) remains valid.
  Ridges run perpendicular to the [effective build direction](#print-direction).
  Geometry overrides only the direction, preserving material height and strength.
  Without this section, only legacy transmissive materials with positive
  `transmission.layer_height_mm` have ridges. Studio migrates that pitch
  when you edit the material in the structured editor.
- `roughness` controls the spread of reflected and transmitted light.
  Increasing it softens distant details. Keep `opacity` at 1 for a solid
  pane. It independently controls surface coverage for faded depictions.

These values are visual starting points. See [rendering differences](rendering.md#translucent-materials)
for the preview and export approximations.

When `surface_texture` is omitted, opaque `pla` materials use the fine grain
shown above. Other materials stay smooth. Use `surface_texture: {enabled: false}`
to make PLA smooth, or `surface_texture: {}` to enable grain on any material.

- `scale_mm` sets the fine grain scale from 0.001 to 1000 millimeters.
- `color_variation` modulates the base color in linear RGB.
- `roughness_variation` varies the base roughness across the surface.
- `normal_strength` changes the apparent relief under lighting without altering geometry.

The last three controls range from 0 to 1. Set one to 0 to disable its effect.
Omit `specks` or use `[]` to remove colored inclusions. Each entry requires an RGB
`color`, a positive particle diameter `size` in millimeters and a
`coverage` fraction between 0 and 1. Total coverage may reach 1.
The example targets 4% dark and 8% white. Actual coverage varies across
the surface. Specks share the material's opacity, metallic and roughness.

## Materialized Bricks

A materialized brick applies one or more materials to a brick geometry.

Single material:

```yaml
id: brick-01-default
geometry_id: brick-01
materialization:
  type: single
  material_id: example-material
```

Multi-material:

```yaml
id: brick-03-two-color
geometry_id: brick-03
materialization:
  type: multi
  materialized_parts:
    - part_id: "2"
      material_id: example-material
    - part_id: "3"
      material_id: example-accent-material
```

For multi-material bricks, `part_id` must match a named part in the loaded model.

## Camera Presets

Directional camera:

```yaml
id: default-trimetric
camera:
  type: directional
  direction:
    dx: "-1"
    dy: "0.65"
    dz: "-0.45"
  up:
    dx: "0"
    dy: "0"
    dz: "1"
```

Positional camera:

```yaml
id: close-camera
camera:
  type: positional
  position:
    x: "[block_size] * 2"
    y: "-[block_size] * 3"
    z: "[block_size] * 1.75"
  target: {x: "0", y: "0", z: "0"}
  up: {dx: "0", dy: "0", dz: "1"}
  field_of_view: 35 deg
```

## Lighting Presets

```yaml
id: default-studio
reflection_environment:
  mode: product-studio
  exposure_ev: 0
  rotation_degrees: 0
  contrast: 1
  strip_intensity: 1
  orientation: world
lights:
  - type: ambient
    color: "#FFFFFF"
    intensity: 0.25
    hemisphere_strength: 0.65
    occlusion_strength: 0.85
    reflection_strength: 0.65
  - type: directional
    color: "#FFFFFF"
    intensity: 2
    casts_shadows: true
    angular_size_degrees: 6
    direction: {dx: "-1", dy: "0.5", dz: "-1"}
```

The optional `reflection_environment` applies to the whole lighting preset.
Omitting it or choosing `current` keeps the original studio. The other modes
need at least one ambient light with positive intensity and reflection strength.

| Field | Values and defaults |
| --- | --- |
| `mode` | Required in this section. Choose `current`, `soft-studio` for broad rectangular lights, `product-studio` for additional strips and dark panels, or `high-contrast` for a darker surrounding studio. |
| `exposure_ev` | −6 to 6, default 0. Each additional stop doubles reflected radiance. |
| `rotation_degrees` | −360 to 360, default 0. Rotate around the studio's vertical axis. |
| `contrast` | 0 to 1, default 1. Lower values bring panel brightness closer together. |
| `strip_intensity` | 0 to 4, default 1. Zero removes narrow lights in the product and high-contrast modes. |
| `orientation` | `world` (default) keeps the axes fixed. `camera` turns the studio with the current view. |

Supported light types:

- `ambient`
- `directional`
- `point`

Ambient lights accept three optional strengths between 0 and 1. Existing lights
use the defaults shown above. Set all three to 0 for uniform ambient light.

- `hemisphere_strength` controls how much less ambient light reaches downward
  faces. At 0.65, upward faces receive 100%, vertical faces 67.5% and downward
  faces 35% before occlusion.
- `occlusion_strength` controls how much ambient light nearby geometry can
  block. At 0.85, fully occluded surfaces retain 15% of their ambient light.
- `reflection_strength` controls the brightness of studio reflections on brick
  surfaces. At 0, the light contributes only diffuse ambient lighting.

The scene controls direct shadows globally. Directional and point lights
can opt out individually. Point-light shadows require Cycles.
`casts_shadows` defaults to `true`. Set it to `false` on a fill light to keep its
illumination without a second shadow. For directional lights, `angular_size_degrees` sets the apparent
diameter of the light from 0 to 90 degrees. Existing presets use 6 degrees
when the field is omitted. Use 0 for hard shadows.

## Renderer Presets

Store one YAML file per preset in the asset library's `renderer-presets/`
directory. Existing libraries can omit this directory.

```yaml
id: cycles-standard
engine: cycles
settings:
  max_samples: 64
  denoising: true
```

Omitted settings use the defaults below. Unknown keys and unsupported choices
are rejected. Engine availability depends on the [render host](rendering.md#renderer-presets).

### Cycles settings

| Setting | Default | Choices |
| --- | --- | --- |
| `max_samples` | 64 | 16, 32, 64, 128, 256, 512, 1024 |
| `adaptive_sampling` | true | true, false |
| `noise_threshold` | 0.035 | 0.1, 0.05, 0.035, 0.02, 0.01, 0.005, 0.001 |
| `min_samples` | 8 | auto, 4, 8, 16, 32, 64 |
| `denoising` | true | true, false |
| `max_bounces` | auto | auto, 4, 6, 8, 10, 12, 16, 24 |
| `diffuse_bounces` | 3 | 0, 1, 2, 3, 4, 6, 8 |
| `glossy_bounces` | 2 | 0, 1, 2, 3, 4, 6, 8 |
| `transmission_bounces` | auto | auto, 2, 4, 6, 8, 12, 16, 24 |
| `bevel_samples` | 4 | 1, 2, 4, 8, 16 |

Adaptive sampling stops early when estimated noise falls below the threshold.
Lower thresholds generally take longer. Minimum samples cannot exceed the
maximum when adaptive sampling is enabled. Auto lets Cycles choose the minimum.
With adaptive sampling off, the threshold and minimum have no effect.

The automatic total bounce limit is 5, rising to 10 for transmissive scenes.
Auto allows 8 transmission events, subject to the total limit. A closed
pane typically consumes two events. Explicit per-type limits must fit an
explicit total limit. Bevel samples control the smoothness of edge highlights
without changing the simulated edge radius.

### Pyrender settings

```yaml
id: print-quality
engine: pyrender
settings:
  supersampling: 2
  shadow_quality: very-high
  occlusion_quality: high
  transmission_quality: very-high
```

All three effect settings default to `high`. Each controls the number of shader
samples. Lighting and material settings still determine the appearance.

| Quality | Soft shadow search / filter | Occlusion directions | Transmission samples |
| --- | ---: | ---: | ---: |
| `low` | 16 / 32 | 8 | 5 |
| `medium` | 32 / 64 | 16 | 9 |
| `high` | 64 / 128 | 24 | 13 |
| `very-high` | 128 / 256 | 48 | 25 |
| `ultra` | — | — | 49 |

`supersampling` accepts 1 (default), 1.5, 2, 3 or 4. The factor applies to
both dimensions before downsampling. At 2×, expect four times as many internal
pixels. Enlarged buffers are limited to 24 million pixels and 8192 pixels per
side. Graphics hardware may impose lower limits.

Automatic previews use the default Pyrender configuration for Cycles, any
supersampling above 1× or any effect above high. Choose **Refresh** or
**Render once** with the corresponding selection to request those settings.

## Scene Presets

A scene preset is a reusable visual style. It references camera and lighting
presets and can define edge styling. Select renderers in the application configuration.

```yaml
id: default-trimetric
camera_preset_id: default-trimetric
lighting_preset_id: default-studio
edge_style:
  shading:
    type: relative
    lightness_delta: -0.45
  crease_angle_degrees: 35
  surface_offset_mm: 0
  width_mm: 0.15
```

Scene presets do not contain output size, padding, or camera framing target.
Those are request-specific and belong in CLI render presets or explicit render
requests. For compiled manuals, reusable output size, padding, framing, buffer
layout, and emphasis defaults belong in manual styles.

## Manual Styles

Manual styles live in `manual-styles/`. They define the reusable visual settings
used when compiling BAMS scripts into manual image bundles.

See [Manual style configuration](manual-configuration.md) for a full example and
the supported settings.

## Project CLI Configuration

`cli.yaml` is optional. It can define defaults for CLI commands without changing
the linked asset libraries or project manual styles.

```yaml
version: 2
defaults:
  render-preset: manual-step
  document-output-dir: reports/documents
  manual-compilation: compile-if-stale
render-presets:
  photo:
    renderer-preset: cycles-standard
  manual-step:
    scene-preset: default-trimetric
    output:
      type: pixel
      size:
        width_px: 200
        height_px: 200
    framing:
      type: fit
      target:
        type: visible-objects
      margin_ratio: 0.16
    opengl-platform: native
    background: "#FFFFFFFF"
```

CLI render presets may contain:

- `scene-preset`
- `camera`
- `lighting`
- `output`
- `framing`
- `renderer-preset` selects an engine configuration for the render request.

- `opengl-platform`: `native`, `egl`, or `osmesa`.
- `background`

CLI document defaults may contain:

- `document-output-dir`: default directory for document exports.
- `manual-compilation`: one of `compile-only`, `require-compiled`,
  `compile-if-stale`, or `force-compile`.

Command-line arguments override values from `cli.yaml`.

Color formats depend on the field. Light colors, material colors, floor colors,
and preview colors use `#RRGGBB`; render backgrounds and fixed edge colors use
`#RRGGBBAA`.

## Project Orchestration Configuration

`orchestration.yaml` is optional. When present, `brickserver` uses it to
configure native worker pools for Studio preview rendering and file
exports. [Docker](../../../infra/docker/README.md) uses the pool capabilities
and sets process counts in Compose. When the file is absent, the server uses
built-in `assembly`, `render` and `video` pools with
the same capabilities and worker counts shown below. Built-in pools leave any
inherited `PYOPENGL_PLATFORM` unchanged; set `opengl-platform` in this file to
pin worker rendering explicitly.

```yaml
version: 1
defaults:
  max-retries: 0
  worker-shutdown-grace-seconds: 5
  video-frame-range-size: 300
  manual-preview-batch-size: 8
pools:
  assembly:
    workers: 1
    capabilities: [project-read, manual-assembly]
  render:
    workers: 4
    opengl-platform: native
    capabilities:
      - project-read
      - opengl-render
      - document-export
      - video-frame-render
    max-tasks-per-worker: 50
  video:
    workers: 1
    capabilities:
      - project-read
      - external-process
      - video-encode
    max-tasks-per-worker: 10
```

Each pool contains:

- `workers`: number of native worker processes in the pool.
- `opengl-platform`: optional pyrender OpenGL platform for worker render tasks:
  `native`, `egl`, or `osmesa`. `native` clears `PYOPENGL_PLATFORM`; `egl` and
  `osmesa` set it inside the worker before render dependencies load.
- `capabilities`: task capabilities the pool may execute.
- `max-tasks-per-worker`: recycle a worker after this many completed tasks.
- `task-timeout-seconds`: optional per-task timeout for that pool.

Defaults contain:

- `max-retries`: retry count for failed tasks that do not set their own retry
  policy.
- `task-timeout-seconds`: optional default timeout for tasks without a pool
  timeout.
- `worker-shutdown-grace-seconds`: graceful shutdown wait before terminating a
  worker.
- `manual-preview-batch-size` limits consecutive uncached steps per render task.
  The default is eight. Smaller batches release workers sooner and reduce the
  amount of work affected by a failure. Studio requests up to eight steps at
  once. A larger server limit applies to clients sending larger requests.
- `video-frame-range-size`: target number of frames per parallel manual-video
  render range. Longer videos are split into near-equal ranges and rendered by
  separate render worker processes. Each range replays the manual only through
  its last required action, without rendering preceding step images, before
  emitting its assigned frames.

The `video-frame-render` capability should belong to render pools only. It keeps
frame-range assembly and OpenGL work on render workers while preserving the
single `video-encode` worker for FFmpeg encoding. The assembly worker prepares
manual previews and plans video ranges. For older project files with a
project-reading `render` pool, the loader supplies a missing `assembly` pool
and removes `opengl-render` from the `video` encoder pool.

On macOS, `native` requires access to WindowServer/display services. Bricklib
serializes native OpenGL context attachment across worker processes, then lets
their established contexts render frames concurrently. Headless
`egl` and `osmesa` modes require matching system OpenGL libraries in addition
to Python packages; if those libraries are missing, worker tasks fail with a
render dependency error.

## Manual Scripts

Project-level assembly manual scripts usually live in `manuals/` and use the
`.bams` extension:

```text
manuals/three-block-line.bams
```

Set-local manual scripts live in `sets/<folder>/manuals/` and usually reference
the set's aliases. BAMS files reference materialized bricks or aliases,
connection names, and project formulas. See [BAMS manual scripts](bams.md) for
the script syntax.

## Compositions

Floor position applies across all views when the scene preset enables a floor.
Set `floor_position` to `bounds` (default) or `geometry` to subtract the
preset offset from the lowest visible bounding box or mesh vertex respectively.
Use `floor_position: fixed` with `floor_z_mm: 0` for a pile resting at world
Z = 0. Only fixed positioning accepts a height and it ignores the preset offset.

A composition stores materialized brick placements and ordered views in
`compositions/*.yaml` under the project or a set. IDs are unique across
both locations. See the [assembled line](../../../examples/basic/project/compositions/assembled-line.yaml).

Every instance has a unique local `id` and a `materialized_brick_id`.
Use a qualified ID such as `example.brick-01-default` to identify a library.
The optional `rotation_degrees` triple rotates about fixed X, Y and Z axes
in that order. Then `position_mm` translates the brick in world coordinates.
Both triples default to zero. Model offsets remain part of the linked geometry.
An empty composition can be saved while editing. Rendering needs a placed brick.

Choose a `scene_preset_id` for lighting, environment and the default camera.
Optional settings include `camera_preset_id`, `width_px`, `height_px` (1600 ×
1200 by default), `background` (RGBA), `floor_color` (RGB) and `framing`.
Each entry in the nonempty `views` list has a unique file-safe ID and may
override these settings. A view's `yaw_degrees` rotates the camera about
world Z, then `pitch_degrees` rotates around the camera's right axis.

For directional cameras, use `framing: {type: fit, margin_ratio: 0.1}` to
include all bricks. Supply `object_ids` to fit selected instances while
keeping all bricks visible. A fixed crop, for example
`framing: {type: fixed, center_mm: [20, 0, 10], width_mm: 40}`, can cut
through objects at the image boundary. Height follows output aspect ratio.
Positional cameras use their own perspective settings and support orbiting.
