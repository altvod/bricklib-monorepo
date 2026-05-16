import decimal
import unittest

from marshmallow import ValidationError

from bricklib.expression.function.function import Function
from bricklib.expression.primitives.base import Unit
from bricklib.expression.primitives.formula import Formula
from bricklib.expression.primitives.function_call import FunctionCall
from bricklib.expression.primitives.number import Number
from bricklib.expression.primitives.variable import VariableName
from bricklib.geometry.primitives.axis import Axis
from bricklib.geometry.primitives.point import Point
from bricklib.geometry.primitives.transformation import (
    ComplexTransformation,
    NullTransformation,
    Rotation,
    Translation,
)
from bricklib.geometry.primitives.vector import Vector
from bricklib.registry.brick_geometry import (
    BrickConnectionName,
    BrickGeometry,
    BrickGeometryId,
)
from bricklib.registry.connection import (
    ConnectionPrimitive,
    ConnectionPrimitiveId,
    ConnectionProvider,
    ConnectionProviderId,
    ContinuousRotationSymmetry,
    DiscreteRotationSymmetry,
)
from bricklib.registry.material import (
    Material,
    MaterialColor,
    MaterialId,
    MaterialRepresentation,
    MaterialType,
    MaterialVendorInfo,
)
from bricklib.registry.materialization import MultiMaterial, SingleMaterial
from bricklib.registry.materialized_brick import (
    MaterializedBrick,
    MaterializedBrickId,
)
from bricklib.registry.variable_definition import (
    VariableDefinition,
    VariableDefinitionId,
)
from bricklib.serialization.schemas import (
    BrickGeometrySchema,
    ConnectionPrimitiveSchema,
    ConnectionProviderSchema,
    FormulaField,
    MaterializedBrickSchema,
    MaterialSchema,
    VariableDefinitionSchema,
)


class SerializationSchemaTest(unittest.TestCase):
    def setUp(self) -> None:
        self.material_id = MaterialId("mat-red")
        self.geometry_id = BrickGeometryId("brick-2x4")
        self.primitive_id = ConnectionPrimitiveId("stud")

        one = Formula("1")
        two = Formula("2")
        three = Formula("3")
        vector = Vector(one, two, Formula("1 + 2"))
        point = Point(one, two, three)
        self.axis = Axis(point, Vector(one, two, three))

        self.translation = Translation(vector)
        self.rotation = Rotation(
            self.axis,
            decimal.Decimal("90"),
        )
        self.complex_transformation = ComplexTransformation(
            [NullTransformation(), self.translation, self.rotation]
        )

    def test_material_schema_round_trip(self) -> None:
        material = Material(
            id=self.material_id,
            type=MaterialType("pla"),
            vendor_info=MaterialVendorInfo(
                vendor_name="Acme",
                vendor_material_id=None,
                vendor_material_name="Red PLA",
            ),
            representation=MaterialRepresentation(MaterialColor("#ff0000")),
        )
        schema = MaterialSchema()

        self.assertEqual(schema.load(schema.dump(material)), material)

    def test_connection_schemas_round_trip(self) -> None:
        primitive = ConnectionPrimitive(
            self.primitive_id,
            DiscreteRotationSymmetry(rotation_count=4),
        )
        provider = ConnectionProvider(
            id=ConnectionProviderId("stud-provider"),
            provided_primitives=[
                ConnectionProvider.ConnectionPrimitivePlacement(
                    self.primitive_id,
                    self.axis,
                    Formula("0 deg"),
                )
            ],
            accepted_primitives=[
                ConnectionProvider.ConnectionPrimitivePlacement(
                    self.primitive_id,
                    self.axis,
                    Formula("30 deg"),
                )
            ],
        )
        dumped_primitive = ConnectionPrimitiveSchema().dump(primitive)

        self.assertEqual(dumped_primitive["rotation_symmetry"]["type"], "discrete")
        self.assertEqual(dumped_primitive["rotation_symmetry"]["rotation_count"], 4)
        self.assertEqual(
            ConnectionPrimitiveSchema().load(dumped_primitive),
            primitive,
        )
        self.assertEqual(
            ConnectionProviderSchema().load(ConnectionProviderSchema().dump(provider)),
            provider,
        )

    def test_continuous_rotation_symmetry_schema_round_trip(self) -> None:
        primitive = ConnectionPrimitive(
            self.primitive_id,
            ContinuousRotationSymmetry(),
        )
        dumped = ConnectionPrimitiveSchema().dump(primitive)

        self.assertEqual(dumped["rotation_symmetry"], {"type": "continuous"})
        self.assertEqual(ConnectionPrimitiveSchema().load(dumped), primitive)

    def test_brick_geometry_schema_round_trip(self) -> None:
        provider = ConnectionProvider(
            id=ConnectionProviderId("stud-provider"),
            provided_primitives=[],
            accepted_primitives=[],
        )
        geometry = BrickGeometry(
            id=self.geometry_id,
            filename="brick.3mf",
            offset=self.complex_transformation,
            connections=[
                BrickGeometry.OffsetConnection(
                    name=BrickConnectionName("top"),
                    offset=self.translation,
                    connection_provider=provider,
                )
            ],
        )
        schema = BrickGeometrySchema()

        dumped = schema.dump(geometry)

        self.assertEqual(dumped["offset"]["type"], "complex")
        self.assertEqual(dumped["connections"][0]["offset"]["type"], "translation")
        self.assertEqual(schema.load(dumped), geometry)

    def test_materialized_brick_schema_round_trip(self) -> None:
        single = MaterializedBrick(
            id=MaterializedBrickId("red-brick"),
            geometry_id=self.geometry_id,
            materialization=SingleMaterial(self.material_id),
        )
        multi = MaterializedBrick(
            id=MaterializedBrickId("multi-brick"),
            geometry_id=self.geometry_id,
            materialization=MultiMaterial(
                [MultiMaterial.MaterializedPart("shell", self.material_id)]
            ),
        )
        schema = MaterializedBrickSchema()

        self.assertEqual(schema.load(schema.dump(single)), single)
        self.assertEqual(schema.load(schema.dump(multi)), multi)

    def test_variable_definition_schema_round_trip(self) -> None:
        variable_definition = VariableDefinition(
            id=VariableDefinitionId("height"),
            name=VariableName("height"),
            value=Formula("2 * 3 mm"),
        )
        schema = VariableDefinitionSchema()

        dumped = schema.dump(variable_definition)

        self.assertEqual(dumped["value"], "2 * 3 mm")
        self.assertEqual(schema.load(dumped), variable_definition)

    def test_formula_field_rejects_non_formula_expression(self) -> None:
        with self.assertRaises(ValidationError):
            FormulaField().serialize(
                "value",
                VariableDefinition(
                    id=VariableDefinitionId("height"),
                    name=VariableName("height"),
                    value=FunctionCall(
                        Function.MUL.value,
                        (
                            Number(decimal.Decimal("2"), Unit.NONE),
                            Number(decimal.Decimal("3"), Unit.MILLIMETERS),
                        ),
                    ),
                ),
            )
