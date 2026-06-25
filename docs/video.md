# Video Configuration

Project videos are YAML assets that describe a composed video timeline. The
current implementation loads and indexes video configuration, reusable video
export profiles, and reusable manual animation styles. It can resolve a video
into a renderer-independent semantic timeline, sample that timeline into
per-frame plans, pre-render static and manual-derived layers, compose real PNG
frames, write deterministic image-sequence manifests, and encode real video
files through FFmpeg. True mid-action assembly geometry interpolation is planned
as a later layer.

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
  - type: composition
    name: title
    duration_seconds: 1.25
    background: "#FFFFFFFF"
    layers:
      - type: text
        text: Main build
        placement:
          anchor: center
        style:
          color: "#202020FF"
          font_size_px: 72
  - type: manual
    manual: main-build
    manual_style: clean-manual
    animation_style: default-motion
    include_tags:
      - main
    layers:
      - type: text
        text: Main steps
        placement:
          anchor: top-left
          offset_x_px: 24
          offset_y_px: 24
  - type: hold
    duration_seconds: 1.5
```

Supported clip types:

| Type | Fields |
| --- | --- |
| `manual` | `manual`, optional `manual_style`, optional `animation_style`, optional `include_tags`, optional `exclude_tags`, optional shared `background`, optional shared `layers`. |
| `composition` | `duration_seconds`, optional `background`, optional `layers`. This is the static clip type for title cards, still images, text cards, and other non-manual compositions. |
| `hold` | `duration_seconds`, optional `background`, optional `layers`. |

All clip types can carry layered overlays:

| Layer | Fields |
| --- | --- |
| `text` | `text`, optional `placement`, optional `style`. |
| `image` | `path`, optional `placement`, optional `opacity`, optional `target_size`, optional `frame`. |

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

## Rendering And Exporting Videos

Configured project videos can be rendered from the CLI:

```text
brickcli project video render VIDEO_ID [--output FILE] [--frames-dir DIR] [--keep-frames] [--ffmpeg PATH]
```

The referenced video's export profile selects the frame rate, frame size,
container, codec, bitrate, and pixel format. When `--output` is omitted,
single-file videos are written under
`~/.bricklib/cache/projects/<project-id>/videos/<video-id>.<container>`.
Image-sequence profiles write a manifest directory under the same video cache.

Frame files are rendered as numbered images before encoding. They are normally
temporary. Pass `--keep-frames` to retain them, optionally with `--frames-dir`
to choose the frame directory. `--ffmpeg` overrides the executable path for
single-file profiles.

Studio exposes an Export companion tab for project video assets. The export
button sends the current editor draft through the asynchronous file-export API,
then downloads the produced artifact. The corresponding API export kind is
`video-draft`. Draft file export intentionally supports only single-file video
profiles; image-sequence profiles can still be rendered through the configured
video render path.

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
static compositions, reusable text/image layers, and holds without rendering
pixels.

The timeline layer is intentionally renderer-independent. Frame planning samples
these events at the selected export profile frame rate and turns them into
renderer and compositor requests.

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

## Build Pipeline

The video build pipeline uses DTOs between each major boundary. A build
orchestrator coordinates frame sampling, pre-rendering, frame composition,
frame-file writing, and encoding:

```mermaid
flowchart LR
    timeline["VideoTimeline"]
    sampler["VideoFrameSampler"]
    plan["VideoFramePlanSequence"]
    resolver["AnimationResolver"]
    prerender["VideoFramePreRenderer"]
    composer["VideoFrameComposer"]
    writer["VideoFrameFileWriter"]
    encoder["VideoEncoder"]
    output["VideoEncodingResult"]

    timeline --> sampler --> plan
    plan --> prerender
    resolver --> prerender
    prerender --> composer --> writer --> encoder --> output
```

Concrete pieces currently provided:

- `AnimationResolver` samples easing curves, enter/exit transitions, popup
  opacity and offsets, and camera transition progress without touching pixels.
- `StaticVideoFramePreRenderer` converts composition clip text/image layers and
  animated overlay text into frame layers.
- `ManualAnimationFramePreRenderer` layers rendered manual step imagery, buffer
  popup imagery, and shared static overlays.
- `ImageComposerVideoFrameComposer` uses the image composition backend to
  produce concrete PNG frames from pre-rendered layers.
- `ProjectManualAnimationFramePreRendererFactory` renders manual step sources
  for project-backed manual animation clips.

The provided `RawImageVideoFrameFileWriter` writes composed image bytes to
numbered frame files. The provided `ImageSequenceVideoEncoder` writes a
deterministic manifest for those frame files and is useful for tests and
pipeline inspection.

The provided `FfmpegVideoEncoder` converts numbered frame files into video files
using an `ffmpeg` executable. FFmpeg must be installed and discoverable on
`PATH`, unless the encoder is configured with an explicit executable path. The
video build request's `output_path` is a file path for FFmpeg-backed encodes and
a directory path for image-sequence manifest output.

The FFmpeg encoder currently supports sequential frame names such as
`frame-000000.png`, `frame-000001.png`, and so on. It derives an FFmpeg image
sequence pattern from those files and fails clearly if frames are missing, have
different filename patterns, or use non-contiguous numbers.

Codec aliases:

| Profile `codec` | FFmpeg encoder |
| --- | --- |
| `h264`, `h.264`, `avc` | `libx264` |
| `h265`, `h.265`, `hevc` | `libx265` |
| `vp8` | `libvpx` |
| `vp9` | `libvpx-vp9` |

For H.264 and H.265 profiles without an explicit `pixel_format`, the encoder
defaults to `yuv420p` for broad playback compatibility. Because `yuv420p` uses
chroma subsampling, the encoder rejects odd frame dimensions before invoking
FFmpeg.

Manual animation pre-rendering currently uses completed manual step output
imagery. It can separate complex manual outputs into a main assembly layer and
buffer popup layer where the manual step output exposes those components.
Buffer popup background colors, popup opacity and offsets, static clip
backgrounds, static image and text layers, and manual clip overlay layers are
applied by the concrete pre-rendering and composition path.

It does not yet render intermediate connection or enactment transforms inside a
single action, nor does it interpolate real manual camera matrices. The timeline
and animation DTOs carry the progress values needed for those later
geometry-level renderer hooks.
