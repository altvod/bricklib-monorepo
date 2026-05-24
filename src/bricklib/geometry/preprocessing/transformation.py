from __future__ import annotations

import dataclasses

from bricklib.geometry.primitives.transformation import (
    BasicTransformation,
    ComplexTransformation,
    NullTransformation,
    Transformation,
)


class UnsupportedTransformationError(Exception):
    """
    Raised when a transformation preprocessor cannot handle a transformation type.
    """


@dataclasses.dataclass(frozen=True)
class TransformationPreprocessor:
    """
    Normalizes transformation sequences into simple, renderable forms.
    """

    def flatten(
        self,
        transformation: Transformation,
    ) -> tuple[BasicTransformation, ...]:
        """
        Return the basic transformation steps contained in a transformation.
        """
        if isinstance(transformation, NullTransformation):
            return ()

        if isinstance(transformation, ComplexTransformation):
            return tuple(
                step
                for transformation_step in transformation.steps
                for step in self.flatten(transformation_step)
            )

        if isinstance(transformation, BasicTransformation):
            return (transformation,)

        raise UnsupportedTransformationError(
            f"Unsupported transformation type {type(transformation).__name__}"
        )

    def compose(self, *transformations: Transformation) -> Transformation:
        """
        Compose transformations and normalize the resulting sequence.
        """
        steps = tuple(
            step
            for transformation in transformations
            for step in self.flatten(transformation)
        )

        return self.normalize_steps(steps)

    def normalize(self, transformation: Transformation) -> Transformation:
        """
        Normalize a transformation by removing redundant sequence structure.
        """
        return self.normalize_steps(self.flatten(transformation))

    def normalize_steps(
        self,
        steps: tuple[BasicTransformation, ...],
    ) -> Transformation:
        """
        Normalize an already flattened sequence of basic transformation steps.
        """
        if not steps:
            return NullTransformation()

        if len(steps) == 1:
            return steps[0]

        return ComplexTransformation(steps)
