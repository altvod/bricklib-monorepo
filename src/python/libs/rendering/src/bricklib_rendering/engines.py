"""Portable engine descriptors shared by asset validation, workers and Studio."""

from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class Setting:
    key: str
    label: str
    default: bool | int
    choices: tuple[int, ...] = ()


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
        items = []
        for field in self.settings:
            value = values.get(field.key, field.default)
            if type(value) is not type(field.default) or (
                field.choices and value not in field.choices
            ):
                raise ValueError(f"Invalid {self.name} {field.key}: {value!r}")
            items.append((field.key, value))
        return Configuration(self.id, tuple(items))

    def metadata(self):
        return {**asdict(self), "default": self.id == "pyrender"}


ENGINES = {
    engine.id: engine
    for engine in (
        Engine("pyrender", "Pyrender", "OpenGL rasterization", False, automatic=True),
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
                ),
                Setting("denoising", "Denoising", True),
            ),
        ),
    )
}


@dataclass(frozen=True)
class Configuration:
    engine: str
    settings: tuple[tuple[str, bool | int], ...]

    def identity(self):
        return self.engine, self.settings

    def payload(self):
        return {"engine": self.engine, "settings": dict(self.settings)}


def configure(engine, settings=None):
    if engine not in ENGINES:
        raise ValueError(f"Unknown rendering engine {engine!r}")
    return ENGINES[engine].configure({} if settings is None else settings)


DEFAULT_RENDERER = configure("pyrender")
