from __future__ import annotations

import dataclasses

from bricklib.geometry.primitives.transformation import (
    Transformation,
    TransformationStep,
)


class UnsupportedTransformationError(Exception):
    """
    Raised when a transformation preprocessor cannot handle a transformation type.
    """


@dataclasses.dataclass(frozen=True)
class TransformationPreprocessor:
    """
    Combines flat transformation sequences.
    """

    def flatten(
        self,
        transformation: Transformation,
    ) -> tuple[TransformationStep, ...]:
        """
        Return the transformation's flat step list.
        """
        if isinstance(transformation, Transformation):
            return transformation.steps

        raise UnsupportedTransformationError(
            f"Unsupported transformation type {type(transformation).__name__}"
        )

    def compose(self, *transformations: Transformation) -> Transformation:
        """
        Compose transformations by concatenating their step lists.
        """
        return Transformation(
            tuple(
                step
                for transformation in transformations
                for step in self.flatten(transformation)
            )
        )

    def normalize(self, transformation: Transformation) -> Transformation:
        """
        Return the flat transformation sequence.
        """
        return Transformation(self.flatten(transformation))

    def normalize_steps(
        self,
        steps: tuple[TransformationStep, ...],
    ) -> Transformation:
        """
        Wrap an already flat sequence of transformation steps.
        """
        return Transformation(steps)
