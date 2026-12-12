from __future__ import annotations

import abc
import dataclasses

from bricklib.rendering.scene import RenderObject, RenderRequest


class RenderObjectChange(abc.ABC):
    """
    Base class for one render-object scene mutation.
    """

    @abc.abstractmethod
    def __init__(self) -> None:
        """
        Initialize a render-object change.
        """


@dataclasses.dataclass(frozen=True)
class AddRenderObject(RenderObjectChange):
    """
    Add one object to an incremental render scene.
    """

    render_object: RenderObject


@dataclasses.dataclass(frozen=True)
class RemoveRenderObject(RenderObjectChange):
    """
    Remove one object from an incremental render scene.
    """

    object_id: str

    def __post_init__(self) -> None:
        if not self.object_id:
            raise ValueError("Removed render object ID cannot be empty")


@dataclasses.dataclass(frozen=True)
class UpdateRenderObject(RenderObjectChange):
    """
    Replace one existing render object's renderer-facing state.
    """

    render_object: RenderObject


@dataclasses.dataclass(frozen=True)
class RenderSceneDelta:
    """
    Mutations needed to advance one renderer session to a new request state.
    """

    request: RenderRequest
    object_changes: tuple[RenderObjectChange, ...] = ()
    full_reset: bool = False

    def __post_init__(self) -> None:
        object.__setattr__(self, "object_changes", tuple(self.object_changes))


def diff_render_requests(
    previous: RenderRequest | None,
    current: RenderRequest,
) -> RenderSceneDelta:
    """
    Return object-level changes needed to advance from previous to current.
    """
    if previous is None:
        return RenderSceneDelta(
            request=current,
            object_changes=tuple(AddRenderObject(obj) for obj in current.scene.objects),
        )

    if _requires_full_reset(previous, current):
        return RenderSceneDelta(
            request=current,
            object_changes=tuple(AddRenderObject(obj) for obj in current.scene.objects),
            full_reset=True,
        )

    previous_by_id = {obj.id: obj for obj in previous.scene.objects}
    current_by_id = {obj.id: obj for obj in current.scene.objects}
    changes: list[RenderObjectChange] = []

    for object_id in previous_by_id:
        if object_id not in current_by_id:
            changes.append(RemoveRenderObject(object_id))

    for object_id, render_object in current_by_id.items():
        previous_object = previous_by_id.get(object_id)
        if previous_object is None:
            changes.append(AddRenderObject(render_object))
        elif previous_object != render_object:
            changes.append(UpdateRenderObject(render_object))

    return RenderSceneDelta(request=current, object_changes=tuple(changes))


def _requires_full_reset(previous: RenderRequest, current: RenderRequest) -> bool:
    return (
        previous.output != current.output
        or previous.scene_preset != current.scene_preset
        or previous.environment != current.environment
    )
