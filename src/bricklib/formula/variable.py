from __future__ import annotations

import dataclasses


@dataclasses.dataclass(frozen=True)
class VariableName:
    """
    Name of a variable that may be referenced by formulas.
    """

    name: str
