"""Still image profiles. Preview requests default to interactive rendering."""

from enum import StrEnum


class RenderProfile(StrEnum):
    INTERACTIVE = "interactive"
    REALISTIC_DRAFT = "realistic-draft"
    REALISTIC = "realistic"
    REALISTIC_HIGH = "realistic-high"

    @property
    def samples(self) -> int | None:
        """Adaptive Cycles sample ceiling, or None for rasterization."""
        return {
            self.INTERACTIVE: None,
            self.REALISTIC_DRAFT: 16,
            self.REALISTIC: 64,
            self.REALISTIC_HIGH: 256,
        }[self]
