# Studio HTTP contract

The server loads one project at a time. Send UTF-8 JSON for POST operations.
Validation failures can return a successful HTTP response with diagnostics and
`can_save` false. Request errors use an `error` field. Fetch artifacts as binary.

Use `check-updates` to inspect a staged edit and `save-updates` to persist it.
The server applies source, path and ID changes in that order. A source change
must retain the declared ID. An explicit ID change rewrites indexed references.
Honor advertised capabilities and refresh all affected assets after a save.

| Endpoint | Description |
| --- | --- |
| `GET /api/health` | Server health and loaded project ID. |
| `GET /api/project` | Project overview, linked libraries, and counts. |
| `GET /api/project/tree` | Project tree for navigation panels. |
| `GET /api/libraries/models` | Library model directories, issues, reserved names and 3MF files with matching geometries, ID suggestions and identity draft YAML. |
| `GET /api/libraries/assets` | Asset list filtered by `asset_type`, `library_id`, and repeated `tag` query parameters. |
| `GET /api/previews/capabilities` | Preview availability by editor mode and resolved render cache directory. |
| `GET /api/previews/asset` | Render or reuse cached asset previews. Supports materialized bricks and brick geometries; brick geometries accept `preview_color=#RRGGBB`. |
| `POST /api/previews/asset/draft` | Render or reuse a cached preview from unsaved asset content. Supports materialized bricks, brick geometries, generated objects and renderer presets. |
| `POST /api/previews/brick-geometry/ports/options` | List compatible brick-geometry matches for a draft brick geometry's ports. |
| `POST /api/previews/brick-geometry/ports/draft` | Render or reuse a cached draft brick-geometry port preview. Supports selected matches, opacities, colors, preview view, and `enact=true` to show matching bricks at their last enactment step. |
| `POST /api/previews/cache/clear` | Clear server-generated UI preview images. |
| `POST /api/cache/previews/clear` | Clear the project preview cache from Studio. |
| `POST /api/operations` | Start a generic background operation, including async file exports. |
| `GET /api/operations/{operation_id}` | Poll a background operation's status. |
| `GET /api/operations/{operation_id}/artifact` | Download the file artifact produced by a successful operation. |
| `GET /api/assets/content` | Asset source content by `owner_type`, `owner_id`, `kind`, and `id`. |
| `GET /api/assets/metadata` | Asset metadata, dependencies, and reverse usages by `owner_type`, `owner_id`, `kind`, and `id`. |
| `GET /api/assets/details` | Asset-specific details by `owner_type`, `owner_id`, `kind`, and `id`. |
| `GET /api/assets/model-parts` | Inspected brick-geometry model parts by `owner_type`, `owner_id`, `kind=brick-geometry`, and `id`. |
| `POST /api/assets/check-updates` | Validate edited asset content without saving. |
| `POST /api/assets/save-updates` | Validate and save edited asset content, then reload the project. |
| `GET /api/config-files/content` | Editable project config source content by `kind` and `id`. |
| `POST /api/config-files/check-update` | Validate edited project config content without saving. |
| `POST /api/config-files/save-update` | Validate and save edited project config content, then reload the project. |
| `GET /api/operations` | List current operation snapshots. |
| `GET /api/browser/items` | List asset and configuration entries for the browser. |
| `POST /api/cache/all/clear` | Clear project caches. |
| `POST /api/previews/manual-steps` | Render selected manual steps. |
| `POST /api/previews/document/draft` | Preview pages from a draft document. |
| `POST /api/previews/document/cache/clear` | Clear matching document previews and compiled manual cache entries. |
| `POST /api/operations/status` | Look up a batch of operation IDs. |
| `POST /api/assets/check-source-update` | Validate a source edit without persisting it. |
| `POST /api/assets/save-source-update` | Save source while preserving the declared ID. |
| `POST /api/assets/check-id-change` | Report references affected by a proposed ID change. |
| `POST /api/assets/change-id` | Rename the asset and rewrite indexed references. |
| `POST /api/assets/render-structured-source` | Supply either `detail_data` to generate YAML or `content` to parse existing YAML. Both return source and schema-shaped `data` and preserve the declared asset ID. |
| `POST /api/assets/check-tags-update` | Validate proposed tags. |
| `POST /api/assets/save-tags-update` | Persist tag edits through the asset source. |
| `POST /api/assets/copy-settings-plan` | Preview settings that can be copied to the selected targets. |
| `POST /api/assets/copy-settings` | Apply the selected settings to the targets. |
| `POST /api/assets/check-source-path-rename` | Check a storage path change while preserving identity. |
| `POST /api/assets/rename-source-path` | Rename the source file or directory. |
| `POST /api/assets/geometry-draft` | Parse library geometry YAML for the editor. Optional new ID and tags affect only returned source. |
| `POST /api/assets/check-create` | Check the proposed source, ID and destination against the loaded registry and filesystem. |
| `POST /api/assets/create` | Repeat creation checks and validate the full proposed workspace before writing. |
| `POST /api/assets/check-copy` | Check the copied source, new ID and destination against the loaded registry and filesystem. |
| `POST /api/assets/copy` | Repeat copy checks and validate the full proposed workspace before writing. |
| `POST /api/sets/usage` | Resolve set draft rows and evaluate selected set manuals for Calculator. |
| `POST /api/manuals/edit` | Inspect an editing cursor, rank attachments or evaluate a proposed BAMS edit. |
| `POST /api/sets/scatter` | Generate a Composition draft from a saved set. |
| `POST /api/manuals/composition` | Assemble a manual draft and return final group choices or composition detail. |
| `POST /api/previews/arrangement` | Preview an arrangement draft and report inventory and endpoint frames. |
| `POST /api/previews/brick-layout` | Render ordered bricks and return their placements without creating assets. |
| `POST /api/previews/composition` | Render one composition view or a ZIP of every view. |
| `POST /api/previews/manual-editor` | Render a batch of editor views and optional picking masks. |
| `POST /api/manuals/inspect` | Inspect a manual and return step and source metadata. |
| `GET /api/previews/cache/{filename}` | Retrieve a generated preview. |

`GET /api/project` lists `render_engines` with settings and availability,
`renderer_presets`, `scene_preset_ids` and `render_contexts` (supported fields per section). Composition and asset draft
preview requests accept either `render_role` (preview by default, export,
automatic or navigation) or `renderer_preset_id`. Asset draft responses
include the resolved `renderer` with its `engine` and `settings`.
Engine settings describe typed choices, optional display labels, defaults,
groups, descriptions, enabling switches, upper bounds and manual-only values.
Roles resolve per operation context. Navigation and selection overlays use Pyrender.
Unknown selections and unavailable explicit engines produce errors.

For a `renderer-preset` draft, `updated_content` provides the engine and settings.
Omit `materialized_brick_id` for a sample using `generated_object_shape`,
`generated_object_size` and `preview_color`, or supply a qualified saved brick ID.
Optional `scene_preset_id` inherits the renderer preset editor scene, then the general scene.
Both preview and automatic roles
use the draft. Navigation uses Pyrender defaults. Preset overrides and the export
role are invalid here. The response adds `render_seconds` for the render request,
including worker dispatch. This value may be null for older cache entries.

An optional `export.renderer_preset_id` overrides the context export renderer for the entire job.
Use `kind: manual-draft` with a manual `asset_ref`, `updated_content` and
optional `manual_style_id` for a ZIP containing the compiled manifest and images.

File export operations support saved and draft videos and document draft exports for single-file
formats, such as `pdf` and `docx`. Multi-file document image export stays a CLI
rendering workflow.

Studio lists background work in its Operations panel. Operations with worker
tasks have an expandable task view showing the task hierarchy, current stage,
progress, worker assignment, retries, duration, and task errors. The collapsed
card continues to show operation-wide aggregate progress.

For a single-material brick, pass `materialization` with `geometry` and `material`
asset references to `POST /api/assets/check-create`. Omitting the target returns
`suggestion`. Include the target `asset_ref` to validate, then submit that same
payload to `POST /api/assets/create` to write the definition in the geometry
library. The server derives the YAML and filename from the references.
Materialized brick previews in `GET /api/browser/items` include `geometry_library_id`,
`brick_geometry_id`, `materialization_type` and `assignments` with `material_ref`
and a nullable `part_id`. In the same browser listing, geometry previews
include `port_refs`, the distinct resolved connection port asset references.
Set previews include `brick_refs`, the distinct resolved materialized brick
references in the saved inventory, independent of manual usage and quantities.

For a new library brick geometry, `check-create` and `create` accept `asset_ref`
and `initial_content` (complete YAML) in place of `source_path_name`. The ID must
match and the destination is derived from it. Only create writes the file.
The geometry draft parser takes `library_id`, `content`, optional `new_id` and `tags`.
Draft previews accept unsaved geometries in configured model directories and
optional `original_model: true` to preview with an identity offset.

Variable and material items returned by `GET /api/libraries/assets` include a
`preview` object for web UI preview cards. Variable previews contain the raw
formula, evaluated value, formatted value, and any evaluation error. Material
previews contain the material color hex value, opacity, metallic coefficient,
roughness and specular strength.

Asset update requests use an `asset_ref` object:

```json
{
  "asset_ref": {
    "owner": {"type": "project", "id": "example-project"},
    "kind": "manual",
    "id": "three-block-line"
  },
  "updates": {"source": {"content": "..."}}
}
```

Config-file update requests use a separate `config_ref` object:

```json
{
  "config_ref": {"kind": "studio-config", "id": "studio"},
  "updated_content": "version: 1\n"
}
```

Editable root config files use these refs:

| File | `config_ref.kind` | `config_ref.id` |
| --- | --- | --- |
| `studio.yaml` | `studio-config` | `studio` |
| `cli.yaml` | `cli-config` | `cli` |

The project tree and browser list only these two configuration files.
The content, check-update and save-update routes return HTTP 400 for
`project-config` and `orchestration-config`. Use `GET /api/project` to inspect
the loaded project and its linked libraries.

For both configuration files, content reads return a version-only draft when absent.
Only Save creates the file. Check and Save accept `updated_content` and an
optional schema-shaped `detail` object which takes precedence for visual edits.
Both return generated or submitted source in `updated_content`, diagnostics and
`detail` (null on schema errors). A missing reference blocks Save but remains
editable. The project overview exposes `studio`, `studio_error` and the effective
`default_scene_preset_id`.

## Operation lifecycle

Poll the operation ID until succeeded, failed or cancelled. A cancellation request
uses `POST /api/operations/{operation_id}/cancel`. The intermediate cancelling
state allows workers to finish cleanup. Download the returned artifact URL on
success. See the [executable requests](../../tools/integration/smoke.py) and
[API regression suite](../../tests/test_api_server.py).

## Manual step previews

Send draft BAMS as `updated_content` and a nonempty `steps` array with unique
zero-based `step_index` values and optional `step_key` strings. Include the
manual's `asset_ref` for set context. Optional `manual_style_id`, `preview_width`,
`preview_height` and `preview_scale` select rendering settings. With no dimensions
the server uses the style's output. See the [smoke request](../../tools/integration/smoke.py).

The response preserves request order. Each ready entry has a PNG `preview_url`
and a `cache_hit` flag. A `partial` response includes error entries with a null
URL and a message. Retry only the failed indices. Invalid drafts can fail the
request before rendering. Disconnecting cancels outstanding work cooperatively.

## Set usage

Send the set's `asset_ref`, its draft `bricks` array and a `manuals` map from
set-local manual IDs to BAMS drafts or null for saved sources. An empty map
lists the available `manual_ids` and qualified materialized brick `keys` in
brick row order. The response also includes `usage` (allocated quantities by
manual and qualified brick ID) and `errors` by manual. Reject manuals outside
the set. Calculation groups and build counts stay in Studio.

## Manual editor drafts

Both endpoints accept the manual asset_ref, updated_content and optional manual_style_id.
The zero-based index selects a step, defaulting to the last step. With insert true the cursor
precedes that step. An index equal to the step count appends. An ID-only draft starts at zero.

The edit response lists steps, statements, named references, groups, brick instances with
free ports, and pending motions. Send choices true and optionally base (instance ID) and port
(connection name) to obtain compatible items and instances. For a connection, each inventory item may also include `suggested_port`. This is
the moving port from the latest connection of that moving geometry in the draft
through the cursor, across material variants. It is omitted if there is no such
connection or that name is absent from the item's compatible `ports`. Buffered
and grouped instances do not receive a suggestion.

A proposed action uses a type
such as new, connect, rotate, repeat, continue, continue-all, allocate, tag, exhausted, rename, rename-local,
edit or remove. A new step requires action.step. A connection takes base, port, asset
(qualified materialized ID) or moving (instance ID), moving_port and optional rotation,
enact, motion and extra endpoint pairs. The server checks the resulting source including
later steps and returns updated_content and a new cursor. Only accept that result for the
original draft revision. Confirmation adopts the response locally. Neither call saves.

For `connect` with `enact: true`, `motion` selects a configured enactment and an
optional `name` binds it for individual continuation. `continue-all` needs no
handle and continues each active enactment once. `continue` takes a named
enactment's ID in `motion` and an optional positive stage count.
The cursor's `can_rotate_or_repeat` permits these actions in an ordinary step or
after all motions finish in a continuation step. The selected group must also
be named and unlocked. The `continuation` flag stays true for the whole step.
The cursor reports `connection_mode` (null, immediate or enact), `continuation`,
`can_continue_all` and any `sequencing_error`. Each pending entry includes its
moving brick, optional reference, remaining stages and whether it is due in this
step. Editing checks the affected sequence while allowing unfinished drafts.

The edit cursor includes `set_id` (null for a global manual). By default the
picker hides exhausted set items and edits cannot increase a whole-manual
shortage. Send `ignore_set_quantities: true` on choices and proposed edits
to relax those two checks. Choices keep signed `remaining`, supplied `count`
and allocated `uses` at the cursor. Set membership and placement rules still
apply. Send `usage: true` alone to request a `usage` array for the entire draft
regardless of cursor position. Each entry has `id`, `syntax`, `count` and
`uses`, including repeated and buffered allocations. Aliases for the same
materialized brick share a row and their supplied counts are summed.

Send `pair_choices: true` with a proposed subassembly connection to inspect
additional endpoint pairs at its final pose. The response contains `pairs`
instead of a revised draft. Each entry supplies `base`, `port`, `moving`,
`moving_port`, inferred `rotation`, discrete `rotations` count (null for
continuous), and `ambiguous` when an endpoint has competing matches.
Existing pairs are excluded. Submit selected pairs in `action.extra` through
the ordinary edit request for validation before confirming.

A preview takes one to 24 views, common width, height, yaw and pitch. Each view specifies
group, optional focus, isolate, xray, highlight IDs, ports and selected port, or a single asset.
For pair inspection, `pairPorts` maps highlighted instance IDs to port names.
The frames array contains PNG data URLs. With pick true the mask encodes a one-based lookup
index in RGB, least significant byte first. Zero indicates background.

## Brick layout previews

Send a nonempty ordered `bricks` list of `{asset_ref, count}` runs, all library
brick geometries or all materialized bricks. Counts are positive integers with
a maximum total of 10,000 per render. Supply `scene_preset_id` and `placement`
(`linear` or `square`). Optional fields include non-negative `spacing_mm`
(default 2), `preview_color` for geometries, `yaw_degrees`, `pitch_degrees`
and `highlight` as a pair of library and brick IDs. The response includes a
PNG data URL in `image` and ordered `instances` with local IDs, `position_mm`
and `rotation_degrees`. Materialized results also include `materialized_brick_id`
and can be passed directly to composition creation.

## Compositions

To prepare a composition from a set, send `set_id` and `composition_id`.
Use `include_extras` (default false) to expand inventory and `seed` (safe
integer, default 0) to generate placements. The server needs the scattering extra.
For new compositions, `scene_preset_id` overrides the Studio composition default.
Scene selection affects the resulting views and leaves placements unchanged.
The response contains `detail` and `existing`. It never writes files.
Existing compositions must belong to this set and retain their views.
Use the normal asset endpoints for creation or review the updated draft.

Send a manual asset_ref, updated_content and composition_id with optional
manual_style_id, scene_preset_id and group. Repeat with one returned group
when the response contains groups. Otherwise the response includes detail,
existing, group and buffered. Creating a composition accepts detail_data with
the usual source_path_name and structural_parent. For an existing target,
review the replacement instances and use the standard staged updates.

The render endpoint takes schema-shaped detail and either view_id or
`all: true`. It returns an image PNG data URL and an optional fixed crop,
or an archive ZIP data URL with one PNG per view in source order.
An optional `highlight_id` outlines one instance in a single preview.
Outlined previews bypass the image cache. ZIP requests ignore the field.
Both operations leave source files untouched.

Brick geometry source accepts optional `print_direction`. Details preserve
the component formulas and include `resolved_print_direction` as a normalized
XYZ array or `print_direction_error` for invalid expressions. Only the authored
field belongs in structured updates.

Lighting preset details and structured source accept the optional
[`reflection_environment`](../../docs/public/reference/project-configuration.md#lighting-presets)
object alongside `lights`. Omission preserves legacy lighting.

Material details and material preview summaries include `specular_strength`
(default 0.5) and report `transmission.haze` (default 0) on transmissive
materials. Both accept values from 0 to 1. They include `print_layers` and `transmission` when
configured. Structured material updates use `representation.print_layers` and `representation.transmission`
with the same [asset fields](../asset-library/README.md#rendering-colors).

### Arrangement previews

Send an arrangement `clip`, zero-based `frame`, numeric canvas `aspect` and optional video export
`profile` ID. The response includes the selected frame, frame count (`frames`), rate, seconds,
zero-based endpoint `markers`, per-kind `inventory` rows, advisory `warnings` and a base64 PNG `image` or null for an empty
scene. This preview shows the 3D layer before static video overlays. The draft stays unsaved.

## External desktop applications

`GET /api/project` includes `external_apps`, an array of available entries with
`id`, `name` and `capabilities`. Disabled deployments return an empty array.
Send a local same-origin JSON POST to `/api/operations` with this shape.

```json
{
  "type": "open-external-app",
  "application_id": "inspector",
  "scene": {
    "kind": "brick-geometry",
    "asset_ref": {
      "owner": {"type": "library", "id": "example"},
      "kind": "brick-geometry",
      "id": "brick-01"
    }
  }
}
```

Scene kinds double as capabilities. Use the saved asset reference for
`brick-geometry`, `materialized-brick`, `composition` and `composition-bricks`.
Both composition modes take a composition reference. The second lays out
individual bricks. For `brick-layout`, send ordered `bricks` rows with
`asset_ref` and `count`, plus `placement` and `spacing_mm` as in layout previews.
The server resolves models and never accepts launch commands or paths.

The master export switch and the application allowlist must both permit a
launch. Unauthorized requests return 403. Track or cancel through the usual
operation endpoints. Warnings appear in `progress.message`. Success reports
a handoff only and has no download artifact.

## Brick profiles

For a brick geometry or materialized brick, `POST /api/previews/asset/draft`
accepts an optional `brick_profile` object. The empty object selects landscape
with standard connections. Set `layout` to `landscape`, `portrait` or `square`
and `connections` to `none`, `standard`, `detailed` or `auto`. The PNG always
uses an opaque white background. Profile dimensions and camera poses
use the layout and the configured Brick Profile scene. The normal response's `preview_url`
points to the full-resolution PNG for inspection or download.

## Geometry port arrows

For a geometry draft, pass `port_arrows: {"size": 100}` to
`POST /api/previews/asset/draft`. Size is an integer percentage from 50 to 150
and defaults to 100. This option uses the current camera or object rotation
and is mutually exclusive with `brick_profile`. Matching bricks continues to
use the existing `/api/previews/brick-geometry/ports/` endpoints.

The 960 × 960 PNG at `preview_url` contains the solid render. `port_layers`
contains a matching base64 PNG in `xray` and an ordered `ports` array. Each
entry carries the connection `name`, `port` ID, image-space `tail` pair and
base64 `samples`. Each little-endian 10-byte sample contains a row-major
uint32 pixel index, float32 normalized device depth (nearer is smaller),
uint8 count of intervening mesh surfaces and a uint8 ink flag (0 for white
outline, 1 for colored ink). Choose the nearest visible arrow at each pixel.
