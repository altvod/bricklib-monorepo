from __future__ import annotations

import dataclasses
from typing import Any

from marshmallow import EXCLUDE, Schema, fields, post_load, validate

from bricklib_execution.config import OrchestrationConfig, WorkerPoolConfig


class WorkerPoolConfigSchema(Schema):
    """
    Marshmallow schema for one worker pool configuration.
    """

    class Meta:
        """
        Marshmallow options for worker pool configuration.
        """

        unknown = EXCLUDE

    workers = fields.Integer(
        required=False,
        load_default=1,
        validate=validate.Range(min=1),
    )
    capabilities = fields.List(
        fields.String(validate=validate.Length(min=1)),
        required=True,
    )
    max_tasks_per_worker = fields.Integer(
        data_key="max-tasks-per-worker",
        required=False,
        load_default=50,
        validate=validate.Range(min=1),
    )
    task_timeout_seconds = fields.Float(
        data_key="task-timeout-seconds",
        required=False,
        allow_none=True,
        load_default=None,
        validate=validate.Range(min=0, min_inclusive=False),
    )
    opengl_platform = fields.String(
        data_key="opengl-platform",
        required=False,
        allow_none=True,
        load_default=None,
        validate=validate.OneOf(("native", "egl", "osmesa")),
    )

    @post_load
    def make_pool(self, data: dict[str, Any], **_: Any) -> dict[str, Any]:
        """
        Return normalized pool fields; the mapping key supplies the pool ID.
        """
        data["capabilities"] = tuple(data["capabilities"])
        return data


class OrchestrationDefaultsSchema(Schema):
    """
    Marshmallow schema for shared orchestration defaults.
    """

    class Meta:
        """
        Marshmallow options for orchestration defaults.
        """

        unknown = EXCLUDE

    default_task_timeout_seconds = fields.Float(
        data_key="task-timeout-seconds",
        required=False,
        allow_none=True,
        load_default=None,
        validate=validate.Range(min=0, min_inclusive=False),
    )
    default_max_retries = fields.Integer(
        data_key="max-retries",
        required=False,
        load_default=0,
        validate=validate.Range(min=0),
    )
    worker_shutdown_grace_seconds = fields.Float(
        data_key="worker-shutdown-grace-seconds",
        required=False,
        load_default=5.0,
        validate=validate.Range(min=0),
    )
    manual_preview_batch_size = fields.Integer(
        data_key="manual-preview-batch-size",
        load_default=8,
        validate=validate.Range(min=1),
    )
    video_frame_range_size = fields.Integer(
        data_key="video-frame-range-size",
        required=False,
        load_default=300,
        validate=validate.Range(min=1),
    )


class OrchestrationConfigSchema(Schema):
    """
    Marshmallow schema for project-level worker orchestration config.
    """

    class Meta:
        """
        Marshmallow options for orchestration config.
        """

        unknown = EXCLUDE

    version = fields.Integer(
        required=False,
        load_default=1,
        validate=validate.OneOf([1]),
    )
    defaults = fields.Nested(
        OrchestrationDefaultsSchema,
        required=False,
        load_default=dict,
    )
    pools = fields.Dict(
        keys=fields.String(validate=validate.Length(min=1)),
        values=fields.Nested(WorkerPoolConfigSchema),
        required=False,
        load_default=dict,
    )

    @post_load
    def make_config(self, data: dict[str, Any], **_: Any) -> OrchestrationConfig:
        """
        Create a project-level orchestration configuration value object.
        """
        defaults = data.get("defaults", {})
        if data.get("pools"):
            pools = {
                pool_id: WorkerPoolConfig(pool_id=pool_id, **pool_data)
                for pool_id, pool_data in data["pools"].items()
            }
            # Older project files give the encoder OpenGL and omit assembly.
            if "render" in pools and "project-read" in pools["render"].capabilities:
                pools.setdefault(
                    "assembly", OrchestrationConfig.default().pools["assembly"]
                )
                video = pools.get("video")
                if video and "video-encode" in video.capabilities:
                    pools["video"] = dataclasses.replace(
                        video,
                        capabilities=tuple(
                            c for c in video.capabilities if c != "opengl-render"
                        ),
                    )
        else:
            pools = OrchestrationConfig.default().pools
        return OrchestrationConfig(
            pools=pools,
            default_task_timeout_seconds=defaults.get("default_task_timeout_seconds"),
            default_max_retries=defaults.get("default_max_retries", 0),
            worker_shutdown_grace_seconds=defaults.get(
                "worker_shutdown_grace_seconds",
                5.0,
            ),
            manual_preview_batch_size=defaults.get("manual_preview_batch_size", 8),
            video_frame_range_size=defaults.get("video_frame_range_size", 300),
        )
