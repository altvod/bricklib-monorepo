# Worker protocol

The private listener uses JSON POST requests on port 8766 inside Compose.
The public Studio proxy exposes only the application API. Run the workers on
a trusted network. Leases and operations live in server memory.

| Path | Request and response |
| --- | --- |
| `/claim` | Send `pool`, `worker` and `pid`. Receive an empty object or `lease` and `task`. |
| `/heartbeat` | Send the lease every second. Stop when `cancel` is true. |
| `/progress` | Send the lease and a progress record with stage ID, label and optional counts. |
| `/finish` | Send the lease and a result with `kind` and `data`. Expired attempts cannot publish a result. |

[TaskSpec](../../src/python/libs/execution/src/bricklib_execution/model.py)
carries a unique task ID, type, optional label, payload, required capabilities,
timeout and retry overrides. Use JSON values and absolute shared paths. A task
can only run in a pool covering all required capabilities. The [task catalogue](../../src/python/libs/tasks/src/bricklib_tasks/worker_task_types.py)
defines current names and routing. A worker runs one task at a time.

`TaskSucceeded` returns a payload. `TaskFailed` carries a message and optional
detail. `TaskDeferred` supplies children and a resume task. Collect child results
in submission order, then resume with `child_results`. This frees the encoder
while frame ranges render. Unclaimed attempts expire after 90 seconds without contact from a compatible pool. A claimed
attempt expires after 30 seconds without contact. The scheduler retries according
to policy. Restarting the server loses outstanding work.

## Manual previews

1. The assembly pool runs `api.prepare-manual` with the project path, draft
   content, set and style context and an absolute `prepared` path. It executes
   logical assembly without loading 3D meshes. The archive is published atomically.
2. The render pool runs `api.render-manual-step-previews` with the shared path,
   project context, pixel dimensions, scale and `outputs` pairs of `step_index`
   and `output_file`. Each task reads just its consecutive steps. Missing steps
   separated by a cache hit start separate tasks. Each PNG is published atomically.
3. Preview tasks allow at least one retry. A retry skips already published images.
   Cancellation is checked between steps. Losing an assigned lease and waiting
   for an unclaimed task produce separate diagnostics.

The [prepared archive](../../src/python/libs/manuals/src/bricklib_manuals/prepared.py)
is a ZIP of UTF-8 JSON files named by zero-based index, such as `0.json`. Each
contains `name` and `request`. Records use `type` and `fields`, enums use
`enum` and `name`, decimal strings use `decimal`, and maps with structured keys
use `pairs` arrays. Ordered sequences are arrays. The type vocabulary comes
from the listed value modules. No Python object streams or GL resources cross
this boundary. Treat archives as disposable private cache entries.

The preparation key covers project ID, draft, set, style and YAML sources across
the project and linked libraries. The image key also covers model file content,
step index and key, dimensions and scale. Source hashing is conservative, so an
unrelated YAML edit may invalidate a manual. Clear the preview cache to remove
both images and prepared archives.

The `api.render-manual-editor` task uses the render pool. Its JSON payload contains
the worker project and cache paths, project and model fingerprints, resolved set ID
and the draft view request. The worker returns ordered PNG frames with optional picking
masks and lookup tables. A cancelled batch stops between views.

## Composition views

The render pool handles `api.render-composition` with project and cache paths,
source and model fingerprints and a draft render request. The worker reuses
cached PNGs and camera framing per view. Batch export checks cancellation
between views and preserves the declared order in the ZIP archive.

`api.manual-draft-export` compiles the supplied source and style into an isolated operation directory and publishes a ZIP on the render worker.

Asset draft tasks carry a resolved `renderer` with `engine` and `settings`.
Composition tasks carry a `renderers` map keyed by selected view ID. The
server resolves each configuration before scheduling the job.
Cache identities distinguish engine settings. Worker polls advertise
runtimes and claims must satisfy all `required_runtimes` on a task.
Cycles workers require local Blender. Cancellation can
interrupt an active Blender child process. Each render worker can reuse its
own Blender child between tasks. There is no affinity requirement and no
scene state shared between jobs. See [persistent Cycles workers](../../docs/public/reference/rendering.md#persistent-cycles-workers).

### Arrangement animation

`api.render-arrangement` runs on a render worker with a draft clip request, project and cache paths
and dependency fingerprints. It returns one frame and inventory metadata. Video export planning writes
one versioned `arrangement-<clip index>.json` per arrangement clip in the job's frame directory.
The file contains physical identities, endpoint poses, local enactments, settings, bounds and schedules.
Frame workers and the encoder reuse that job's snapshot. A changed clip requires replanning.
No graphics handles or executable object streams cross this boundary.

## Brick profiles

The server translates `brick_profile` into width, height, connections,
transparent and a server-generated `frames` digest on the existing
`api.render-asset-draft-preview` task. The pyrender worker caches the ten
canonical images and, when needed, one X-ray image under the digest.
The compositor projects all port markers through the original camera.
The final PNG cache key includes the layout and presentation preferences.

## Geometry port arrows

The same draft preview task accepts `port_arrows` with the server-supplied
frame digest and size multiplier. The worker reuses solid and X-ray frames
for the same pose, projects port glyphs against the transformed mesh, and
publishes a `.ports.json` companion before the PNG. The API requires both
files for a cache hit. Profile thumbnails use the same per-pixel depth tests.

## Rendering defaults

A `render_operation` snapshots the context, role, fallback scene ID and resolved
renderer engine and settings. Pass it through document and manual tasks, video
planning, frame ranges and retries. All views of a composition use one selection.
