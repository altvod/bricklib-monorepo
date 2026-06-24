# Video Configuration

Project videos are YAML assets that describe a composed video timeline. The
current implementation loads and indexes video configuration, reusable video
export profiles, and reusable manual animation styles. Rendering, frame
composition, and video encoding are planned as later layers.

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

Tag overrides use manual step tags and are applied by future animation
resolution logic.
