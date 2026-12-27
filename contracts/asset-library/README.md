# Asset library

[Basic library](../../examples/basic/asset-library) is a working directory tree.
Read each asset ID from its source as a flat string. Multiword field names use
snake_case. Tagged types and serialized enum values use kebab-case.

IDs are opaque. A name cannot confer a role or imply a relationship. Resolve
dependencies by explicit references. Renaming an asset and updating its references
must preserve behaviour. Temporary previews must never shadow user assets.

| Read this definition | Resolve these inputs |
| --- | --- |
| Variable | Formula and referenced variables |
| Connection primitive | Continuous or indexed rotation symmetry |
| Connection port | Provided and accepted primitive IDs, frames, offsets, enactments |
| Brick geometry | Model filename, offset, named ports and their placement |
| Materialized brick | Geometry and material assignments |
| Transform template | Ordered transformations |
| Lighting preset | Typed lights and optional [reflection environment](../../docs/public/reference/project-configuration.md#lighting-presets) |
| Renderer preset | Engine and optional typed settings from its registered descriptor |
| Scene preset | Camera, lighting, preview and export renderer references and reusable environment settings |

[Library loader fields](../../src/python/libs/assets/src/bricklib_assets/asset_library/schema.py)
define directories and source tracking. [Schemas](../../src/python/libs/assets/src/bricklib_assets/serialization/schemas)
define the payloads. Validate formulas before creating runtime geometry. Preserve
tag edits in source. Asset mutations follow the [HTTP contract](../api/README.md).

## Rendering colors

Author material, speck, floor and light colors as sRGB. The pyrender backend
decodes these channels to linear RGB before lighting. Opacity, metallic and
roughness are scalar factors and keep their original values. For surfaces
without accent lines, use `edge_style.shading.type: no-lines`.

The optional [material surface texture](../../docs/public/reference/project-configuration.md#materials)
uses a scale in millimeters and unitless variation strengths. Omitting it selects
automatic grain for opaque PLA. An explicit disabled texture keeps that material
smooth. The setting is independent of colored specks.

Material `representation.bevel_radius_mm` and brick geometry `bevel_radius_mm`
are optional finite nonnegative numbers in millimeters. The geometry value
takes precedence over the material value. If both are absent the renderer
uses 0.12 mm. Explicit zero disables simulated rounding. Round trips preserve
the difference between zero and omission.

Optional `representation.specular_strength` ranges from 0 to 1 and defaults
to 0.5 for natural dielectric reflectance. It applies independently of transmission.
Optional [material transmission](../../docs/public/reference/project-configuration.md#materials)
uses `representation.transmission` with required `weight` and optional
`ior` and `haze`. Haze ranges from 0 to 1 and defaults to 0. When weight is positive, automatic PLA grain
is suppressed. Explicit surface texture still applies. Existing opacity and
emphasis control coverage independently.

Optional `representation.print_layers` controls local ridges on any material.
Its fields are `enabled`, `layer_height_mm`, `strength` (0 to 5) and `direction`.
This section takes precedence over legacy `transmission.layer_height_mm`,
including when disabled.

Material `direction` accepts a numeric `{dx, dy, dz}` vector or a legacy
axis string. Geometry `print_direction` overrides it using three unitless
components or formulas. Omission inherits each material's direction.
See [print direction](../../docs/public/reference/project-configuration.md#print-direction).
