from __future__ import annotations

PROJECT_READ = "project-read"
OPENGL_RENDER = "opengl-render"
DOCUMENT_EXPORT = "document-export"
EXTERNAL_PROCESS = "external-process"
VIDEO_ENCODE = "video-encode"
VIDEO_FRAME_RENDER = "video-frame-render"

RENDER_CAPABILITIES = (PROJECT_READ, OPENGL_RENDER)
DOCUMENT_EXPORT_CAPABILITIES = (PROJECT_READ, OPENGL_RENDER, DOCUMENT_EXPORT)
ASSEMBLY_CAPABILITIES = (PROJECT_READ, "manual-assembly")
TASK_PREPARE_MANUAL = "api.prepare-manual"
VIDEO_EXPORT_CAPABILITIES = (
    PROJECT_READ,
    EXTERNAL_PROCESS,
    VIDEO_ENCODE,
)
VIDEO_FRAME_RENDER_CAPABILITIES = (
    PROJECT_READ,
    OPENGL_RENDER,
    VIDEO_FRAME_RENDER,
)

TASK_DOCUMENT_DRAFT_EXPORT = "api.document-draft-export"
TASK_DOCUMENT_DRAFT_PREVIEW = "api.document-draft-preview"
TASK_VIDEO_EXPORT = "api.video-export"
TASK_VIDEO_EXPORT_RESUME = "api.video-export-resume"
TASK_VIDEO_RENDER_FRAME_RANGE = "api.video-render-frame-range"
TASK_RENDER_ASSET_DRAFT_PREVIEW = "api.render-asset-draft-preview"
TASK_RENDER_BRICK_GEOMETRY_PORT_PREVIEW = "api.render-brick-geometry-port-preview"
TASK_RENDER_BRICK_GEOMETRY_PREVIEW = "api.render-brick-geometry-preview"
TASK_RENDER_MATERIALIZED_BRICK_PREVIEW = "api.render-materialized-brick-preview"
TASK_RENDER_GENERATED_OBJECT_PREVIEW = "api.render-generated-object-preview"
TASK_RENDER_MANUAL_STEP_PREVIEWS = "api.render-manual-step-previews"
TASK_RENDER_ARRANGEMENT = "api.render-arrangement"
TASK_RENDER_COMPOSITION = "api.render-composition"
TASK_RENDER_MANUAL_EDITOR = "api.render-manual-editor"
TASK_MANUAL_DRAFT_EXPORT = "api.manual-draft-export"
