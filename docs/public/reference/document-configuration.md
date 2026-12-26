# Document Configuration

Document YAML files describe paged outputs such as assembly instruction books.
They can live at project level in `documents/` or inside a set directory in
`sets/<set-folder>/documents/`.

Document configuration is portable project data. It describes page format,
sections, sources, and layout. Runtime choices such as compiled-manual cache
directories, output files, and manual compilation mode are CLI inputs or
`cli.yaml` defaults.

## Project Layout

```text
project/
  page-formats/
    a5-landscape-booklet.yaml
  documents/
    instruction-book.yaml
  sets/
    set-001-basic-bricks/
      documents/
        set-booklet.yaml
```

The document ID is read from the YAML file:

```yaml
id: instruction-book
description: Instruction book for the basic example brick set.
```

All paths inside document YAML are relative to the project root. This includes
manual script paths, image directories, fixed images, and explicit image lists.

## Page Format

All pages in one document use the same physical page format. Prefer defining
reusable page formats in project-level `page-formats/` files and referencing
them from documents:

```yaml
id: a5-landscape-booklet
page_size:
  width: {value: "210", unit: millimeters}
  height: {value: "148", unit: millimeters}
resolution:
  dpi: 300
margins:
  default:
    top: {value: "12", unit: millimeters}
    right: {value: "12", unit: millimeters}
    bottom: {value: "14", unit: millimeters}
    left: {value: "12", unit: millimeters}
bleed:
  top: {value: "3", unit: millimeters}
  right: {value: "3", unit: millimeters}
  bottom: {value: "3", unit: millimeters}
  left: {value: "3", unit: millimeters}
safe_area:
  top: {value: "6", unit: millimeters}
  right: {value: "6", unit: millimeters}
  bottom: {value: "6", unit: millimeters}
  left: {value: "6", unit: millimeters}
```

Then reference it in the document spec:

```yaml
spec:
  page_format: a5-landscape-booklet
```

Margins may use one `default` padding for all pages, or separate `odd` and
`even` paddings:

```yaml
margins:
  odd:
    top: {value: "12", unit: millimeters}
    right: {value: "10", unit: millimeters}
    bottom: {value: "14", unit: millimeters}
    left: {value: "16", unit: millimeters}
  even:
    top: {value: "12", unit: millimeters}
    right: {value: "16", unit: millimeters}
    bottom: {value: "14", unit: millimeters}
    left: {value: "10", unit: millimeters}
```

Inline `page_setup` is still supported for simple or legacy documents:

```yaml
spec:
  page_setup:
    trim_size:
      width: {value: "210", unit: millimeters}
      height: {value: "297", unit: millimeters}
    resolution:
      dpi: 300
    margins:
      top: {value: "12", unit: millimeters}
      right: {value: "12", unit: millimeters}
      bottom: {value: "14", unit: millimeters}
      left: {value: "12", unit: millimeters}
    bleed:
      top: {value: "3", unit: millimeters}
      right: {value: "3", unit: millimeters}
      bottom: {value: "3", unit: millimeters}
      left: {value: "3", unit: millimeters}
    safe_area:
      top: {value: "6", unit: millimeters}
      right: {value: "6", unit: millimeters}
      bottom: {value: "6", unit: millimeters}
      left: {value: "6", unit: millimeters}
```

`trim_size`, `margins`, `bleed`, and `safe_area` use physical distances.
Raster image exports use `resolution.dpi` to convert physical pages into pixel
images. Inline `page_setup.margins` accepts either the old direct padding shape
or the new `default`/`odd`/`even` policy shape.

## Section Types

Supported section types:

- `manual`: renders a project manual into paged grid images.
- `gallery`: lays out passive image sources such as directories or explicit
  image lists.
- `layered-page`: creates fixed pages from document-native text and image
  layers.
- `set-inventory`: renders the materialized bricks used by a set.

Manual sections are portable references. They contain manual IDs, not source
file paths, compiled output directories, or compilation policy. Gallery
sections use a nested `source` with `type: image-directory` or
`type: image-list`.

## Manual Grid Section

Manual sections reference BAMS scripts by the ID declared inside the `.bams` file.
The compiled manual cache location is not stored here.

```yaml
sections:
  - name: build
    type: manual
    manual:
      id: set-001-three-block-line
    manual_style:
      id: default-manual
    layout:
      type: grid
      columns: 2
      rows: 2
      column_gap: {value: "4", unit: millimeters}
      row_gap: {value: "4", unit: millimeters}
      fill_mode: sticky
      alignment:
        horizontal: center
        vertical: center
      image_scaling:
        mode: fit
      require_aspect_match: false
      tile_border:
        width: {value: "0.5", unit: millimeters}
        color: "#A0A0A0FF"
        style: dashed
    pagination:
      stretch:
        enabled: true
        weight: 1
```

`image_scaling.mode` is either `fit` or `actual-size`. `fit` preserves the source
aspect ratio. `actual-size` uses the image's physical size when available. If an
image only has pixel dimensions, the document's raster image policy decides
whether to infer physical size from the document DPI or fail.

`require_aspect_match` validates that source images match the target box aspect
ratio. It does not change the scaling mode.

`fill_mode` is `sticky` by default. Sticky grids keep tiles grouped together:
`column_gap` and `row_gap` are the literal physical spaces between neighboring
tiles, and extra page space is placed around the whole grid according to
`alignment.horizontal` (`left`, `center`, `right`) and `alignment.vertical`
(`top`, `center`, `bottom`). The default alignment is center/center.

`tile_size` may be supplied as physical `width` and `height`. When it is
omitted in sticky mode, the paginator derives the largest tile size that fits
inside the page content box after margins and gaps, using the first source
image's aspect ratio when source images are available. `spaced` fill mode keeps
the older behavior where grid cells are expanded to fill the whole content box.

`tile_border` draws around the displayed image itself, so when `fit` leaves
empty space inside the grid slot, the border follows the fitted image rather
than the full slot. Supported border styles are `solid`, `dotted`, `dashed`,
`long-dashed`, `dash-dot`, and `dash-dot-dot`.

## Gallery Grid Section

Gallery sections lay out passive image sources with the same grid layout fields
used by manual sections.

```yaml
sections:
  - name: reference-images
    type: gallery
    source:
      type: image-list
      paths:
        - images/reference-1.png
        - images/reference-2.png
    layout:
      type: grid
      columns: 2
      rows: 2
      image_scaling:
        mode: fit
```

## Set Inventory Section

Set inventory sections render the materialized bricks used by a set as square
tiles with count labels. Omit `set_id` for a document stored inside a set to use
that containing set, or set it explicitly for project-level documents.

Tiles show regular quantities by default. For a packing sheet add
`include_extras: true` alongside `type: set-inventory` or check **Include extras**
in Studio. Aliases for the same materialized brick share a tile. Omit a tile
when the combined quantity is zero.

Rows and columns are derived from the page content box, `layout.tile_size`,
`layout.section_padding`, and the minimum gaps. After the grid size is known,
the remaining page space is distributed evenly. With `outer_gutters: true`, the
outer gaps and the gaps between tiles share the remaining space.

```yaml
sections:
  - name: inventory
    type: set-inventory
    set_id: set-001
    layout:
      type: auto-tile-grid
      tile_size: {value: "20", unit: millimeters}
      min_column_gap: {value: "2", unit: millimeters}
      min_row_gap: {value: "2", unit: millimeters}
      outer_gutters: true
      alignment:
        horizontal: center
        vertical: top
    rendering:
      scene_preset_id: default-trimetric
      output:
        type: pixel
        size:
          width_px: 256
          height_px: 256
      background: "#FFFFFF00"
      framing:
        type: fit
        target:
          type: visible-objects
        margin_ratio: 0.08
    tile_style:
      spacing:
        horizontal: {value: "1", unit: millimeters}
        vertical: {value: "1", unit: millimeters}
      frame:
        border:
          width: {value: "0.25", unit: millimeters}
          color: "#808080FF"
          style: solid
        corners:
          shape: rounded
          radius: {value: "2", unit: millimeters}
    count_label:
      mode: only-multiple
      template: "x {count}"
      placement:
        anchor: bottom-right
        offset_x: {value: "-1", unit: millimeters}
        offset_y: {value: "-1", unit: millimeters}
      style:
        color: "#202020FF"
        font_size_pt: "8"
```

`tile_style.spacing` insets the visible tile frame inside each allocated tile
slot. `layout.min_column_gap` and `layout.min_row_gap` control spacing between
those slots. `count_label.mode` is `none`, `always`, or `only-multiple`. The
template must contain `{count}`. Supported label placements are the nine tile
anchors from `top-left` through `bottom-right`. `count_label.placement.offset_x`
and `offset_y` move the anchored label by physical page distances.

`rendering` controls the materialized-brick preview images used inside inventory
tiles. When omitted, the project default scene preset is used with a transparent
256 by 256 pixel output and fit framing around visible objects. Breathing room
inside the rendered preview comes from `framing.margin_ratio`, not output pixel
padding. Directional cameras require fit framing, so the default `framing` is
safe for directional and positional camera presets.

## Layered Page Section

Layered pages are useful for covers and fixed pages. Image layers refer to
project-relative image paths. Text layers are positioned independently.

```yaml
sections:
  - name: cover
    type: layered-page
    layers:
      - type: image
        path: images/cover.png
        box:
          x: {value: "0", unit: millimeters}
          y: {value: "0", unit: millimeters}
          width: {value: "210", unit: millimeters}
          height: {value: "297", unit: millimeters}
        image_scaling:
          mode: fit
      - type: text
        text: "Example Build"
        placement:
          anchor: top-center
          offset:
            x: {value: "0", unit: millimeters}
            y: {value: "240", unit: millimeters}
          box:
            width: {value: "170", unit: millimeters}
            height: {value: "20", unit: millimeters}
          text_alignment:
            horizontal: center
            vertical: middle
          style:
            color: "#202020FF"
            font_size_pt: "28"
            font:
              type: system
              family: system-sans
              weight: bold
```

Layered sections render one page per section. They can combine image layers and
text layers; image layers refer to project-relative image paths.

Text placement anchors are page-relative and position the text box. Supported
anchors are `top-left`, `top-center`, `top-right`, `center-left`, `center`,
`center-right`, `bottom-left`, `bottom-center`, and `bottom-right`. Offsets use
physical units. Negative offsets move left from right anchors and up from bottom
anchors.

Text alignment controls the text inside the box. `horizontal` supports `left`,
`center`, and `right`; `vertical` supports `top`, `middle`, and `bottom`. When
omitted, text is centered horizontally and vertically inside the box.

Text styles support:

- `color`: `#RRGGBBAA`.
- `font_size_pt`: font size in points.
- `font`: the same `default`, `file`, and `system` font selectors used by
  manual labels.

DOCX exports write image tiles as floating images and document text as floating
text boxes positioned relative to the page. This keeps tiles, text layers, and
generated page numbers independent of the main document flow so Word's page
count can match the paginator's page count.

## Page Numbers

Page number visibility ranges are section-relative. Hidden page numbers still
advance the counter.

```yaml
page_numbering:
  enabled: true
  visibility:
    mode: all
    range:
      start: 1
  style: arabic
  template: "{page}"
  continuity: continuous
  text_style:
    color: "#202020FF"
    font_size_pt: "9"
    font:
      type: system
      family: system-sans
  placement:
    anchor: bottom-center
    offset:
      x: {value: "0", unit: millimeters}
      y: {value: "-8", unit: millimeters}
    box:
      width: {value: "24", unit: millimeters}
      height: {value: "6", unit: millimeters}
```

Supported styles are `arabic`, `roman-lower`, `roman-upper`, and `alpha`.
`continuity` can be `continuous` or `independent`. Page-number appearance uses
`text_style` because `style` is reserved for the page number value format.

## Page Count Policy

Paged documents can be stretched to a required page multiple:

```yaml
page_count_policy:
  multiple_of: 4
```

Sections opt in with a stretch policy:

```yaml
pagination:
  stretch:
    enabled: true
    weight: 1
```

When extra pages are required, stretchable grid sections receive them according
to their weights.

## CLI Builds

Validate document configuration without using compiled artifacts:

```bash
brickcli project --project-dir examples/basic/project document validate instruction-book --set set-001
```

Render page images:

```bash
brickcli project --project-dir examples/basic/project document render instruction-book \
  --set set-001 \
  --document-format images
```

Export native PDF or DOCX:

```bash
brickcli project --project-dir examples/basic/project document render instruction-book \
  --set set-001 \
  --document-format pdf
brickcli project --project-dir examples/basic/project document render instruction-book \
  --set set-001 \
  --document-format docx
```

Reusable settings such as PDF conformance and output intents live in
`document-export-profiles/`, separately from the document configuration:

```bash
brickcli project --project-dir examples/basic/project document render instruction-book \
  --set set-001 \
  --export-profile print-pdf-x1a
```

See [Document Export Profiles](document-export-profiles.md).

`--output-dir` is a base directory for all document formats:

```text
images -> <output-dir>/<document-id>/
pdf    -> <output-dir>/<document-id>.pdf
docx   -> <output-dir>/<document-id>.docx
```

Use `--compiled-manuals-dir` to override the compiled-manual cache base
directory. If omitted, the application uses
`~/.bricklib/cache/projects/<project-id>/manuals`.

Manual compilation behavior is selected at build time:

```bash
brickcli project --project-dir examples/basic/project document render instruction-book \
  --set set-001 \
  --document-format images \
  --manual-compilation require-compiled
```

Supported modes are:

- `compile-only`: compile document manual sections and stop before export.
- `require-compiled`: use existing compiled bundles and fail if they are
  missing or stale.
- `compile-if-stale`: compile missing or stale bundles, then export.
- `force-compile`: compile referenced manuals before export.
