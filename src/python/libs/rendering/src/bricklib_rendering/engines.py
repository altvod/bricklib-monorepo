"""Portable engine descriptors shared by asset validation, workers and Studio."""

from dataclasses import asdict, dataclass

type Value = bool | int | float | str


@dataclass(frozen=True)
class Setting:
    key: str
    label: str
    default: Value
    choices: tuple[Value, ...] = ()
    group: str = "Sampling"
    description: str = ""
    enabled_by: str | None = None
    limited_by: str | None = None
    labels: tuple[str, ...] = ()
    manual_only: tuple[Value, ...] = ()

    def normalize(self, value):
        # Match YAML and JSON numbers without treating booleans as integers.
        for candidate in self.choices or (True, False):
            if type(candidate) is type(value) and candidate == value:
                return candidate
            if type(candidate) is float and type(value) is int and candidate == value:
                return candidate
        raise ValueError(f"Invalid {self.key}: {value!r}")


@dataclass(frozen=True)
class Engine:
    id: str
    name: str
    description: str
    point_shadows: bool
    settings: tuple[Setting, ...] = ()
    automatic: bool = False

    def configure(self, values):
        unknown = set(values) - {s.key for s in self.settings}
        if unknown:
            raise ValueError(f"Unknown {self.name} settings: {sorted(unknown)}")
        items = {
            field.key: field.normalize(values.get(field.key, field.default))
            for field in self.settings
        }
        for field in self.settings:
            if field.enabled_by and not items[field.enabled_by]:
                items[field.key] = field.default
            if field.limited_by:
                limit = items[field.limited_by]
                value = items[field.key]
                if (
                    isinstance(limit, (float, int))
                    and isinstance(value, (float, int))
                    and value > limit
                ):
                    raise ValueError(f"{field.label} cannot exceed {field.limited_by}.")
        return Configuration(self.id, tuple(items.items()))

    def metadata(self):
        return {**asdict(self), "default": self.id == "pyrender"}


_QUALITY = ("low", "medium", "high", "very-high")
_LABELS = ("Low", "Medium", "High", "Very high")


ENGINES = {
    engine.id: engine
    for engine in (
        Engine(
            "pyrender",
            "Pyrender",
            "OpenGL rasterization",
            False,
            (
                Setting(
                    "supersampling",
                    "Supersampling",
                    1,
                    (1, 1.5, 2, 3, 4),
                    description="Render larger, then reduce to output size.",
                    labels=("1×", "1.5×", "2×", "3×", "4×"),
                    manual_only=(1.5, 2, 3, 4),
                ),
                Setting(
                    "shadow_quality",
                    "Soft shadow quality",
                    "high",
                    _QUALITY,
                    "Effects",
                    "Sample density for blocker search and penumbra filtering.",
                    labels=_LABELS,
                    manual_only=("very-high",),
                ),
                Setting(
                    "occlusion_quality",
                    "Ambient occlusion quality",
                    "high",
                    _QUALITY,
                    "Effects",
                    "Direction count for contact shading around nearby surfaces.",
                    labels=_LABELS,
                    manual_only=("very-high",),
                ),
                Setting(
                    "transmission_quality",
                    "Transmission quality",
                    "high",
                    (*_QUALITY, "ultra"),
                    "Effects",
                    "Sample density for blurred views through glass.",
                    labels=(*_LABELS, "Ultra"),
                    manual_only=("very-high", "ultra"),
                ),
            ),
            automatic=True,
        ),
        Engine(
            "cycles",
            "Cycles",
            "Blender path tracing",
            True,
            (
                Setting(
                    "max_samples",
                    "Maximum samples",
                    64,
                    (16, 32, 64, 128, 256, 512, 1024),
                    description="Upper limit on paths sampled per pixel.",
                ),
                Setting(
                    "adaptive_sampling",
                    "Adaptive sampling",
                    True,
                    description="Stop sampling when noise meets the target.",
                ),
                Setting(
                    "noise_threshold",
                    "Noise threshold",
                    0.035,
                    (0.1, 0.05, 0.035, 0.02, 0.01, 0.005, 0.001),
                    description="Lower values require less noise before stopping.",
                    enabled_by="adaptive_sampling",
                ),
                Setting(
                    "min_samples",
                    "Minimum samples",
                    8,
                    ("auto", 4, 8, 16, 32, 64),
                    description="Samples before testing noise. Auto uses Cycles.",
                    enabled_by="adaptive_sampling",
                    limited_by="max_samples",
                ),
                Setting(
                    "denoising",
                    "Denoising",
                    True,
                    description="Reduce noise. Fine texture may soften.",
                ),
                Setting(
                    "max_bounces",
                    "Maximum bounces",
                    "auto",
                    ("auto", 4, 6, 8, 10, 12, 16, 24),
                    "Light paths",
                    "Auto uses 5 bounces, or 10 for scenes with transmission.",
                ),
                Setting(
                    "diffuse_bounces",
                    "Diffuse bounces",
                    3,
                    (0, 1, 2, 3, 4, 6, 8),
                    "Light paths",
                    "Indirect lighting on matte surfaces.",
                    limited_by="max_bounces",
                ),
                Setting(
                    "glossy_bounces",
                    "Glossy bounces",
                    2,
                    (0, 1, 2, 3, 4, 6, 8),
                    "Light paths",
                    "Successive reflections in glossy surfaces.",
                    limited_by="max_bounces",
                ),
                Setting(
                    "transmission_bounces",
                    "Transmission bounces",
                    "auto",
                    ("auto", 2, 4, 6, 8, 12, 16, 24),
                    "Light paths",
                    "Auto allows eight events through glass. A pane usually needs two.",
                    limited_by="max_bounces",
                ),
                Setting(
                    "bevel_samples",
                    "Bevel samples",
                    4,
                    (1, 2, 4, 8, 16),
                    "Surface",
                    "More samples smooth bevel highlights at extra cost.",
                ),
            ),
        ),
    )
}


@dataclass(frozen=True)
class Configuration:
    engine: str
    settings: tuple[tuple[str, Value], ...]

    @property
    def automatic(self):
        descriptor = ENGINES[self.engine]
        values = dict(self.settings)
        return descriptor.automatic and all(
            values[field.key] not in field.manual_only for field in descriptor.settings
        )

    def identity(self):
        return self.engine, self.settings

    def payload(self):
        return {"engine": self.engine, "settings": dict(self.settings)}


def configure(engine, settings=None):
    if engine not in ENGINES:
        raise ValueError(f"Unknown rendering engine {engine!r}")
    return ENGINES[engine].configure({} if settings is None else settings)


DEFAULT_RENDERER = configure("pyrender")
