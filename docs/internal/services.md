# Applications and libraries

```mermaid
flowchart LR
  browser[Studio] -->|HTTP| server[Server]
  cli[CLI] --> app[Application]
  server --> app
  server --> scheduler[Scheduler]
  assembly[Assembly worker] -->|claim and report| scheduler
  assembly --> handlers
  render[Render worker] -->|claim and report| scheduler
  video[Video worker] -->|claim and report| scheduler
  render --> handlers[Task handlers]
  video --> handlers
  handlers --> app
  app --> workspace[Workspace and engine]
  workspace --> files[(Project and libraries)]
  handlers --> cache[(Cache and artifacts)]
  server --> cache
```

The arrows show runtime calls. Each executable owns its entry point. The CLI and
server build a project-scoped application. The HTTP adapter translates requests
and owns operation state. Task handlers reload sources using the supplied project
path and apply draft content when provided. Shared preview logic lives in
bricklib_application. The scheduler has no dependency on asset or rendering types.

Native mode uses multiprocessing queues and process isolation. Compose uses a
private HTTP listener in the server and independent polling workers. Both use
the same scheduler for retries, cancellation and parent/child progress.
See [task semantics](../../contracts/tasks/README.md) and [Docker mounts](../../infra/docker/README.md).
Keep graphics on a worker's main thread. A frame-range task builds a fresh
assembly, replays the required prefix and renders through a persistent session.
The video worker resumes encoding after the child ranges finish.

## Manual previews

The server fingerprints the draft, project and library sources before scheduling
[preparation and rendering](../../contracts/tasks/README.md). Concurrent requests
for the same archive share preparation. Each request schedules up to two batches
at once. The server can return a partial result when a render task fails.

Manual compilation, previews and video use the same action execution and default
emphasis rules. Video captures motion immediately before and after actions, so
it still replays the required prefix for each range. The assembly worker plans
the ranges and the video worker handles the encoding continuation.

Each preview batch starts with a complete declarative request. Later steps
compare object IDs, update poses and bounds, and replace changed appearances
using shared mesh prototypes. Model geometry is local to the renderer. Shader
variants and mesh handles belong to one GL context. Camera and floor calculations
follow the current request. Changes to output, preset or environment reset the
session. Overlays and repetition outputs retain independent rendering paths.
See the [house measurements](manual-preview-performance.md).

## Library boundaries

Start with the [workspace package map](../../src/python/README.md).
Core geometry and quantities feed independent assembly and rendering models.
The scenes converter joins them. Assets keep unresolved configuration. Project
resolution, filesystem editing and the project-aware manual interpreter belong
to the workspace layer. Manuals supply step, compilation and render models.
Document and video processing consume these models independently. The application
coordinates project operations and selects concrete backends.

Run `just architecture` to detect package cycles, undeclared imports, application
imports and runtime module cycles. Type-only annotations do not create runtime
edges. If another implementation replaces a component, reuse conformance
inputs and define an explicit exchange boundary before moving execution.
The [engine guide](architecture/index.md) explains the detailed data flow.

## Arrangement animation

Workspace captures manual group history during validation and resolves Composition and inventory
references. The application supplies mesh bounds, viewing axes and optional gravity scattering.
The video library assigns persistent physical instances, schedules each group relative to its
attachment, quantizes shared endpoints and samples transformations independently of renderer state.
Range planning publishes [one snapshot per clip](../../contracts/tasks/README.md) inside the export
job. Workers read the snapshot and apply sampled object changes to one session per selected clip.
An arrangement preview uses the same planner with the draft clip and the selected profile.

## Rendering defaults

Resolve the outer rendering context before dispatch. Workers restore the operation
on their request-local project, including its fallback scene. Include the effective
renderer settings in preview and compilation dependencies. Keep model queries and
annotation projection separate from the renderer used to draw profile frames.
