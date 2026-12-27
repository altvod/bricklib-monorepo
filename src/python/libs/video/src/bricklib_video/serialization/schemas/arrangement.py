"""Strict configuration for arrangement clips and reusable transition styles."""

import dataclasses

from marshmallow import Schema, ValidationError, fields, validate, validates_schema

from bricklib_assets.serialization.schemas.tags import TagsField
from bricklib_core.ids.project import TransitionStyleId
from bricklib_core.serialization.schemas.base import DataclassSchema
from bricklib_core.serialization.schemas.ids import TransitionStyleIdSchema


def choice(options, **kw):
    return fields.String(validate=validate.OneOf(options.split()), **kw)


def number(minimum=0, maximum=None):
    return fields.Float(validate=validate.Range(min=minimum, max=maximum))


def vector():
    return fields.List(fields.Float(), validate=validate.Length(equal=3))


def reference():
    return fields.String(validate=validate.Length(min=1))


def easing():
    return choice("linear ease-in ease-out ease-in-out")


class Placement(Schema):
    """Rigid placement or adjacent layout."""

    mode = choice("original offset adjacent")
    offset_mm = vector()
    rotation_degrees = vector()
    relative_to = fields.Integer(validate=validate.Range(min=0))
    direction = choice("left right above below x -x y -y z -z")
    alignment = choice("floor center")
    gap_mm = number()


class Leftovers(Schema):
    """Reserve layout."""

    type = choice("hidden keep scatter composition", required=True)
    shared = fields.Boolean()
    gravity = fields.Boolean()
    composition = reference()
    fallback = choice("hidden scatter")
    seed = fields.Integer()
    placement = fields.Nested(Placement)

    @validates_schema
    def check(self, data, **kw):
        if (data["type"] == "composition") != ("composition" in data):
            raise ValidationError("Supply a composition only for composition leftovers")


class Inventory(Schema):
    """Physical inventory and visibility policy."""

    type = choice("automatic set composition", load_default="automatic")
    mode = choice("flexible conserved")
    set = reference()
    composition = reference()
    include_extras = fields.Boolean()

    @validates_schema
    def check(self, data, **kw):
        for key in ("composition", "set"):
            if (data["type"] == key) != (key in data):
                raise ValidationError(f"Inventory reference mismatch for {key}")


class Endpoint(Schema):
    """One shared endpoint."""

    type = choice("empty manual composition", required=True)
    manual = reference()
    composition = reference()
    group = reference()
    placement = fields.Nested(Placement)
    leftovers = fields.Nested(Leftovers)
    hold_seconds = number()
    omit_unused = fields.Boolean()

    @validates_schema
    def check(self, data, **kw):
        for key in ("manual", "composition"):
            if (data["type"] == key) != (key in data):
                raise ValidationError(f"Arrangement reference mismatch for {key}")
        if data["type"] == "empty" and data.keys() - {"type", "hold_seconds"}:
            raise ValidationError("Empty arrangements only accept a hold")
        if "group" in data and data["type"] != "manual":
            raise ValidationError("Only manual arrangements have groups")
        if data.get("omit_unused") and data["type"] != "composition":
            raise ValidationError("Only Compositions can be filtered")


class Timing(Schema):
    """Local timing in seconds."""

    duration_seconds = fields.Float(validate=validate.Range(min=0, min_inclusive=False))
    delay_seconds = number()
    subassembly_lead_seconds = number()
    easing = easing()
    order = choice(
        "random left-to-right bottom-to-top outside-in inside-out distance projection"
    )
    vector = vector()
    point_mm = fields.List(fields.Float(), validate=validate.Length(equal=3))
    coordinates = choice("source destination")


class Approach(Schema):
    """Optional enactment constraint."""

    mode = choice("none direction full")
    distance_mm = number()


class Path(Schema):
    """Free flight controls."""

    type = choice("straight curved spiral")
    curvature_ratio = number()
    variation = number(0, 1)
    turns = number()
    radius_mm = number()
    handedness = choice("left right")


class Trajectory(Schema):
    """Independent departure and arrival constraints."""

    departure = fields.Nested(Approach)
    approach = fields.Nested(Approach)
    path = fields.Nested(Path)
    reference_frame = choice("subassembly final")


class Appearance(Schema):
    """Opacity curve."""

    type = choice("visible instant fade", required=True)
    start_ratio = number(0, 1)
    end_ratio = number(0, 1)
    easing = easing()

    @validates_schema
    def check(self, data, **kw):
        if data["type"] == "fade" and data.get("start_ratio", 0) >= data.get(
            "end_ratio", 1
        ):
            raise ValidationError("Fade requires increasing progress ratios")
        if data["type"] == "instant" and "end_ratio" in data:
            raise ValidationError("Instant appearance uses start_ratio only")


class Transfer(Schema):
    """Visibility changes outside matching."""

    appearance = fields.Nested(Appearance)
    timing = choice("start distributed end")
    offset_mm = vector()


class Incoming(Transfer):
    """Entrance from hidden stock."""

    mode = choice("error fly-in materialize")


class Outgoing(Transfer):
    """Exit to hidden stock."""

    mode = choice("error fly-away fade")


class Repetition(Schema):
    """Copy construction policy."""

    mode = choice("independent assembled")


class Rotation(Schema):
    """Global turn or individual spin."""

    axis = choice("x y z")
    angle_degrees = fields.Float(required=True)
    pivot_mm = vector()
    easing = easing()
    start_ratio = number(0, 1)
    end_ratio = number(0, 1)

    @validates_schema
    def check(self, data, **kw):
        if data.get("start_ratio", 0) >= data.get("end_ratio", 1):
            raise ValidationError("Rotation requires increasing progress ratios")


class CompleteRotation(Rotation):
    """Leave shared model and brick poses unchanged after the flight."""

    @validates_schema
    def check_turns(self, data, **kw):
        if data["angle_degrees"] % 360:
            raise ValidationError("Model and brick rotations require whole turns")


class Smoothing(Schema):
    position_seconds = number()
    zoom_seconds = number()


class Stability(Schema):
    position_tolerance_ratio = number(0, 1)
    zoom_tolerance_ratio = number(0, 1)


class CameraInterval(Schema):
    start_ratio = number(0, 1)
    end_ratio = number(0, 1)


class Framing(Schema):
    """Orthographic framing settings. Legacy modes still load unchanged."""

    mode = choice("static dynamic cinematic static-scene static-model")
    bounds = choice("motion arrangements explicit")
    arrangements = fields.Raw()
    target_mm = vector()
    width_mm = fields.Float(validate=validate.Range(min=0, min_inclusive=False))
    margin_ratio = number()
    arrangement = fields.Integer(validate=validate.Range(min=0))
    minimum_ratio = number(0.01, 1)
    include_leftovers = fields.Boolean()
    include_entrances = fields.Boolean()
    include_exits = fields.Boolean()
    tracking = choice("weighted settled all")
    smoothing = fields.Nested(Smoothing)
    stability = fields.Nested(Stability)
    containment = choice("visible none")
    pull_back = fields.Nested(CameraInterval)
    push_in = fields.Nested(CameraInterval)
    easing = easing()

    @validates_schema
    def check(self, data, **kw):
        mode = data.get("mode", "static")
        allowed = {"mode", "margin_ratio", "include_leftovers"}
        flights = {"include_entrances", "include_exits"}
        if mode in ("static-model", "static-scene"):
            allowed |= {"arrangement", "minimum_ratio"}
        elif mode == "static":
            allowed.add("bounds")
            bounds = data.get("bounds", "motion")
            if bounds == "explicit":
                allowed = {"mode", "bounds", "target_mm", "width_mm"}
                if not {"target_mm", "width_mm"} <= data.keys():
                    raise ValidationError(
                        "Explicit framing needs target_mm and width_mm"
                    )
            elif bounds == "arrangements":
                allowed.add("arrangements")
                ids = data.get("arrangements", "all")
                if ids != "all" and not (
                    isinstance(ids, list)
                    and ids
                    and all(type(i) is int and i >= 0 for i in ids)
                ):
                    raise ValidationError("Choose all or a list of arrangement indices")
            else:
                allowed |= flights
        else:
            allowed |= flights | {"minimum_ratio", "containment"}
            if mode == "dynamic":
                allowed |= {"tracking", "smoothing", "stability"}
            else:
                allowed |= {"pull_back", "push_in", "easing"}
                a, b = data.get("pull_back", {}), data.get("push_in", {})
                if not (
                    a.get("start_ratio", 0)
                    < a.get("end_ratio", 0.25)
                    <= b.get("start_ratio", 0.7)
                    < b.get("end_ratio", 1)
                ):
                    raise ValidationError("Pull back must finish before the push in")
        if invalid := data.keys() - allowed:
            raise ValidationError(f"Incompatible framing fields: {sorted(invalid)}")


class Camera(Schema):
    """Scene camera."""

    framing = fields.Nested(Framing)
    orbit = fields.Nested(Rotation)


class Motion(Schema):
    """Reusable settings, optionally overridden per transition."""

    timing = fields.Nested(Timing)
    trajectory = fields.Nested(Trajectory)
    incoming_bricks = fields.Nested(Incoming)
    outgoing_bricks = fields.Nested(Outgoing)
    repetition = fields.Nested(Repetition)
    model_rotation = fields.Nested(CompleteRotation)
    spin = fields.Nested(CompleteRotation)
    seed = fields.Integer()


class Transition(Motion):
    """Incoming transition and its destination."""

    destination = fields.Nested(Endpoint, required=True)
    scheduling = choice("automatic source destination sequential simultaneous")
    style = reference()
    matching = choice("nearest random")


@dataclasses.dataclass(frozen=True)
class TransitionStyle:
    """Reusable motion without project references."""

    id: TransitionStyleId
    description: str | None = None
    tags: tuple[str, ...] = ()
    timing: dict | None = None
    trajectory: dict | None = None
    incoming_bricks: dict | None = None
    outgoing_bricks: dict | None = None
    repetition: dict | None = None
    model_rotation: dict | None = None
    spin: dict | None = None
    seed: int | None = None


class TransitionStyleSchema(Motion, DataclassSchema):
    """Project transition style file."""

    dataclass_type = TransitionStyle
    id = TransitionStyleIdSchema(required=True)
    description = fields.String(allow_none=True)
    tags = TagsField(load_default=tuple)

    def dump(self, obj, **kwargs):
        return {k: v for k, v in super().dump(obj, **kwargs).items() if v is not None}
