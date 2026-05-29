# Manual Style Configuration

Manual styles are project registry items stored in `manual-styles/`. A style
defines reusable visual defaults for compiled BAMS manuals. The BAMS file still
describes the procedure; the manual style describes how step images should look.

See also:

- [BAMS manual scripts](bams.md)
- [Project configuration](project-configuration.md)
- [Rendering concepts](rendering.md)
- [Command-line interface](cli.md)

## File Location

```text
example/manual-styles/default-manual.yaml
```

Use the style from the CLI:

```bash
brickcli --project-dir example manual compile \
  manuals/three-block-line.bams \
  --manual-style default-manual \
  --output-dir reports/three-block-line-manual
```

If no style is specified, `bricklib` uses the first style loaded from
`manual-styles/`.

## Complete Example

```yaml
id: default-manual
assembly:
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
buffer:
  view:
    kind: counted
    layout:
      type: horizontal
      spacing_px: 24
    count_label_mode: only_multiple
  scene_preset_id: default-trimetric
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
emphasis:
  new:
    emphasis:
      type: normal
  old:
    emphasis:
      type: faded
      target_color: "#DBDBDBFF"
      coefficient: 0.4
  enactment-base:
    emphasis:
      type: faded
      target_color: "#DBDBDBFF"
      coefficient: 0.25
  enactment-moving:
    emphasis:
      type: normal
```

## Assembly Settings

`assembly` controls rendered assembly-part steps:

- `scene_preset_id`: scene preset from `scene-presets/`.
- `output`: pixel or physical render output.
- `background`: scene background color.
- `framing`: camera framing for the step image.

`output` may include padding using the same structure documented in
[Rendering concepts](rendering.md).

Renderer colors in manual styles use `#RRGGBB` or `#RRGGBBAA` strings. Examples
use `#RRGGBBAA` so alpha is explicit.

## Buffer Settings

`buffer` controls steps that show allocated bricks before they are assembled:

- `view`: how the buffer contents are represented.
- `scene_preset_id`: optional scene preset for buffer tiles. If omitted, the
  assembly scene preset is used.
- `tile_output`: optional per-tile render size. If omitted, it is derived from
  `collage_output`.
- `tile_background`: background used while rendering each brick tile.
- `tile_framing`: optional framing for individual tiles.
- `tile_scale_mode`: `same-scale-step` or `fit-each`.
- `collage_output`: final buffer image size.
- `collage_content_fit`: `none`, `shrink-to-fit`, or `fit-to-canvas`.
- `collage_background`: background used for the composed buffer image.
- `collage_padding`: pixel padding around the composed buffer contents.

Buffer views support:

- `kind: counted`: one tile per materialized brick type.
- `kind: loose`: one tile per individual allocated brick.

Buffer layouts support:

- `type: horizontal`
- `type: vertical`
- `type: grid`, with a required `columns` value

Count labels are used only by counted buffer views:

- `none`: never show count labels.
- `all`: always show labels, including `x 1`.
- `only_multiple`: show labels only when the count is greater than one.

## Emphasis

`emphasis` defines default render styles applied while a manual plan runs:

- `new`: newly placed bricks in normal assembly steps.
- `old`: previously placed bricks.
- `enactment-base`: the brick already in the assembly during an enacted
  connection.
- `enactment-moving`: the brick being moved into place during an enacted
  connection.

Each value is a render style. At the moment, render styles can configure
`emphasis` and optional `edge_style`.

Supported emphasis types:

- `normal`
- `invisible`
- `transparent`, with `opacity`
- `faded`, with `target_color` and `coefficient`

The compiled image format is currently produced by the renderer and composer
pipeline. Manual styles configure image size, framing, backgrounds, layout, and
emphasis; they do not yet switch the encoder format.
