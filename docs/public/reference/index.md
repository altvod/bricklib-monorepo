# bricklib Documentation

For navigation, editing gestures and preview controls see the [Studio workspace reference](studio.md).

`bricklib` is a library for rendering reusable 3D brick models and brick
assemblies. It is meant for workflows where parts are connected step by step and
the result needs to become clear, repeatable assembly-instruction images.

The core idea is rendering bricks and assemblies for instruction workflows:

- Bricks are defined as reusable 3D models with materials and named connection
  ports.
- Assemblies are built by placing bricks directly or by connecting compatible
  ports.
- Connection enactments can show how a brick moves from an initial position into
  its connected state.
- BAMS manual scripts describe step-by-step assembly instructions.
- Render presets, cameras, lights, framing, and output sizing make it possible
  to generate consistent images for manuals and other documentation.

## Goals

`bricklib` is aimed at instruction-generation workflows where correctness of
geometry matters as much as the rendered image:

- Load user-defined 3D brick models and material settings.
- Describe compatible connection ports with rotation symmetries.
- Place bricks absolutely, relatively, or by connecting ports.
- Show explicit connection enactments, such as a connector moving into a socket.
- Render single bricks, connected pairs, enactment steps, and larger assemblies.

## Current Tools

- Asset-library and project YAML configuration for bricks, materials,
  connections, cameras, lights, scene styles, manuals, and sets.
- Formula support for dimensions, vectors, axes, transformations, cameras, and
  lights.
- Connected brick placement and explicit connection enactments.
- Image rendering with a `trimesh` + `pyrender` backend.
- BAMS manual scripts for assembly manuals.
- Project-level manual styles for consistent manual image output.
- Manual image bundles that can be reused when generating documents.
- `brickcli` command-line tool for validation and rendering.

## Contents

- [Project configuration](project-configuration.md): asset-library and project
  directory layouts, sets, `cli.yaml`, and common YAML patterns.
- [Formula syntax](formula.md): numbers, units, variables, operators, and
  supported functions.
- [Rendering concepts](rendering.md): scene presets, cameras, lights, render
  output, framing, edge styles, and materials.
- [BAMS manual scripts](bams.md): writing `.bams` files for step-by-step
  assembly manuals.
- [Manual style configuration](manual-configuration.md): reusable visual
  settings for compiled manual images.
- [Document configuration](document-configuration.md): paged document YAML,
  sections, layouts, and document export commands.
- [Video configuration](video.md): project video assets, video export profiles,
  and manual animation styles.
- [Command-line interface](cli.md): `brickcli` commands, arguments, and examples.
- [Architecture](../../internal/architecture/index.md): internal component boundaries and data
  flow for contributors and advanced users.

## Suggested Reading Order

1. Read [Project configuration](project-configuration.md) to understand how
   brick definitions are organized.
2. Use [Formula syntax](formula.md) when writing dimensions and transformations.
3. Read [Rendering concepts](rendering.md) before configuring cameras, lights,
   scene presets, or CLI render presets.
4. Read [BAMS manual scripts](bams.md) when writing assembly manuals.
5. Read [Manual style configuration](manual-configuration.md) before compiling
   manual images.
6. Read [Document configuration](document-configuration.md) when assembling
   manual images into instruction books.
7. Read [Video configuration](video.md) when defining video source assets and
   reusable video export profiles.
8. Use [Command-line interface](cli.md) when validating a project or rendering
   images from the shell.

For contributor-oriented internals, read [Architecture](../../internal/architecture/index.md)
after the user-facing pages.
