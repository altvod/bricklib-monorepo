# Rendering Concepts

Rendering in `bricklib` is split between project-level reusable styles and
request-level choices.

This separation matters because a camera direction and lighting setup may be
useful across many images, while output size or "frame these two bricks" is
specific to one render request.

## Asset-Library Scene Presets

Scene presets live in `scene-presets/`.

A scene preset describes the overall visual style:

- camera preset
- lighting preset
- optional edge style

Example:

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

Scene presets intentionally do not include:

- output file path
- output pixel or physical size
- output padding
- camera framing target
- object IDs to frame

Those values are request-specific.

## Renderer presets

A scene can select separate [renderer presets](project-configuration.md#renderer-presets)
for **Preview** and **Export**. Preview defaults to Pyrender. Export inherits
Preview when unset. For example, assign Pyrender to previews and Cycles to
exports for a studio scene. An instruction scene can use Pyrender for both.
Manual panels and final video frames also use their scene's export choice.

Use [Render](studio.md#render-a-still) in Studio or pass `--render-role`
or `--renderer-preset` to the brick and composition CLI commands.
A named preset overrides the scene choice for the whole request. A role
resolves separately for each saved view. An unavailable engine produces
an error on explicit requests. Navigation stays on Pyrender and automatic
refresh uses Pyrender when the preview engine requires an explicit request.

### Translucent materials

A [transmissive material](project-configuration.md#materials) passes tinted
light through a surface. **Specular strength** scales dielectric reflections.
**Roughness** softens both highlights and the view through a pane.
**Transmission haze** adds blur inside the pane while keeping front
reflections sharp. Use **Print layers** for ridges on opaque or transparent surfaces.

Pyrender previews sample a blurred copy of the scene behind the first
visible pane. Blur grows with the distance to the opaque surface.
Haze uses the shortest dimension of the mesh bounds as estimated thickness,
so curved and hollow parts can appear more diffuse than in Cycles. Off-camera
detail and successive refractions through overlapping panes are unavailable.
The shadow map estimates partial occlusion without a color tint.

Cycles traces reflection and rough refraction through solid geometry.
Haze broadens the exit surface response based on the distance the ray
traveled inside the material. Use closed meshes with outward-facing normals. Direct shadows approximate
tinted transmission along straight light rays. The model omits internal
volume scattering and focused caustics. It can take longer to render many
panes. Use Cycles to check overlapping windows and close-up print details.

### Optional Blender installation

Install Blender with Cycles on the machine executing the render. The adapter
requires Blender 4.0 or later and was tested with 4.0.2. Set
`BRICKLIB_BLENDER` to the executable path if `blender` is absent from
`PATH`. macOS also checks `/Applications/Blender.app/Contents/MacOS/Blender`.
An explicit path takes precedence. The standard Docker render image does
not include Blender.

`BRICKLIB_CYCLES_DEVICE` defaults to `AUTO`, which uses Metal when available
and CPU otherwise. Set `CPU` to force CPU tracing or `METAL` to require Metal.
If Blender or the requested device is unavailable the render reports an
error. Use `interactive` to render without Blender.

### Persistent Cycles workers

Each rendering process starts Blender on its first uncached Cycles view.
Further views on that worker share Blender across Cycles presets. The
first view may take longer while Metal compiles kernels. Each job loads
a fresh scene and applies the selected settings. Automatic previews and
Pyrender exports never start Blender.

The child exits after two idle minutes or when the host process closes.
A CLI batch can reuse Blender across views, but separate CLI invocations
start independently. Concurrent render workers each have their own Blender
process and consume additional memory. A cancelled or failed render discards
its child. The next request starts a new one.

Set `BRICKLIB_CYCLES_PERSISTENT=0` on the rendering host before starting
Studio or a worker to use one Blender process per view. For example, to
compare batch performance, run a composition export normally and then
repeat with this variable set. Use uncached views for both runs.

By default, Cycles uses adaptive sampling,
Open Image Denoise, AgX, a procedural studio environment and up to three
diffuse bounces. Ambient occlusion and hemisphere controls are specific to
the Pyrender shader. Cycles computes indirect light from scene geometry.
Its material grain, illustration lines and tone mapping can look different.
Opacity controls coverage and does not model glass refraction.

## CLI Render Presets

CLI render presets live in `cli.yaml`.

They are complete command-line rendering defaults, so they may reference a scene
preset and add request-specific output/framing choices:

```yaml
version: 1
defaults:
  render-preset: manual-step
render-presets:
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

Color formats depend on the render field. Light colors, floor colors, material
colors, and preview colors use `#RRGGBB`; scene backgrounds and fixed edge
colors use `#RRGGBBAA`.

Direct CLI render commands also accept `--opengl-platform native|egl|osmesa`.
The `native` platform uses pyrender's default hidden-window context. The `egl`
and `osmesa` platforms are intended for headless systems with the matching
system OpenGL libraries installed.

## Cameras

Two camera types are currently supported.

Directional cameras define a viewing direction and up vector. They are convenient
for reusable orthographic-style views:

```yaml
camera:
  type: directional
  direction: {dx: "-1", dy: "0.65", dz: "-0.45"}
  up: {dx: "0", dy: "0", dz: "1"}
```

Positional cameras define a camera position, target, up vector, and optional
field of view:

```yaml
camera:
  type: positional
  position: {x: "40 mm", y: "-60 mm", z: "35 mm"}
  target: {x: "0 mm", y: "0 mm", z: "0 mm"}
  up: {dx: "0", dy: "0", dz: "1"}
  field_of_view: 35 deg
```

## Lights

Supported lights:

- `ambient`: base light with optional hemispherical shading, ambient occlusion and
  studio reflections.
- `directional`: light with direction but no position.
- `point`: light emitted from a position.

Directional and point lights use formula-capable vectors and points. Ambient
lights require color and intensity. The [lighting preset](project-configuration.md#lighting-presets)
also controls how surface orientation and nearby geometry affect ambient light.
These effects work independently of directional shadows and leave direct
highlights and emissive outlines unchanged.

Ambient occlusion uses opaque surfaces visible to the camera, including the
floor. It can miss hidden geometry or change near the image boundary as the
camera moves. Set `occlusion_strength` to 0 on all ambient lights to skip this pass.

### Surface highlights

The renderer smooths shading across adjacent faces that turn by less than 20°.
This softens curved walls while preserving sharp ridges. For each part,
edge rounding uses the brick geometry's `bevel_radius_mm`, then the material's
`representation.bevel_radius_mm`, then 0.12 mm. Zero skips rounding while
preserving grain, print layers and curved surface smoothing.

Pyrender blends normals near convex creases. Cycles samples nearby surfaces
with its Bevel shader. Its renderer preset controls sampling quality through
`bevel_samples`. Both engines use the same radius, but highlights can differ
on narrow ribs and inside corners. Keep the radius small compared with the
thinnest feature. Rounding changes shading only. The mesh, silhouette,
shadow outline and illustration lines retain their original geometry.

Brick surfaces reflect a procedural studio with overhead and side lights.
A [lighting preset](project-configuration.md#lighting-presets) can add finite
rectangular panels. Their positions scale with the bounds of the visible bricks,
excluding the floor. Changes to the assembly can move the panels between frames.
Exposure adjusts reflections independently of the direct lights.
Cycles uses panels visible to glossy rays only. With panels enabled the floor
remains visible to the camera and receives shadows, but glossy rays pass through
it so lower panels can be reflected in vertical windows.
Pyrender approximates panel coverage and blur with a per-surface shader.
The reflection changes with viewing angle, surface orientation, metallic
finish and roughness. Rough finishes spread highlights over a wider area.
In Pyrender, ambient occlusion can darken the reflection. Other
bricks do not appear in the reflection. The floor and illustration lines
receive no studio reflections.

## Output Size

Pixel output:

```yaml
output:
  type: pixel
  size:
    width_px: 1200
    height_px: 900
  padding:
    top_px: 20
    right_px: 20
    bottom_px: 20
    left_px: 20
```

Physical output:

```yaml
output:
  type: physical
  size:
    width:
      value: "100"
      unit: millimeters
    height:
      value: "80"
      unit: millimeters
  resolution:
    dpi: 300
  padding:
    top:
      value: "5"
      unit: millimeters
    right:
      value: "5"
      unit: millimeters
    bottom:
      value: "5"
      unit: millimeters
    left:
      value: "5"
      unit: millimeters
```

Physical output is useful when images must be placed in print/PDF layouts at a
known scale.

## Camera Framing

Fit framing makes the selected target objects visible with a margin:

```yaml
framing:
  type: fit
  target:
    type: visible-objects
  margin_ratio: 0.16
```

Supported targets:

- `whole-scene`: frame every object in the scene.
- `visible-objects`: frame every visible object.
- `objects`: frame an explicit list of render object IDs.

## Edge Styles

Edge styles draw feature-edge overlays on top of model surfaces.

Supported shading styles:

- `fixed`: draw all edges with one color.
- `relative`: derive edge color from the object's material color by changing
  lightness.
- `natural-chamfer`: shade edges as if they were small chamfer faces.
- `no-lines`: disable edge lines.

Example:

```yaml
edge_style:
  shading:
    type: relative
    lightness_delta: -0.45
  crease_angle_degrees: 35
  include_boundary_edges: true
  surface_offset_mm: 0
  width_mm: 0.15
```

`surface_offset_mm` controls explicit displacement from the surface. Keep it at
`0` if edge strips should not float above the model.

## Directional shadows

With `environment.shadows.enabled: true`, the renderer fits shadows to the
visible geometry. For example, increasing floor padding from 200 mm to 1000 mm
extends the floor without reducing shadow detail on the bricks.

Shadows stay sharp near contact and soften as the gap between the casting
object and the receiving surface grows. Adjust each directional light's
[angular size and shadow casting](project-configuration.md#lighting-presets)
in its lighting preset. The scene shadow switch overrides all lights.

## Materials

Asset-library materials are converted to renderer materials before rendering.
The current material representation supports:

- hex color
- opacity
- metallic coefficient
- roughness and specular strength coefficients
- optional transmission weight, index of refraction and haze
- [procedural surface texture](project-configuration.md#materials) with grain
  size in millimeters, color variation, roughness variation and normal strength.
  Grain follows the brick during motion and fades as it becomes too small to
  resolve. No texture images or UV coordinates are required.
- optional [colored specks](project-configuration.md#materials) fixed to the
  object during motion. Small specks blend into the average color as the
  camera moves away.

Materialized bricks may use a single material for the whole model or assign
materials to named model parts.

## Manual Step Rendering

Manual rendering can produce:

- buffer steps, showing staged bricks before they are assembled
- subassembly steps, showing the current subassembly state
- subassembly repetition steps, presented as multiplication, counted addition,
  or loose addition
- no-output steps, which are intentionally hidden

By default, buffer images use the same final image size as subassembly images.
Tile sizes are derived from that output size and the chosen buffer layout. If the
arranged buffer contents are smaller than the output image, the surrounding area
is filled with the background color. If the contents are too large, they are
reduced to fit.

Buffer pieces are shown at the same scale within each buffer image by default,
so a small connector remains visibly smaller than a larger block instead of each
piece filling its own tile independently.

Counted buffer and repetition views can show quantity labels for every tile or
only for counts greater than one. The default is `only-multiple`.

Project-level manual styles configure the default subassembly image size, buffer
image size, buffer layout, backgrounds, and emphasis styles. See
[Manual style configuration](manual-configuration.md).

Compiled manual images keep their raster metadata alongside the image files.
That metadata includes pixel size and, when available, physical size and
resolution. This allows later document-generation code to place already-rendered
manual images without rerendering the 3D scene.
