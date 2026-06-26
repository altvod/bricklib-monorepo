# Manual Style Configuration

Manual styles are project-level configuration items stored in `manual-styles/`. A style
defines reusable visual defaults for compiled BAMS manuals. The BAMS file still
describes the procedure; the manual style describes how step images should look.

See also:

- [BAMS manual scripts](bams.md)
- [Project configuration](project-configuration.md)
- [Rendering concepts](rendering.md)
- [Command-line interface](cli.md)

## File Location

```text
example/project/manual-styles/default-manual.yaml
```

Use the style from the CLI:

```bash
brickcli project --project-dir example/project manual compile \
  three-block-line \
  --manual-style default-manual \
  --output-dir reports/three-block-line-manual
```

If no style is specified, `bricklib` uses the first style loaded from
`manual-styles/`.

## Complete Example

```yaml
id: default-manual
subassembly:
  scene_preset_id: default-trimetric
  output:
    type: pixel
    size:
      width_px: 1200
      height_px: 900
  background: "#FFFFFFFF"
  framing:
    type: fit
    target:
      type: visible-objects
    margin_ratio: 0.12
  environment:
    shadows:
      enabled: true
    floor:
      enabled: true
      color: "#F2F2F2"
      opacity: 1
      offset_z: {value: "0", unit: millimeters}
      padding: {value: "40", unit: millimeters}
buffer:
  view:
    kind: counted
    layout:
      type: horizontal
      spacing_px: 24
  count_label:
    mode: only-multiple
    style:
      color: "#262626FF"
      font_size_px: 28
      font:
        type: system
        family: system-sans
        fallbacks:
          - Arial
          - DejaVu Sans
        weight: bold
        slant: roman
    placement:
      anchor: bottom-right
      offset_x_px: -16
      offset_y_px: -14
  scene_preset_id: default-trimetric
  environment:
    shadows:
      enabled: false
    floor:
      enabled: false
  tile_background: "#F5FAFFFF"
  tile_scale_mode: same-scale-step
  collage_output:
    type: pixel
    size:
      width_px: 1200
      height_px: 900
  collage_content_fit: shrink-to-fit
  collage_background: "#F5FAFFFF"
  collage_padding:
    top_px: 0
    right_px: 0
    bottom_px: 0
    left_px: 0
repetition:
  presentation: counted-addition
  count_label:
    mode: only-multiple
  addition_symbol:
    text: "+"
    style:
      color: "#262626FF"
      font_size_px: 640
complex:
  allow: true
  base_margin_ratio: 0.28
  buffer_overlay:
    placement:
      anchor: top-left
      offset_x_px: 16
      offset_y_px: 16
    scale: 0.3
    aspect_ratio: 1.5
    frame:
      border:
        thickness_px: 2
        color: "#262626FF"
        style: dashed
      corners:
        shape: cut
        size_px: 12
  repetition_overlay:
    placement:
      anchor: bottom-right
      offset_x_px: -16
      offset_y_px: -16
    scale: 0.3
render_style:
  default:
    emphasis:
      type: normal
  new:
    emphasis:
      type: normal
  old:
    emphasis:
      type: faded
      target_color: "#DBDBDB"
      coefficient: 0.4
  enactment-base:
    emphasis:
      type: faded
      target_color: "#DBDBDB"
      coefficient: 0.25
  enactment-moving:
    emphasis:
      type: normal
```

## Subassembly Settings

`subassembly` controls rendered subassembly steps:

- `scene_preset_id`: scene preset from `scene-presets/`.
- `output`: pixel or physical render output.
- `background`: scene background color.
- `framing`: camera framing for the step image.
- `environment`: optional shadows and procedural floor settings.

`output` may include padding using the same structure documented in
[Rendering concepts](rendering.md).

Color formats depend on the field. Background and text colors use
`#RRGGBBAA`; floor colors and faded render-style target colors use `#RRGGBB`
because opacity is configured separately.

## Environment Settings

`environment` is available under `subassembly`, `buffer`, and `repetition`. It controls
renderer-level effects that are not assembly objects:

```yaml
environment:
  shadows:
    enabled: true
  floor:
    enabled: true
    color: "#F2F2F2"
    opacity: 1
    offset_z: {value: "0", unit: millimeters}
    padding: {value: "40", unit: millimeters}
```

When shadows are enabled, the renderer derives shadow behavior from the light
sources in the resolved scene preset. Shadows need a receiving surface to be
visible in the usual grounded-scene sense, so they are commonly used with
`floor.enabled: true`. The current pyrender backend supports shadows from
directional light sources; point-light shadows fail with a clear unsupported
feature error.

The floor is a procedural horizontal plane below the visible rendered objects.
`offset_z` lowers it from the minimum object Z coordinate, and `padding` expands
it beyond the visible object footprint. The floor is not an assembly object and
does not affect fit-camera framing.

## Buffer Settings

`buffer` controls steps that show allocated bricks before they are assembled:

- `view`: how the buffer contents are represented.
- `scene_preset_id`: optional scene preset for buffer tiles. If omitted, the
  subassembly scene preset is used.
- `environment`: optional shadows and floor settings for rendered buffer tiles.
  If omitted, the subassembly environment is used.
- `tile_output`: optional per-tile render size. If omitted, it is derived from
  `collage_output`.
- `tile_background`: background used while rendering each brick tile.
- `tile_framing`: optional framing for individual tiles.
- `tile_scale_mode`: `same-scale-step` or `fit-each`.
- `presentation`: how the rendered buffer tiles are composed.

Buffer views support:

- `kind: counted`: one tile per materialized brick type.
- `kind: loose`: one tile per individual allocated brick.

Buffer layouts support:

- `type: horizontal`
- `type: vertical`
- `type: grid`, with a required `columns` value

Count labels are used only by counted buffer views:

- `always`: always show labels, including `x 1`.
- `only-multiple`: show labels only when the count is greater than one.

`only-multiple` is the default count-label mode.

Buffer presentations support:

- `type: collage`: rendered buffer item images are placed directly in the
  composed buffer image.
- `type: framed-tiles`: each rendered buffer item image is placed as an
  individually framed tile before the buffer collage is composed.

Both presentations support:

- `count_label`: count-label mode, text style, and placement for counted views.
- `collage_output`: final buffer image size.
- `collage_content_fit`: `none`, `shrink-to-fit`, or `fit-to-canvas`.
- `collage_background`: background used for the composed buffer image.
- `collage_padding`: pixel padding around the composed buffer contents.

`framed-tiles` additionally supports:

- `tile.frame`: optional border and corner styling for each buffer tile.

Framed-tile buffer images already contain tile-level frames, so manual document
sections that include them usually should not add an extra grid `tile_border`
around the rendered step image.

## Repetition Settings

`repetition` is required and controls steps produced by `repeat()`:

- `presentation`: `multiplication`, `counted-addition`, or `loose-addition`.
- `hide_original`: optional boolean, default `false`. When `true`, addition
  presentations omit the original subassembly tile. Multiplication ignores this
  setting.
- `scene_preset_id`, `environment`, `tile_output`, `tile_background`, and
  `tile_framing`: optional tile settings that fall back to `subassembly`.
- `collage_output`, `collage_content_fit`, `collage_background`, and
  `collage_padding`: composed repetition image settings.
- `count_label`: count-label mode, style, and placement. Loose addition ignores it.
- `addition_symbol`: text and text style placed between addition tiles.

For `repeat(original, 3)`, the presentation modes are:

- `multiplication`: one original tile labeled with total count `x 4`.
- `counted-addition`: original tile, `+`, and one copy tile labeled `x 3`.
- `loose-addition`: original tile followed by three individually rendered copy
  tiles separated by `+`.

With `hide_original: true`, addition presentations show only the added copies:

- `counted-addition`: `+` and one copy tile labeled `x 3`.

## Complex Step Settings

`complex` controls steps that combine more than one visible result feature in a
single BAMS step. A step is complex when it has any combination of:

- brick buffer allocations
- connections, enactments, enactment continuations, or a new subassembly
- subassembly repetitions

When `allow` is `false` or omitted, such steps fail during interpretation with a
clear error. When `allow: true`, the step is rendered as one complex image.

The connection/subassembly image is the base. `base_margin_ratio` controls the
fit-camera margin used when rendering that base image, so the rendered
background, floor, and shadows extend to the final image edges before secondary
images are placed over it. If a complex step has no connection/subassembly
component, the renderer uses a blank base with the normal subassembly output size
and background.

`buffer_overlay` and `repetition_overlay` control the secondary images:

- `placement.anchor`: `top-left`, `top-right`, `bottom-left`, `bottom-right`, or
  `center`.
- `placement.offset_x_px` and `placement.offset_y_px`: pixel offset from the
  selected anchor.
- `scale`: target overlay width as a fraction of the complex canvas width.
- `aspect_ratio`: optional target width-to-height ratio. If omitted, the
  rendered overlay image keeps its original ratio.
- `frame`: optional border and corner styling.

Overlay borders support:

- `style: solid`
- `style: dotted`
- `style: dashed`
- `style: long-dashed`
- `style: dash-dot`
- `style: dash-dot-dot`

Overlay corners support:

- `shape: square`
- `shape: rounded`
- `shape: cut`

For rounded and cut corners, the corner area is transparent, so the main image
behind the overlay remains visible.
- `loose-addition`: `+` and three individually rendered copy tiles separated
  by `+`.

The count-label `placement.anchor` values are `top-left`, `top-right`,
`bottom-left`, `bottom-right`, and `center`. Offsets are pixels relative to that
anchor on the rendered tile. Negative offsets move inward from right or bottom
anchors.

Text styles support:

- `color`: `#RRGGBBAA`.
- `font_size_px`: font size in pixels.
- `font`: a font selector.

Font selectors support:

```yaml
font:
  type: default
```

```yaml
font:
  type: file
  path: fonts/Inter-Bold.ttf
```

```yaml
font:
  type: system
  family: system-sans
  fallbacks:
    - Arial
    - DejaVu Sans
  weight: bold
  slant: roman
```

Font file paths in project manual styles are resolved relative to the project
directory. System fonts are resolved from fonts installed on the rendering
machine, so font files are more portable when exact output matters. Supported
font weights are `normal` and `bold`; supported slants are `roman`, `italic`,
and `oblique`. Generic system families `system-sans`, `system-serif`, and
`system-mono` are supported as convenience aliases.

## Render Styles

`render_style` defines render styles used for manual presentation contexts:

- `default`: neutral style used for buffer bricks and all bricks in subassembly
  repetition tiles.
- `new`: newly placed bricks in normal assembly steps.
- `old`: previously placed bricks.
- `enactment-base`: the brick already in the assembly during an enacted
  connection.
- `enactment-moving`: the brick being moved into place during an enacted
  connection.

Each value is a render style. Render styles can configure nested `emphasis` and
optional `edge_style`. Repetition tiles intentionally use `default` instead of
preserving transient new, old, or enactment styles from assembly steps.

Supported emphasis types:

- `normal`
- `invisible`
- `transparent`, with `opacity`
- `faded`, with `target_color` and `coefficient`

The compiled image format is currently produced by the renderer and composer
pipeline. Manual styles configure image size, framing, backgrounds, layout, and
emphasis; they do not yet switch the encoder format.
