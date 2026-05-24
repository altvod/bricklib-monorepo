from __future__ import annotations

import dataclasses
from typing import cast

from bricklib.exc import EvaluationError
from bricklib.expression.evaluation.expression_evaluator import ExpressionEvaluator
from bricklib.expression.evaluation.geometry_evaluator import GeometryEvaluator
from bricklib.expression.function.function import Function
from bricklib.expression.function.registry import FUNCTION_REGISTRY
from bricklib.expression.parser.base import FormulaParser
from bricklib.expression.parser.lark import LarkFormulaParser
from bricklib.expression.primitives.base import Expression
from bricklib.expression.primitives.formula import Formula
from bricklib.expression.primitives.function_call import FunctionCall
from bricklib.expression.primitives.number import Number
from bricklib.expression.primitives.variable import VariableReference
from bricklib.geometry.primitives.point import Point
from bricklib.geometry.primitives.vector import Vector
from bricklib.ids.registry import CameraPresetId, LightingPresetId, RenderPresetId
from bricklib.project.model.registry import ProjectRegistry
from bricklib.registry.rendering import (
    CameraPreset,
    LightingPreset,
)
from bricklib.registry.rendering import (
    RenderPreset as ProjectRenderPreset,
)
from bricklib.registry.variable_definition import VariableDefinition
from bricklib.rendering.camera import Camera, DirectionalCamera, PositionalCamera
from bricklib.rendering.lighting import (
    AmbientLight,
    DirectionalLight,
    Light,
    PointLight,
)
from bricklib.rendering.scene import RenderPreset

__all__ = [
    "CircularVariableReferenceError",
    "DuplicateVariableDefinitionError",
    "ProjectRenderingPresetResolver",
    "RenderingPresetResolutionError",
    "ResolvedRenderingPresets",
    "UnknownCameraPresetError",
    "UnknownLightingPresetError",
    "UnknownRenderPresetError",
    "UnknownVariableError",
]


class RenderingPresetResolutionError(Exception):
    """
    Base class for project rendering preset resolution failures.
    """


class UnknownCameraPresetError(RenderingPresetResolutionError):
    """
    Raised when a requested camera preset is absent from the registry.
    """


class UnknownLightingPresetError(RenderingPresetResolutionError):
    """
    Raised when a requested lighting preset is absent from the registry.
    """


class UnknownRenderPresetError(RenderingPresetResolutionError):
    """
    Raised when a requested render preset is absent from the registry.
    """


class DuplicateVariableDefinitionError(RenderingPresetResolutionError):
    """
    Raised when the registry contains multiple definitions for one variable name.
    """


class UnknownVariableError(RenderingPresetResolutionError):
    """
    Raised when a project formula references an undefined variable.
    """


class CircularVariableReferenceError(RenderingPresetResolutionError):
    """
    Raised when project variables reference each other cyclically.
    """


@dataclasses.dataclass(frozen=True)
class ResolvedRenderingPresets:
    """
    Renderer-ready camera and lighting presets resolved from a project registry.
    """

    camera: Camera
    lights: tuple[Light, ...]


class ProjectRenderingPresetResolver:
    """
    Resolves user-defined camera and lighting presets from a project registry.
    """

    def __init__(
        self,
        registry: ProjectRegistry,
        formula_parser: FormulaParser | None = None,
    ) -> None:
        expression_evaluator = _ProjectExpressionEvaluator(
            registry.variable_definitions,
            formula_parser or LarkFormulaParser(),
        )
        self._camera_presets = _map_items_by_id(registry.camera_presets)
        self._lighting_presets = _map_items_by_id(registry.lighting_presets)
        self._render_presets = _map_items_by_id(registry.render_presets)
        self._expression_evaluator = expression_evaluator
        self._geometry_evaluator = GeometryEvaluator(expression_evaluator)

    def resolve(
        self,
        camera_preset_id: CameraPresetId,
        lighting_preset_id: LightingPresetId,
    ) -> ResolvedRenderingPresets:
        """
        Resolve a camera preset and a lighting preset as one render-ready bundle.
        """
        return ResolvedRenderingPresets(
            camera=self.resolve_camera_preset(camera_preset_id),
            lights=self.resolve_lighting_preset(lighting_preset_id),
        )

    def resolve_camera_preset(self, camera_preset_id: CameraPresetId) -> Camera:
        """
        Resolve and evaluate a camera preset.
        """
        return self._evaluate_camera(self._get_camera_preset(camera_preset_id).camera)

    def resolve_lighting_preset(
        self,
        lighting_preset_id: LightingPresetId,
    ) -> tuple[Light, ...]:
        """
        Resolve and evaluate a lighting preset.
        """
        return tuple(
            self._evaluate_light(light)
            for light in self._get_lighting_preset(lighting_preset_id).lights
        )

    def resolve_render_preset(self, render_preset_id: RenderPresetId) -> RenderPreset:
        """
        Resolve and evaluate a full project render preset.
        """
        preset = self._get_render_preset(render_preset_id)
        resolved = self.resolve(
            camera_preset_id=preset.camera_preset_id,
            lighting_preset_id=preset.lighting_preset_id,
        )
        return RenderPreset(
            name=preset.id.value,
            camera=resolved.camera,
            lights=resolved.lights,
            edge_style=preset.edge_style,
        )

    def _get_camera_preset(self, camera_preset_id: CameraPresetId) -> CameraPreset:
        try:
            return self._camera_presets[camera_preset_id]
        except KeyError:
            raise UnknownCameraPresetError(
                f"Unknown camera preset {camera_preset_id.value!r}"
            ) from None

    def _get_lighting_preset(
        self,
        lighting_preset_id: LightingPresetId,
    ) -> LightingPreset:
        try:
            return self._lighting_presets[lighting_preset_id]
        except KeyError:
            raise UnknownLightingPresetError(
                f"Unknown lighting preset {lighting_preset_id.value!r}"
            ) from None

    def _get_render_preset(
        self,
        render_preset_id: RenderPresetId,
    ) -> ProjectRenderPreset:
        try:
            return self._render_presets[render_preset_id]
        except KeyError:
            raise UnknownRenderPresetError(
                f"Unknown render preset {render_preset_id.value!r}"
            ) from None

    def _evaluate_camera(self, camera: Camera) -> Camera:
        if isinstance(camera, DirectionalCamera):
            return dataclasses.replace(
                camera,
                direction=self._evaluate_vector(camera.direction),
                up=self._evaluate_vector(camera.up),
            )

        if isinstance(camera, PositionalCamera):
            field_of_view = camera.field_of_view
            if field_of_view is not None:
                field_of_view = self._evaluate_number(field_of_view)

            return dataclasses.replace(
                camera,
                position=self._evaluate_point(camera.position),
                target=self._evaluate_point(camera.target),
                up=self._evaluate_vector(camera.up),
                field_of_view=field_of_view,
            )

        raise RenderingPresetResolutionError(
            f"Unsupported camera type {type(camera).__name__}"
        )

    def _evaluate_light(self, light: Light) -> Light:
        if isinstance(light, AmbientLight):
            return light

        if isinstance(light, DirectionalLight):
            return dataclasses.replace(
                light,
                direction=self._evaluate_vector(light.direction),
            )

        if isinstance(light, PointLight):
            return dataclasses.replace(
                light,
                position=self._evaluate_point(light.position),
            )

        raise RenderingPresetResolutionError(
            f"Unsupported light type {type(light).__name__}"
        )

    def _evaluate_point(self, point: Point) -> Point:
        return cast(Point, self._geometry_evaluator.evaluate(point))

    def _evaluate_vector(self, vector: Vector) -> Vector:
        return cast(Vector, self._geometry_evaluator.evaluate(vector))

    def _evaluate_number(self, expression: Expression) -> Number:
        evaluated_expression = self._expression_evaluator.evaluate(expression)
        if not isinstance(evaluated_expression, Number):
            raise EvaluationError(
                f"Expected expression {expression!r} to evaluate to a number"
            )

        return evaluated_expression


class _ProjectExpressionEvaluator(ExpressionEvaluator):
    """
    Evaluates project formulas with access to project variable definitions.
    """

    def __init__(
        self,
        variable_definitions: list[VariableDefinition],
        formula_parser: FormulaParser,
    ) -> None:
        self._formula_parser = formula_parser
        self._variables = _map_variables_by_name(variable_definitions)

    def evaluate(self, expression: Expression) -> Expression:
        """
        Evaluate a project expression.
        """
        return self._evaluate(expression, ())

    def _evaluate(
        self,
        expression: Expression,
        variable_stack: tuple[str, ...],
    ) -> Expression:
        if expression.is_evaluated():
            return expression

        if isinstance(expression, Formula):
            return self._evaluate(
                self._formula_parser.parse(expression.body),
                variable_stack,
            )

        if isinstance(expression, VariableReference):
            return self._evaluate_variable(expression, variable_stack)

        if isinstance(expression, FunctionCall):
            return self._evaluate_function_call(expression, variable_stack)

        raise EvaluationError(f"Cannot evaluate expression {expression!r}")

    def _evaluate_variable(
        self,
        expression: VariableReference,
        variable_stack: tuple[str, ...],
    ) -> Expression:
        variable_name = expression.variable.name
        if variable_name in variable_stack:
            cycle = " -> ".join((*variable_stack, variable_name))
            raise CircularVariableReferenceError(
                f"Circular variable reference detected: {cycle}"
            )

        try:
            variable_expression = self._variables[variable_name]
        except KeyError:
            raise UnknownVariableError(
                f"Unknown project variable {variable_name!r}"
            ) from None

        return self._evaluate(variable_expression, (*variable_stack, variable_name))

    def _evaluate_function_call(
        self,
        expression: FunctionCall,
        variable_stack: tuple[str, ...],
    ) -> Number:
        try:
            function_name = Function(expression.function_name)
        except ValueError:
            raise EvaluationError(
                f"Unknown function name '{expression.function_name}'"
            ) from None

        definition = FUNCTION_REGISTRY.get_function(function_name)
        if len(expression.arguments) != definition.arity:
            raise EvaluationError(
                f"Function '{definition.name}' expects {definition.arity} arguments, "
                f"got {len(expression.arguments)}"
            )

        arguments = [
            self._evaluate(argument, variable_stack)
            for argument in expression.arguments
        ]
        if not all(isinstance(argument, Number) for argument in arguments):
            raise EvaluationError(
                f"Function '{definition.name}' arguments must evaluate to numbers"
            )

        numbers = [cast(Number, argument) for argument in arguments]
        values = [argument.value for argument in numbers]
        units = [argument.unit for argument in numbers]

        return Number(
            definition.implementation(*values),
            definition.strategy.evaluate_units(units),
        )


def _map_items_by_id(items):
    return {item.id: item for item in items}


def _map_variables_by_name(
    variable_definitions: list[VariableDefinition],
) -> dict[str, Expression]:
    variables: dict[str, Expression] = {}
    for variable_definition in variable_definitions:
        variable_name = variable_definition.name.name
        if variable_name in variables:
            raise DuplicateVariableDefinitionError(
                f"Duplicate project variable {variable_name!r}"
            )

        variables[variable_name] = variable_definition.value

    return variables
