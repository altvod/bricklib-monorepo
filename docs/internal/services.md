# Applications and libraries

```mermaid
flowchart LR
  browser[Studio] -->|HTTP| server[Server]
  cli[CLI] --> app[Application]
  server --> app
  server --> scheduler[Scheduler]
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
See [task semantics](../../contracts/tasks/README.md) and [local mounts](../../infra/local/README.md).
Keep graphics on a worker's main thread. A frame-range task builds a fresh
assembly, replays the required prefix and renders through a persistent session.
The video worker resumes encoding after the child ranges finish.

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
