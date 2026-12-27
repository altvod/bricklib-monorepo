# Architecture

See the [Studio UI architecture and design guide](studio/index.md) for navigation, component patterns and preview behaviour.

See [service boundaries and workspace packages](../services.md) for runtime modes and the import graph.

This section is for contributors and advanced users who want to understand how
`bricklib` is organized internally. It is not required reading for writing
project YAML, formulas, or BAMS scripts.

## Component Map

`bricklib` is split into layers that keep user configuration, runtime state, and
renderer-specific details separate.

```mermaid
flowchart TD
    library_yaml["Asset-library YAML"]
    project["Project YAML"]
    library["AssetLibrary DTOs"]
    project_dto["Project DTO"]
    formula["Formula and evaluation"]
    assembly["Assembly state and geometry processor"]
    rendering["Rendering requests and backends"]
    manual["Manual plan processor"]
    bams["BAMS parser and interpreter"]
    compiled["Compiled manual bundle"]
    video["Video source assets"]
    cli["CLI adapter"]
    api["HTTP API adapter"]
    app["Application services"]

    library_yaml --> library
    project --> project_dto
    library --> project_dto
    cli --> app
    api --> app
    app --> project_dto
    project_dto --> formula
    formula --> assembly
    project_dto --> assembly
    project_dto --> rendering
    assembly --> rendering
    bams --> manual
    manual --> assembly
    manual --> rendering
    manual --> compiled
    manual --> video
    video --> rendering
```

## Application Adapters

`bricklib_application` contains project-scoped orchestration services used by
external surfaces. The command-line interface and HTTP API are peer adapters:
they deserialize requests, call application or project services, and serialize
responses. They should not duplicate project loading rules, validation logic,
asset reference behavior, or rendering behavior.

The HTTP API server is started with `brickserver`. It currently loads one
project and exposes project and library browsing/editing endpoints under
`/api`; Studio normally runs separately. The optional `--ui` mode serves built files.
Asynchronous file-export operations are used by Studio for long-running draft
exports such as documents and videos; the API starts an operation, stores an
artifact reference, and serves the final artifact through a separate download
endpoint.

Server-side preview rendering and Studio file exports run through
`bricklib_execution`. The HTTP adapter submits serializable task specs with
required capabilities; the selected scheduler assigns those tasks to
configured worker pools from `orchestration.yaml`. Native OpenGL/document work
therefore happens outside request and operation-manager threads, and video tasks
can be routed to pools that explicitly allow external process execution.
Manual-video frame rendering uses process workers only: video export tasks split
the timeline into near-equal frame ranges based on `video-frame-range-size`,
defer those ranges to render worker processes, and resume encoding after the
child tasks complete. Each range uses a fresh assembly instance, derives its
dependencies from the selected frame plans, and replays only the required manual
prefix without raster rendering. Causal scene states, motion parameters, camera
geometry, and overlay requests cross into the frame renderer; manual step images
do not. Main-scene and required overlay pixels are produced inside the frame
loop using a persistent render session. Native macOS OpenGL context attachment
is serialized across worker processes before parallel rendering begins.
OpenGL/manual rendering must not be parallelized with threads inside a worker
process.

### Operation Task Observability

Task-backed API operations retain a flat snapshot of their orchestration task
tree. Each task snapshot contains its stable task ID, parent task ID, display
label, lifecycle status, attempt counts, timestamps, latest progress, error, and
assigned worker pool/process. Task payloads are deliberately excluded from the
operation API because they can contain source content and internal paths.

The orchestrator is authoritative for task lifecycle state. Worker handlers
report only domain progress through `bricklib_execution`; an API adapter
observes queued, running, waiting, retrying, and terminal transitions and stores
them on the owning operation. A deferred task remains waiting while its children
run and succeeds only after its resume task succeeds. Concurrent child progress
is retained separately by task ID instead of overwriting one shared task value.

The operation manager and local orchestrator may use threads to coordinate
background calls and concurrent process queues. Those coordinator threads do
not execute native rendering or manual assembly work; task handlers requiring
those capabilities execute in the assigned worker processes.

Video export task progress is reported at three levels. The planning task
reports video loading, manual compilation, timeline assembly and sampling, and
range partitioning.
Each range task reports runtime initialization, full prerequisite manual replay,
camera preparation, source preparation, and local frame rendering. The resume
task reports frame validation and encoding. Range tasks expose local frame
counts; a video-specific operation progress aggregator sums those counts into
stable operation-wide rendering progress. Concurrent workers never write
directly to the operation's aggregate progress snapshot.

Studio source editing guidance lives in [UI source editing](ui-source-editing.md).

## Project And Asset Library Loading

The asset-library loader reads reusable asset YAML files into `AssetLibrary`
DTOs. Asset libraries contain user-configured reusable definitions:

- variables
- connection primitives and ports
- brick geometries
- materials and materialized bricks
- camera, lighting, and scene presets
- transform templates

Connection port primitive placements use oriented frame values: asset-library
configuration stores formula-based raw frames, converters evaluate those frames
for assembly/runtime use, and API/Studio detail payloads preserve the same
origin, direction, and reference-direction shape.

The project loader reads `project.yaml`, loads linked asset libraries, and then
adds project-local data such as manual styles, page formats, export profiles,
project manuals, documents, and brick sets. The outer `Project` is the loaded
project view; reusable asset definitions remain grouped inside linked libraries
and the merged asset library.

Library-level and project-level assets share one internal asset model under
`bricklib_assets`. `EntityRef` identifies project and library namespaces, while
`AssetRef(owner, kind, id)` identifies one asset inside one namespace. File names
remain storage locations only; asset IDs are read from file content. The server
loads `project.yaml` and optional `orchestration.yaml` at startup. Studio edits
`cli.yaml` and `studio.yaml` through separate configuration file references.
Cache locations are runtime/user settings and should not be stored in project
configuration.

Project-level assets are first-class dependency-index nodes alongside
library-level assets. Sets may structurally contain manuals, documents, and
videos, but those contained items still use project-level asset IDs and can be
resolved by `AssetRef(ProjectRef(project_id), kind, id)`. The containing set is
recorded as the asset's `structural_parent`, not as its identity owner.

Project dependency indexes are built at project load or reload time. The index
stores direct and transitive dependencies and reverse usages for library and
project assets, so API and UI metadata reads do not need to extract references on
demand.

Project-level materialized brick references resolve to both a project-local
library reference and a materialized brick ID. The merged asset library is useful
for reusable definitions that are unique across the project, but runtime brick
instantiation and manual step rendering use project-aware resolvers so two
linked libraries may contain the same materialized brick ID when references are
qualified with the library ID.

Asset-library and project objects describe user data. They should not own
runtime state, renderer objects, or loaded 3D resources. Cross-boundary code
should use explicit resolvers or converters, such as asset resolvers,
instantiators, and style resolvers.

Project videos, video export profiles, and manual animation styles are
project-level assets. Videos may be stored at the project root or structurally
inside sets. They are loaded and indexed like documents and manual styles: video
assets reference manuals, manual styles, and manual animation styles, while
manual animation styles may inherit a manual style. Video export profiles are
selected by export and frame-planning requests rather than stored in video
assets.
Video resolution compiles manual clips into manual plans and produces a
renderer-independent semantic timeline. Frame planning samples that timeline
into concrete frame DTOs using the selected export profile and video canvas.
Animation resolution, pre-rendering, frame composition, frame-file writing, and
video encoding are separate interfaces connected by an orchestrator, so concrete
renderer and codec implementations do not leak into asset source DTOs or
timeline resolution. Manual animation compilation emits causal scene and motion
data without raster images; the concrete frame renderer produces assembly and
overlay layers only for sampled output frames. Manual-animation configuration
keeps frame-relative 2D layout values unresolved until concrete frame geometry
is known; a video composition adapter then converts them to the compositor's
pixel DTOs. Buffer popup artwork is rendered by the manual renderer with its
manual style's pixel-authored output and presentation settings unchanged. The
video compositor treats that artwork as a completed raster and controls only
its outer size, placement, and animation. The first concrete video-file
encoder shells out to FFmpeg behind the `VideoEncoder` interface, while the
image-sequence encoder remains available for deterministic manifests.
Geometry-level interpolation inside one manual action remains a renderer
extension point.

## Formula And Evaluation

Formula text is kept separate from evaluated quantities.

- `bricklib_core.formula` stores raw formulas.
- `bricklib_expressions.evaluation` parses and evaluates formula expressions.
- The evaluated results are resolved into concrete geometry quantities before
  leaving the evaluation layer.

This separation lets asset-library data stay formula-based while assembly and
rendering code work with already-resolved values.

## Assembly Runtime

The assembly layer owns low-level placement and connection geometry.

- `AssemblyState` is mutable runtime state.
- Subassemblies group placed bricks that move and merge as one unit.
- `AssemblyGeometryProcessor` places bricks, connects ports, and advances
  connection enactments. It also connects or enacts connections between existing
  subassemblies.
- Assembly objects use evaluated geometry and concrete IDs, not raw asset-library
  formulas.

Asset-library bricks cross into this layer through an instantiator, such as
`AssetLibraryBrickInstantiator`, rather than through direct coupling.

## Rendering Runtime

Rendering is described by renderer-independent DTOs and executed by renderer
implementations.

- Scene presets describe reusable visual style: camera, lights, and edge style.
- Render requests add context-specific choices: output size, padding, framing,
  background, and objects.
- Asset-library materials are converted into renderer materials before
  rendering.
- The current concrete backend uses `trimesh` and `pyrender`. Each frame fits
  directional shadow maps to visible mesh bounds in light space. The procedural
  floor only receives shadows. Each light uses the same matrices for depth and
  material passes, with depth comparisons adjusted for the receiving surface's slope.
  The material shader estimates the distance to blockers in light space and
  scales the filter disk by the tangent of half the light's angular diameter.
  The search radius is capped at one eighth of each shadow map dimension.
  Zero diameter keeps the contact filter. Disabling all directional shadows
  skips directional shadow passes.
- Ambient lights use world +Z as the upper hemisphere. Each light scales its
  linear RGB contribution by orientation and then by screen-space occlusion.
  The renderer combines the coefficients per channel, preserving independent
  strengths on differently colored lights. An opaque camera depth pass shares
  the shadow framebuffer after the directional passes, with a separate texture
  for the frame. The shader reconstructs view-space positions and samples
  horizons up to 18 mm away. Transparent parts and accent strips do not occlude.
  Mask renders and scenes with no ambient occlusion skip the extra pass.

The workspace resolves the automatic opaque PLA finish before creating render
materials. The material shader shares object coordinates and a stable instance
seed between grain and specks. Grain samples two bands of 3D value noise,
attenuated by projected pixel size. Its analytic gradient perturbs the shading
normal. Shadow depth comparisons and ambient occlusion use the geometric normal.
Depth and segmentation passes omit both surface effects.

Automatic shading computes angle-weighted normals per connected fan of
triangle corners. The unindexed brick primitive uses its spare tangent channel
for three interpolated distances to convex edges. The fragment shader uses
their gradients to rotate the shading normal near each edge before applying
grain. This assumes brick materials have no tangent-space normal map.
Explicit flat and smooth renderer overrides bypass this automatic treatment.
The shadow receiver bias allows for shallow changes between neighboring facets.
World-space studio reflections use the viewing ray, shading normal, Fresnel
term and roughness. Ambient lights supply separate RGB coefficients for
reflected light and its occluded fraction.

[Reflection panels](../../../src/python/libs/rendering-pyrender/src/bricklib_rendering_pyrender/reflections.py)
derive one frame and panel list from the resolved lighting preset and scene.
OpenGL uploads the rows once per shader program per frame. Cycles reads them
from the scene payload and builds glossy-only emissive rectangles. Omitted
settings bypass this step. Light overrides replace the environment as well.

[Rough transmission](../../../src/python/libs/rendering-pyrender/src/bricklib_rendering_pyrender/transmission.py)
uses the camera depth prepass even with occlusion disabled. It skips panes
in that prepass, draws opaque geometry first and resolves one color pyramid
before drawing transmissive meshes. Material-specific program variants
sample that pyramid with a depth-dependent footprint including haze.
Transmission attenuates diffuse shading while preserving surface highlights.
The default specular strength of 0.5 matches the Cycles Specular IOR Level.
Cycles approximates haze with extra roughness on back faces using ray length.
Both engines use 2.25 mm as the reference path and cap haze growth at 9 mm. Light-space coverage
is dithered before the existing contact and penumbra filters. Cycles uses
the same material coefficients with Principled transmission and a separate
transparent shader for direct shadow rays. Model-local print layers compose
with grain in the surface shader and the Cycles bump chain. Interactive
fades unresolved ridges using screen-space derivatives. Geometry evaluation
carries an optional normalized print direction on the file model reference.
It overrides the direction of enabled layers before prototype caching. Both
shaders project model-local positions onto the unit vector before dividing
by pitch.

Still requests select a scene role or a renderer preset. The application
resolves the engine and settings for each view and passes the resulting
`Configuration` to the registered factory. The application keeps one
Pyrender instance. `CyclesRenderer` shares its model cache and
scene preparation without creating an offscreen GL context. A private
temporary directory carries JSON metadata and numeric NPZ mesh arrays to
a factory-startup Blender process. Only Blender imports `bpy`. The adapter
composites the requested background over the transparent PNG and preserves
the resolved output metadata.

The [Cycles worker](../../../src/python/libs/rendering-pyrender/src/bricklib_rendering_pyrender/cycles_worker.py)
is local to each rendering process. It lazily starts a single child and
serializes access across renderer instances. A private stdin pipe carries
one JSON line per job with its temporary directory, sample limit and device.
The driver resets factory settings before loading each scene, then publishes
a completion marker after the PNG write. A changed binary or device starts
a new child. Sample limits can change between jobs on the same child.

Cancellation while queued leaves the active request alone. Active cancellation,
failure or a 30-minute render timeout discards the child without replaying
the job. Idle expiry and host shutdown close stdin. The one-shot fallback
uses the same scene builder, driver and pixel cache identity. No new scheduler
task, service, network port or project setting is needed.

Renderer extension should happen through renderer base classes and inheritance.

## Model Inspection

Model inspection extracts structural information from model files without
rendering images. The web editor uses it to list the actual named parts of a
brick-geometry model before editing multi-material assignments.

The generic `ModelInspector` interface lives outside the rendering runtime. The
current concrete implementation uses the same trimesh model loading and mesh
extraction behavior as the renderer, so inspected part IDs match the IDs used
during material resolution.

## Manual Runtime

Manual generation is layered so script processing, assembly mutation, rendering,
and output storage can evolve independently.

```mermaid
flowchart LR
    source[".bams source"]
    parser["BAMS parser"]
    interpreter["BAMS interpreter"]
    plan["ManualPlan"]
    compiler["ManualCompiler"]
    runner["ManualPlanRunner"]
    processor["ManualPlanProcessor"]
    step_renderer["StepOutputRenderer"]
    store["CompiledManualStore"]

    source --> parser --> interpreter --> plan
    plan --> compiler --> runner
    compiler --> store
    runner --> processor
    runner --> step_renderer
```

The user-facing BAMS syntax is documented in [BAMS manual scripts](../../public/reference/bams.md).
User-facing manual style files are documented in
[Manual style configuration](../../public/reference/manual-configuration.md).

### BAMS Parser

The built-in BAMS parser is implemented with Lark and LALR. It parses source
text into syntax nodes. Parser-specific code is kept in a parser subpackage so
future parser implementations can be added without spreading parser details
through the manual layer.

### BAMS Interpreter

The interpreter turns parsed BAMS into a `ManualPlan`. It resolves BAMS
variables, step references, port references, helper calls, and action calls into
processor-facing DTOs.

Project manual styles are resolved before interpretation. They supply default
buffer output views and plan-level style settings without making the BAMS source
depend on a specific visual preset.

The interpreter is responsible for script-level conveniences such as:

- named step values
- `.steps` and `.last`
- explicit iterators over sequences
- collector handles and extracted typed sequences
- allocation handle generation
- sequential global value resolution
- persistent subassembly-local value maps, separate from active membership
- connection result values, enactment result values, and multi-connection block
  result objects
- explicit subassembly repetition copy plans
- conversion of quoted formulas into evaluated quantities where needed

### Manual Plan

`ManualPlan` is the processor-facing representation. It contains ordered
`ManualPlanStep` objects. Each step contains concrete actions and a declarative
output spec.

This plan layer is intentionally lower-level than BAMS. It should remain usable
from other future frontends, not only from the current script syntax.

### Manual Compiler

`ManualCompiler` coordinates plan execution with compiled-manual storage. It
streams step results from the runner into a `CompiledManualStore`, so output can
be written one step image at a time.

### Manual Plan Processor

`ManualPlanProcessor` mutates manual assembly state. It owns:

- the active assembly state
- the live brick buffer
- newly placed brick tracking
- active connection enactments
- render styles for step outputs
- grouped direct and enacted connections, where the first connection pair drives
  placement and later pairs are validated before all pairs are recorded

It produces declarative `StepOutput` snapshots. It does not write files and does
not know how images are composed.

### Step Output Renderer

`StepOutputRenderer` consumes declarative step outputs and turns them into
raster images. It delegates 3D rendering to a renderer backend and 2D text or
collage work to an image composer.

This separation keeps the processor focused on manual state changes and the
renderer focused on presentation.

## Compiled Manual Bundles

Compiled manuals are stored as a streaming image bundle:

```text
compiled-manual/
  manual-manifest.yaml
  images/
    0001-first_step.png
    0002-second_step.png
```

The manifest records:

- schema version
- source name, if provided
- source path and source hash, if provided
- flat dependency hashes for project assets used by the compiled manual
- compiler metadata, if provided
- step indexes and names
- output kind
- visibility
- relative image paths
- image metadata, such as pixel size, physical size, and resolution

The store has both read and write operations. Step images are written and read at
single-image granularity so large manuals do not need to keep every image in
memory at once.

Document generation is intentionally separate from step image compilation. The
same compiled image bundle can later be reused to experiment with several PDF or
document layouts without rerendering the 3D scene.

## Document Generation

The document layer is implemented under `bricklib_documents`. It is a structured
layout layer over first-class manual sections, gallery image sources, layered
pages, and generated inventory sections. It does not flatten every page into a
single bitmap as its internal representation.

Document generation is split into three responsibilities:

- section content resolution loads rendered manual pages, gallery image
  directories, explicit image lists, layered-page images, and generated
  inventory items;
- pagination turns resolved section content into semantic pages with placed
  image and text items;
- exporters write those pages to a concrete target such as page images, DOCX, or
  PDF.

Exporters preserve layout intent rather than promising byte-identical or
pixel-identical output across formats. The page-image exporter rasterizes pages
directly and is useful for visual verification. Native document exporters should
place image tiles, text, page backgrounds, and page numbers using the target
format's own primitives where possible. For example, DOCX and PDF exporters
should insert manual step images as separate placed images rather than importing
each whole page as a screenshot.

Manual document sections reference manual assets by ID. A document build receives
the compiled-manual cache base directory and compilation mode as runtime inputs.
When no cache base is provided, application commands use
`~/.bricklib/cache/projects/<project-id>/manuals`. Each manual's bundle directory is
derived from the loaded manual asset's source path without the `.bams` suffix,
such as `sets/set-001-basic-bricks/manuals/three-block-line`. Freshness checks
use the compiled manifest's source hash, flat dependency hash list, and
compiler/config metadata.

Paged documents have one resolved document-wide page setup: page size, margins,
bleed, safe area, and output resolution. Project-level `page-formats/` provide
reusable physical page definitions, and document configs can reference them by
ID. Sections control content, layout, background, page numbering, and
pagination/stretching behavior, but they do not change the physical page
format. This keeps print-oriented exports predictable.

Project-level `document-export-profiles/` keep reusable format-specific export
policy separate from semantic document configuration. The application resolves
the selected profile into a per-export policy before calling the exporter.
Standard PDF export uses an explicit sRGB ICCBased color space. PDF/X-1a:2003
export resolves an output intent, flattens pages, converts them to CMYK, and
performs structural conformance checks before returning the result.

### Compiling From CLI

The `brickcli project manual compile` command wraps the parser, interpreter, runner,
renderer, and compiled-manual store:

```bash
brickcli project --project-dir examples/basic/project manual compile \
  three-block-line \
  --output-dir reports/three-block-line-manual
```

Use `brickcli project manual validate --syntax-only` to check only grammar, or
`brickcli project manual validate` to parse, interpret, and execute the plan without
rendering images.

### Compiling From Python

The same pipeline is available through the Python API for custom frontends and
automation.

```python
from pathlib import Path

from bricklib_application.manual import ProjectManualRuntimeFactory
from bricklib_workspace.manual.compilation.compiler import (
    ManualCompilationRequest,
    ManualCompiler,
)
from bricklib_manuals.compilation.filesystem import FileSystemCompiledManualStore
from bricklib_manuals.compilation.model import CompiledManualBuildInfo
from bricklib_workspace.project.project_loader import ProjectLoader

project_dir = Path("examples/basic") / "project"
source_path = project_dir / "manuals" / "three-block-line.bams"
output_dir = Path("reports") / "three-block-line-manual"

project = ProjectLoader().load_project(str(project_dir))
runtime = ProjectManualRuntimeFactory(project_dir, project).build_runtime()
compiler = ManualCompiler(
    plan_runner=runtime.runner,
    store=FileSystemCompiledManualStore(output_dir),
    parser=runtime.dsl_runner.parser,
    interpreter=runtime.dsl_runner.interpreter,
)

compiler.compile_source(
    ManualCompilationRequest(
        source=source_path.read_text(),
        build_info=CompiledManualBuildInfo(source_name=str(source_path)),
    )
)
```

## Documentation Expectations

When public behavior, config format, DSL syntax, generated artifacts, CLI
surface, or architecture changes, update the relevant documentation in the same
change. Architectural changes should update this section so the component map
stays useful.
