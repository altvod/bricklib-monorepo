# Video Configuration

Project videos are YAML assets that describe a composed video timeline. They can
live at the project root or inside a brick set. The current implementation loads
and indexes video configuration, reusable video export profiles, and reusable
manual animation styles. It can resolve a video into a renderer-independent
semantic timeline, sample that timeline into per-frame plans, pre-render static
and manual-derived layers, compose real PNG frames, write deterministic
image-sequence manifests, and encode real video files through FFmpeg. Manual
animation rendering can interpolate connection enactment motion paths across
video frames when the animation style uses animated connection motion.

## Asset Directories

Video-related project assets live in these directories:

| Path | Contents |
| --- | --- |
| `videos/` | Project-level video compositions made from ordered clips. |
| `sets/<set-directory>/videos/` | Set-level video compositions made from ordered clips. |
| `video-export-profiles/` | Reusable frame-size, frame-rate, codec, and container settings. |
| `manual-animation-styles/` | Reusable motion and overlay settings for manual-derived clips. |

Asset IDs are read from file contents, not filenames. Project-level and
set-level videos share the same flat project video ID namespace.

## Video Assets

A video owns composition-level settings such as canvas aspect ratio. Export
profiles are selected by render/export requests, not stored in the video
configuration.

```yaml
id: build-guide
description: Animated build guide for the main manual.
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
    exclude_tags:
      - skip_video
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
| `manual` | `manual`, optional `manual_style`, optional `animation_style`, optional `step_range`, optional `exclude_tags`, optional shared `background`, optional shared `layers`. |
| `composition` | `duration_seconds`, optional `background`, optional `layers`. This is the static clip type for title cards, still images, text cards, and other non-manual compositions. |
| `hold` | `duration_seconds`, optional `background`, optional `layers`. |

All clip types can carry layered overlays:

| Layer | Fields |
| --- | --- |
| `text` | `text`, optional `placement`, optional `style`. |
| `image` | `path`, optional `placement`, optional `opacity`, optional `target_size`, optional `frame`. |

Manual, manual style, and manual animation style references are flat project
asset IDs.

Manual clip `step_range` limits which manual steps are visible in the video:

```yaml
clips:
  - type: manual
    manual: build
    step_range:
      from: 2
      to: 5
```

Step ranges use one-based inclusive step numbers. The `to` value may exceed the
manual's total step count, but it must be greater than or equal to `from`. If
`from` is greater than the total step count, the manual clip is empty. When
`step_range` is omitted, the whole manual is rendered.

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
brickcli project video render VIDEO_ID --export-profile PROFILE_ID [--output FILE] [--frames-dir DIR] [--keep-frames] [--ffmpeg PATH]
```

`--export-profile` selects the frame rate, frame size, container, codec,
bitrate, and pixel format. When `--output` is omitted, single-file videos are
written under
`~/.bricklib/cache/projects/<project-id>/videos/<video-id>.<container>`.
Image-sequence profiles write a manifest directory under the same video cache.

Frame files are rendered as numbered images before encoding. They are normally
temporary. Pass `--keep-frames` to retain them, optionally with `--frames-dir`
to choose the frame directory. `--ffmpeg` overrides the executable path for
single-file profiles.

The asynchronous file-export API exposes two video export modes:

| Kind | Input | Use |
| --- | --- | --- |
| `video` | A saved project video `asset_ref` and `export_profile_id`. | Export the configured asset without sending source content. |
| `video-draft` | A project video `asset_ref`, `updated_content`, and `export_profile_id`. | Export the current editor draft, including unsaved source changes. |

Both file-export modes currently support only single-file video profiles. The
operation stores the produced artifact and serves it through the operation
download endpoint. Image-sequence profiles can still be rendered through the
configured video render path.

Studio exposes an Export companion tab for project video assets. The export
profile selector lives in that panel. The button uses `video-draft` so the
downloaded artifact reflects the current editor contents, including unsaved
changes.

## Manual Animation Styles

Manual animation styles provide reusable motion defaults for manual clips.

```yaml
id: default-motion
manual_style: clean-manual
connections:
  direct:
    motion: static
    timing:
      duration_seconds: 0.5
      easing: ease-out
  enacted:
    motion: animated
    timing:
      duration_seconds: 1.2
      easing: ease-in-out
subassembly_rotation:
  motion: animated
  pause_seconds: 0
  timing:
    duration_seconds: 0.75
    easing: ease-in-out
buffer_popup:
  max_frame_ratio: 0.35
  placement:
    anchor: top-right
    offset_x_ratio: -0.03
    offset_y_ratio: 0.03
  animation:
    enter: slide
    exit: fade
    slide_distance_ratio: 0.037
    timing:
      duration_seconds: 0.25
overlay_text:
  duration_seconds: 0
  style:
    color: "#262626FF"
    font_size_ratio: 0.089
  placement:
    anchor: center
    offset_x_ratio: 0
    offset_y_ratio: 0
  animation:
    enter: fade
    exit: fade
    slide_distance_ratio: 0.037
    timing:
      duration_seconds: 0.35
camera:
  mode: reposition
  timing:
    duration_seconds: 0.6
  framing:
    mode: static-step
    key_tags: [key_step]
    margin_ratio: 0.12
    include_motion_extents: true
    transition:
      mode: cut
tag_overrides:
  delicate:
    camera:
      mode: dissolve
      timing:
        duration_seconds: 1.0
```

Connection `motion` can be `static` or `animated`. Static motion holds the
completed assembly state for the action duration. Animated direct connections
use the matching connection enactment's transformation path; export fails clearly
if the connected port pair does not define one. Animated enacted continuations
sample the active enactment's remaining translation and rotation steps at the
configured frame rate.

Subassembly rotation `motion` can also be `static` or `animated`. Animated
rotation samples the requested rotation angle over the configured duration and
easing curve. Static rotation shows the completed rotated state immediately for
the action duration. `pause_seconds` adds a static hold of the completed
orientation after every rotation without changing the rotation duration or
easing. It must be nonnegative and defaults to `0`.

Buffer popup `max_frame_ratio` controls the largest popup width and height as a
ratio of the video frame dimensions. It must be greater than `0` and no greater
than `1`, and defaults to `0.35`. Popup images preserve their aspect ratio and
are reduced to fit this bounding box when necessary; smaller source images are
not enlarged.

Repetition labels are shown after preceding manual actions and the repetition
camera transition have finished. Overlay text `duration_seconds` controls how
long a repetition label remains fully visible between its enter and exit
transitions. It must be nonnegative and defaults to `0`; the configured
animation transition duration is added before and after this visible interval.

Manual-animation font sizes, placement offsets, and slide distances are ratios
of the video's shorter frame edge. For example, `font_size_ratio: 0.08` renders
text at eight percent of that edge. Both X and Y placement offsets use the same
basis so layout proportions remain uniform when output resolution or aspect
ratio changes. Placement ratios may be negative; font-size ratios must be
positive and slide-distance ratios must be nonnegative. Pixel fields such as
`font_size_px` and `offset_x_px` are not accepted in manual-animation styles.
Studio presents these ratios as percentages.

Buffer popup artwork is rendered with the referenced manual style's configured
pixel sizes, including tile and collage outputs, labels, spacing, borders, and
corners. The animation style does not alter those internals. After rendering,
the completed popup raster is reduced uniformly when needed to satisfy
`max_frame_ratio`, then placed and animated in frame-relative video coordinates.

Camera `framing.mode` controls how manual animation renders choose the assembly
view used for camera fitting:

- `dynamic-step` keeps the document/manual behavior and fits each rendered
  frame to the currently rendered objects.
- `static-step` fits every rendered frame in a step to that step's completed
  main assembly output. When `include_motion_extents` is true, animated
  connection and subassembly rotation start and final positions are included in
  the fit.
- `key-step` builds a separate camera lane for each rendered subassembly. Each
  step is fitted to the closest current or future key step in the same
  subassembly lane; after the final key, that lane's final key framing is held.
  Steps tagged with `key_tags` are explicit keys, and the last selected
  renderable step in every subassembly lane is always an implicit key.

`margin_ratio` expands the fit around the chosen framing objects. Camera
framing transition `mode: cut` switches directly between resolved lane framings.
`mode: linear` resolves orthographic camera frames for consecutive keys in each
subassembly lane and interpolates camera position, target, zoom, and clipping
values. `lead_seconds` starts the transition before the target key step; this
does not insert additional timeline gap time.

Tag overrides use manual step tags and are applied during timeline resolution.

## Timeline Resolution

Video resolution compiles manual clips into BAMS `ManualPlan` objects, applies
manual animation style defaults and tag overrides, applies optional
`step_range`, hides steps matching `exclude_tags`, and produces semantic timeline
events. Steps outside the visible range and excluded steps are still executed
internally so later assembly state remains valid; they are only omitted from the
visible video timeline and skipped for animation and rendering work. These events
describe manual actions, buffer popups, camera transitions, overlay text, static
compositions, reusable text/image layers, and holds without rendering pixels.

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
- `ManualAnimationFramePreRenderer` renders the causal assembly state selected
  for each sampled frame and layers lazily rendered buffer popup imagery and
  shared static overlays.
- `ImageComposerVideoFrameComposer` uses the image composition backend to
  produce concrete PNG frames from pre-rendered layers.
- `ProjectManualAnimationFramePreRendererFactory` replays the required manual
  prefix and compiles renderer-independent scene, motion, camera, and overlay
  sources for project-backed manual animation clips.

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

Manual compilation does not render completed step images. It records causal
assembly states and motion parameters, then main-scene pixels are produced only
while sampled video frames are rendered. Buffer popup artwork is rendered
lazily when a selected frame first uses it and is cached for the rest of that
frame-render task. Buffer popup background colors, popup opacity and
frame-relative offsets,
static clip backgrounds, static image and text layers, and manual clip overlay
layers are applied by the concrete rendering and composition path.

Linear camera framing transitions currently support resolved orthographic camera
frames. Perspective camera interpolation is intentionally unsupported until a
separate perspective camera-frame DTO is introduced.
