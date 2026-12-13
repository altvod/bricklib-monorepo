import dataclasses
import enum


class DistanceLiteralPolicy(enum.Enum):
    """Where authors may write length units directly in formulas."""

    UNRESTRICTED = "unrestricted"
    VARIABLES_ONLY = "variables-only"


@dataclasses.dataclass(frozen=True)
class ProjectPolicies:
    """Project-specific authoring rules for linked libraries and manuals."""

    distance_literals: DistanceLiteralPolicy = DistanceLiteralPolicy.UNRESTRICTED

    def allows_distance_literals(self, context: str) -> bool:
        """Use the library collection name or bams as the source context."""
        return (
            self.distance_literals is DistanceLiteralPolicy.UNRESTRICTED
            or context == "variable_definitions"
        )
