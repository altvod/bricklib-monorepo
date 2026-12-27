# Python workspace

Use `just setup` for the shared uv environment. The root is a non-packaged workspace. Each member has a build backend and declares direct dependencies. See [tooling](../../docs/internal/build-tooling.md) and [service design](../../docs/internal/services.md).

| Package | Responsibility |
| --- | --- |
| [core](libs/core/README.md) | Identifiers, quantities, geometry, formula text, model values and cooperative cancellation. Keep runtime calculations independent of project loading. |
| [expressions](libs/expressions/README.md) | Parse formulas with Lark, evaluate arithmetic and resolve units. Pass variables through the evaluator context. |
| [assembly](libs/assembly/README.md) | Manage resolved brick instances, placements, occupancy, rigid subassemblies and enactments. The geometry processor operates on resolved values. |
| [rendering](libs/rendering/README.md) | Define scenes, framing, environments, renderer interfaces and output requests without importing a concrete graphics backend. |
| [scenes](libs/scenes/README.md) | Convert placed assembly state into renderable scenes. This adapter connects assembly and rendering while keeping their models independent. |
| [rendering-pyrender](libs/rendering-pyrender/README.md) | Load 3MF models and render scenes with trimesh, pyrender and OpenGL. Run just test-render and just test-integration after graphics changes. |
| [assets](libs/assets/README.md) | Define reusable library assets, schema loading, typed references, catalogs and tags. Preserve source tracking across edits. |
| [manuals](libs/manuals/README.md) | Own BAMS grammar and syntax trees, step models, manual rendering and compiled bundle storage. Project-bound execution is integrated in workspace. |
| [documents](libs/documents/README.md) | Resolve page layouts, paginate and export documents. Respect page formats, export profiles and manual image references. |
| [video](libs/video/README.md) | Plan timelines, compose frames and encode output using FFmpeg or an image sequence. Keep assembly replay separate from encoding. |
| [workspace](libs/workspace/README.md) | Load projects, index references, resolve project-dependent inputs, edit source and run project-bound manual plans. Filesystem ownership stays here. |
| [external-apps](libs/external-apps/README.md) | Desktop plugin interface, discovery and host handoff. |
| [external-apps-bambu-studio](libs/external-apps-bambu-studio/README.md) | Optional macOS slicer integration and filament resolution. |
| [execution](libs/execution/README.md) | Schedule capability-based work, track progress and cancellation, and manage native processes or HTTP leases. Keep domain handlers outside this package. |
| [application](libs/application/README.md) | Coordinate validation, compilation, rendering, draft previews and exports through a project-scoped BricklibApplication. CLI and HTTP share these use cases. |
| [tasks](libs/tasks/README.md) | Define task types, required capabilities and handlers. Loading worker_tasks registers handlers. Payloads must work through JSON as well as native process queues. |
| [cli](apps/cli/README.md) | Run just cli project --help. Parse user arguments, build requests and report results. HTTP startup belongs to brickserver. |
| [server](apps/server/README.md) | Start with just server. Expose one loaded project over HTTP, manage operations and schedule tasks. See the HTTP contract before changing requests. |
| [worker](apps/worker/README.md) | Start via just docker-up. brickworker takes --pool render or --pool video and a private --scheduler URL. Keep OpenGL work on the main thread. |
