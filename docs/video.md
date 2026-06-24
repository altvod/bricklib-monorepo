# Video Configuration

Project videos are YAML assets that describe a composed video timeline. The
current implementation loads and indexes video configuration, reusable video
export profiles, and reusable manual animation styles. It can also resolve a
video into a renderer-independent semantic timeline and sample that timeline
into per-frame plans. Real scene rendering and codec-specific video encoding are
planned as later layers.

## Asset Directories

Video-related project assets live in these root-level directories:

| Path | Contents |
| --- | --- |
| `videos/` | Video compositions made from ordered clips. |
| `video-export-profiles/` | Reusable frame-size, frame-rate, codec, and container settings. |
| `manual-animation-styles/` | Reusable motion and overlay settings for manual-derived clips. |

Asset IDs are read from file contents, not filenames.

## Video Assets

A video owns composition-level settings such as canvas aspect ratio. It refers
to a reusable export profile for technical output settings.

```yaml
id: build-guide
description: Animated build guide for the main manual.
export_profile: h264-1080p
canvas:
  aspect_ratio: "16:9"
clips:
  - type: manual
    manual: main-build
    manual_style: clean-manual
    animation_style: default-motion
    include_tags:
      - main
  - type: text
    text: Finished
    duration_seconds: 1.5
```

Supported clip types in the initial source model:

| Type | Fields |
| --- | --- |
| `manual` | `manual`, optional `manual_style`, optional `animation_style`, optional `include_tags`, optional `exclude_tags`. |
| `image` | `path`, `duration_seconds`. |
| `text` | `text`, `duration_seconds`, optional `style`. |
| `hold` | `duration_seconds`. |

Manual, manual style, manual animation style, and export profile references are
flat project asset IDs.

## Video Export Profiles

Export profiles describe reusable technical output settings. Aspect ratio is
not part of the export profile; it belongs to the video canvas.

```yaml
id: h264-1080p
frame_size:
  type: height
  height_px: 1080
frame_rate: 30
container: mp4
codec: h264
bitrate: 12M
pixel_format: yuv420p
```

Frame size modes:

| Type | Meaning |
| --- | --- |
| `height` | Derive width from the video canvas aspect ratio and `height_px`. |
| `width` | Derive height from the video canvas aspect ratio and `width_px`. |
| `fixed` | Use explicit `width_px` and `height_px`. |

## Manual Animation Styles

Manual animation styles provide reusable motion defaults for manual clips.

```yaml
id: default-motion
manual_style: clean-manual
connections:
  direct:
    timing:
      duration_seconds: 0.5
      easing: ease-out
  enacted:
    timing:
      duration_seconds: 1.2
      easing: ease-in-out
buffer_popup:
  animation:
    enter: slide
    exit: fade
    timing:
      duration_seconds: 0.25
camera:
  mode: reposition
  timing:
    duration_seconds: 0.6
tag_overrides:
  delicate:
    camera:
      mode: dissolve
      timing:
        duration_seconds: 1.0
```

Tag overrides use manual step tags and are applied during timeline resolution.

## Timeline Resolution

Video resolution compiles manual clips into BAMS `ManualPlan` objects, applies
manual animation style defaults and tag overrides, filters steps by
`include_tags` and `exclude_tags`, and produces semantic timeline events. These
events describe manual actions, buffer popups, camera transitions, overlay text,
static images, text cards, and holds without rendering pixels.

The timeline layer is intentionally renderer-independent. Later frame planning
can sample these events at the selected export profile frame rate and turn them
into renderer and compositor requests.

## Frame Planning

Frame planning resolves the reusable export profile against the video canvas and
samples timeline events at the selected frame rate. For example, a height-based
`1080` export profile on a `16:9` canvas produces `1920x1080` frame plans.

Each frame plan records:

- frame index and presentation time
- concrete frame duration
- active timeline events for the frame
- each event's clip index, timeline start/end, and normalized progress

Zero-duration events, such as instantaneous allocations, are assigned to the
frame whose interval contains their start time.

## Build Pipeline Interfaces

The video build pipeline is currently an interface spine. A build orchestrator
coordinates these component boundaries using DTOs:

```mermaid
flowchart LR
    timeline["VideoTimeline"]
    sampler["VideoFrameSampler"]
    plan["VideoFramePlanSequence"]
    prerender["VideoFramePreRenderer"]
    composer["VideoFrameComposer"]
    writer["VideoFrameFileWriter"]
    encoder["VideoEncoder"]
    output["VideoEncodingResult"]

    timeline --> sampler --> plan
    plan --> prerender --> composer --> writer --> encoder --> output
```

The provided `RawImageVideoFrameFileWriter` writes composed image bytes to
numbered frame files. The provided `ImageSequenceVideoEncoder` writes a manifest
for those frame files; it is deterministic and useful for tests and pipeline
inspection, but it is not a final MP4/WebM encoder.
