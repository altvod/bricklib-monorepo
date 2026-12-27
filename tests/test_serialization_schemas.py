import decimal
import unittest

from marshmallow import ValidationError

from bricklib_assets.asset_library.brick_geometry import (
    BrickConnectionName,
    BrickGeometry,
    BrickGeometryId,
)
from bricklib_assets.asset_library.connection import (
    ConnectionEnactmentName,
    ConnectionPort,
    ConnectionPortEnactment,
    ConnectionPortId,
    ConnectionPrimitive,
    ConnectionPrimitiveId,
    ContinuousRotationSymmetry,
    DiscreteRotationSymmetry,
)
from bricklib_assets.asset_library.geometry.axis import RawAxis
from bricklib_assets.asset_library.geometry.frame import RawFrame
from bricklib_assets.asset_library.geometry.point import RawPoint
from bricklib_assets.asset_library.geometry.transformation import (
    RawIdentityStep,
    RawRotationStep,
    RawTransformation,
    RawTranslationStep,
)
from bricklib_assets.asset_library.geometry.vector import (
    RawDirectionVector,
    RawDistanceVector,
)
from bricklib_assets.asset_library.material import (
    Material,
    MaterialId,
    MaterialRepresentation,
    MaterialType,
    MaterialVendorInfo,
)
from bricklib_assets.asset_library.materialization import MultiMaterial, SingleMaterial
from bricklib_assets.asset_library.materialized_brick import (
    MaterializedBrick,
    MaterializedBrickId,
)
from bricklib_assets.asset_library.rendering import (
    AmbientLightDefinition,
    CameraPreset,
    CameraPresetId,
    DirectionalCameraDefinition,
    DirectionalLightDefinition,
    LightingPreset,
    LightingPresetId,
    PointLightDefinition,
    PositionalCameraDefinition,
    SceneEnvironmentDefinition,
    SceneFloorDefinition,
    ScenePreset,
    ScenePresetId,
    SceneShadowDefinition,
)
from bricklib_assets.asset_library.transform_template import TransformTemplate
from bricklib_assets.asset_library.variable_definition import (
    VariableDefinition,
    VariableDefinitionId,
)
from bricklib_assets.serialization.schemas.asset_library import (
    BrickGeometrySchema,
    ConnectionPortSchema,
    ConnectionPrimitiveSchema,
    MaterializedBrickSchema,
    TransformTemplateSchema,
    VariableDefinitionSchema,
)
from bricklib_assets.serialization.schemas.material import (
    MaterialRepresentationSchema,
    MaterialSchema,
)
from bricklib_assets.serialization.schemas.rendering import (
    CameraPresetSchema,
    LightingPresetSchema,
    PhysicalPaddingSchema,
    PhysicalSizeSchema,
    ScenePresetSchema,
)
from bricklib_core.colors.model import RgbaColor, RgbColor
from bricklib_core.formula.formula import Formula
from bricklib_core.geometry.primitives.quantity import Distance, DistanceUnit
from bricklib_core.ids.asset_library import TransformTemplateId
from bricklib_core.models.connection import ConnectionParticipantRole
from bricklib_core.serialization.schemas.color import RgbaColorSchema, RgbColorSchema
from bricklib_core.serialization.schemas.expression import FormulaField
from bricklib_expressions.evaluation.quantity import EvaluatedNumber, Unit
from bricklib_rendering.composition.model import (
    BorderLineStyle,
    BottomRightImageAnchor,
    BottomRightTextAnchor,
    CenterRightTextAnchor,
    CornerShape,
    FontSlant,
    FontWeight,
    ImageLayerBorder,
    ImageLayerCorners,
    ImageLayerFrame,
    ImagePlacement,
    SystemFont,
    TextPlacement,
    TextStyle,
    TopCenterTextAnchor,
)
from bricklib_rendering.output import (
    ImageSize,
    PhysicalPadding,
    PhysicalSize,
    PixelRenderOutput,
)
from bricklib_rendering.scene import (
    EdgeStyle,
    Faded,
    NoEdgeShading,
    Normal,
    RelativeEdgeShading,
    RenderStyle,
)
from bricklib_rendering.serialization.schemas.composition import TextPlacementSchema
from bricklib_workspace.project.manual_style import (
    CollageManualBufferPresentation,
    FramedTilesManualBufferPresentation,
    GridManualFramedTileLayout,
    HorizontalManualFramedTileLayout,
    ManualBufferStyle,
    ManualBufferTileHorizontalAlignment,
    ManualBufferTileStyle,
    ManualBufferTileVerticalAlignment,
    ManualBufferViewDefinition,
    ManualBufferViewKind,
    ManualCollageContentFitMode,
    ManualComplexStepOverlayStyle,
    ManualComplexStepStyle,
    ManualCountLabel,
    ManualCountLabelMode,
    ManualEnvironmentOverride,
    ManualFloorEnvironmentOverride,
    ManualRenderStyleSet,
    ManualStyle,
    ManualStyleId,
    ManualSubassemblyRepetitionStyle,
    ManualSubassemblyStyle,
    VerticalManualFramedTileLayout,
)
from bricklib_workspace.serialization.schemas.manual import (
    HorizontalManualFramedTileLayoutSchema,
    ManualStyleSchema,
    VerticalManualFramedTileLayoutSchema,
)


class SerializationSchemaTest(unittest.TestCase):
    def test_text_placement_schema_supports_edge_center_anchors(self) -> None:
        schema = TextPlacementSchema()

        top_center = schema.dump(
            TextPlacement(anchor=TopCenterTextAnchor(), offset_x_px=2, offset_y_px=3)
        )
        center_right = schema.load(
            {"anchor": "center-right", "offset_x_px": -4, "offset_y_px": 5}
        )

        self.assertEqual(top_center["anchor"], "top-center")
        self.assertIsInstance(center_right.anchor, CenterRightTextAnchor)
        self.assertEqual(center_right.offset_x_px, -4)
        self.assertEqual(center_right.offset_y_px, 5)

    def test_framed_tile_layout_schemas_support_two_axis_stretch_alignment(
        self,
    ) -> None:
        horizontal_schema = HorizontalManualFramedTileLayoutSchema()
        vertical_schema = VerticalManualFramedTileLayoutSchema()

        horizontal = HorizontalManualFramedTileLayout(
            spacing_px=6,
            horizontal_alignment=ManualBufferTileHorizontalAlignment.STRETCH,
            vertical_alignment=ManualBufferTileVerticalAlignment.BOTTOM,
        )
        vertical = VerticalManualFramedTileLayout(
            spacing_px=8,
            horizontal_alignment=ManualBufferTileHorizontalAlignment.RIGHT,
            vertical_alignment=ManualBufferTileVerticalAlignment.STRETCH,
        )

        self.assertEqual(
            horizontal_schema.dump(horizontal),
            {
                "type": "horizontal",
                "spacing_px": 6,
                "horizontal_alignment": "stretch",
                "vertical_alignment": "bottom",
            },
        )
        self.assertEqual(
            vertical_schema.dump(vertical),
            {
                "type": "vertical",
                "spacing_px": 8,
                "horizontal_alignment": "right",
                "vertical_alignment": "stretch",
            },
        )
        self.assertEqual(
            horizontal_schema.load(
                {
                    "type": "horizontal",
                    "spacing_px": 6,
                    "horizontal_alignment": "stretch",
                    "vertical_alignment": "bottom",
                }
            ),
            horizontal,
        )
        self.assertEqual(
            vertical_schema.load(
                {
                    "type": "vertical",
                    "spacing_px": 8,
                    "horizontal_alignment": "right",
                    "vertical_alignment": "stretch",
                }
            ),
            vertical,
        )

    def setUp(self) -> None:
        self.material_id = MaterialId("mat-red")
        self.geometry_id = BrickGeometryId("brick-2x4")
        self.primitive_id = ConnectionPrimitiveId("stud")

        one = Formula("1")
        two = Formula("2")
        three = Formula("3")
        vector = RawDistanceVector(one, two, Formula("1 + 2"))
        point = RawPoint(one, two, three)
        self.axis = RawAxis(point, RawDirectionVector(one, two, three))
        self.frame = RawFrame(
            point,
            RawDirectionVector(one, Formula("0"), Formula("0")),
            RawDirectionVector(Formula("0"), Formula("0"), one),
        )

        self.translation = RawTranslationStep(vector)
        self.rotation = RawRotationStep(
            self.axis,
            Formula("90 deg"),
        )
        self.complex_transformation = RawTransformation(
            [RawIdentityStep(), self.translation, self.rotation]
        )

    def test_rgb_color_schema_serializes_colors_as_hex(self) -> None:
        schema = RgbColorSchema()

        self.assertEqual(
            schema.serialize(
                "color",
                {"color": RgbColor(1.0, 0.8, 0.0)},
            ),
            "#FFCC00",
        )
        self.assertEqual(
            schema.deserialize("#336699"),
            RgbColor(0x33 / 255, 0x66 / 255, 0x99 / 255),
        )
        with self.assertRaises(ValidationError):
            schema.deserialize("#33669980")
        with self.assertRaises(ValidationError):
            schema.deserialize({"red": 1, "green": 1, "blue": 1})

    def test_rgba_color_schema_serializes_colors_as_hex(self) -> None:
        schema = RgbaColorSchema()

        self.assertEqual(
            schema.serialize(
                "color",
                {"color": RgbaColor(1.0, 0.8, 0.0, 128 / 255)},
            ),
            "#FFCC0080",
        )
        self.assertEqual(
            schema.deserialize("#33669980"),
            RgbaColor(0x33 / 255, 0x66 / 255, 0x99 / 255, 0x80 / 255),
        )
        with self.assertRaises(ValidationError):
            schema.deserialize("#336699")

    def test_print_layers_without_optics(self):
        schema = MaterialRepresentationSchema()
        base = {"color": "#113355"}
        self.assertNotIn("print_layers", schema.dump(schema.load(base)))
        layers = {
            "enabled": False,
            "direction": "y",
            "strength": 0.7,
            "layer_height_mm": 0.25,
        }
        dump = schema.dump(schema.load({**base, "print_layers": layers}))
        self.assertEqual(dump["print_layers"], layers)
        layers["strength"] = 5.0
        self.assertEqual(
            schema.dump(schema.load({**base, "print_layers": layers}))["print_layers"],
            layers,
        )
        self.assertNotIn("transmission", dump)
        for key, invalid in [
            ("strength", -1),
            ("strength", 5.01),
            ("direction", "w"),
            ("layer_height_mm", 0),
            ("layer_height_mm", 11),
        ]:
            with self.assertRaises(ValidationError):
                schema.load({**base, "print_layers": {key: invalid}})

    def test_material_print_vectors_round_trip_and_reject_invalid_values(self):
        schema = MaterialRepresentationSchema()
        base = {"color": "#113355"}
        for vector in ["x", "y", "z", {"dx": 0.5, "dy": 1, "dz": -1}]:
            source = {**base, "print_layers": {"direction": vector}}
            self.assertEqual(
                schema.dump(schema.load(source))["print_layers"]["direction"], vector
            )
        for vector in [
            {"dx": 0, "dy": 0, "dz": 0},
            {"dx": 1, "dy": 1},
            {"dx": 1, "dy": 0, "dz": float("inf")},
            "custom",
        ]:
            with self.assertRaises(ValidationError):
                schema.load({**base, "print_layers": {"direction": vector}})

    def test_transmission_round_trip_and_ranges(self):
        schema = MaterialRepresentationSchema()
        base = {"color": "#113355", "opacity": 0.6}
        self.assertNotIn("transmission", schema.dump(schema.load(base)))
        optical = {"weight": 0.85, "ior": 1.49, "layer_height_mm": 0.2}
        value = schema.load({**base, "transmission": optical})
        self.assertEqual(value.opacity, 0.6)
        self.assertEqual(schema.dump(value)["transmission"], optical)
        self.assertEqual(value.specular_strength, 0.5)
        self.assertEqual(value.transmission.haze, 0)
        for level in (0, 0.6, 1):
            data = {
                **base,
                "specular_strength": level,
                "transmission": {**optical, "haze": level},
            }
            restored = schema.load(schema.dump(schema.load(data)))
            self.assertEqual(restored.specular_strength, level)
            self.assertEqual(restored.transmission.haze, level)
        for level in (-0.01, 1.01):
            with self.assertRaises(ValidationError):
                schema.load({**base, "specular_strength": level})
            with self.assertRaises(ValidationError):
                schema.load({**base, "transmission": {**optical, "haze": level}})
        for invalid in [
            {},
            {"weight": 1, "layer_height_mm": -1},
            {"weight": -1},
            {"weight": 2},
            {"weight": 1, "ior": 0.9},
            {"weight": 1, "ior": 4},
        ]:
            with self.assertRaises(ValidationError):
                schema.load({**base, "transmission": invalid})

    def test_surface_texture_optional_round_trip_and_ranges(self):
        schema = MaterialRepresentationSchema()
        base = {"color": "#113355"}
        self.assertNotIn("surface_texture", schema.dump(schema.load(base)))
        texture = {
            "enabled": False,
            "scale_mm": 0.2,
            "normal_strength": 0,
            "roughness_variation": 1,
            "color_variation": 0.1,
        }
        value = schema.load({**base, "surface_texture": texture})
        self.assertEqual(schema.dump(value)["surface_texture"], texture)
        self.assertEqual(schema.load(schema.dump(value)), value)
        for key, invalid in [
            ("scale_mm", 0),
            ("color_variation", -0.1),
            ("roughness_variation", 2),
            ("normal_strength", 1.01),
        ]:
            with self.subTest(key=key), self.assertRaises(ValidationError):
                schema.load({**base, "surface_texture": {key: invalid}})

    def test_material_specks_round_trip_and_validate(self):
        schema = MaterialRepresentationSchema()
        base = {"color": "#113355"}
        self.assertEqual(schema.load(base).specks, ())
        self.assertNotIn("specks", schema.dump(schema.load(base)))
        first = {"color": "#ABCDEF", "size": 0.3, "coverage": 0.7}
        second = {"color": "#000000", "size": 0.1, "coverage": 0.3}
        value = schema.load({**base, "specks": [first, second]})
        self.assertEqual(schema.dump(value)["specks"], [first, second])
        self.assertEqual(schema.load(schema.dump(value)), value)
        for invalid in (
            {"color": "oops"},
            {"size": 0},
            {"size": -1},
            {"coverage": -0.1},
            {"coverage": 0.31},
        ):
            with self.subTest(invalid=invalid), self.assertRaises(ValidationError):
                schema.load({**base, "specks": [first, {**second, **invalid}]})

    def test_material_schema_round_trip(self) -> None:
        material = Material(
            id=self.material_id,
            type=MaterialType("pla"),
            vendor_info=MaterialVendorInfo(
                vendor_name="Acme",
                vendor_material_id=None,
                vendor_material_name="Red PLA",
            ),
            representation=MaterialRepresentation(
                RgbColor(1.0, 0.0, 0.0),
                opacity=0.75,
                metallic=0.2,
                roughness=0.9,
            ),
        )
        schema = MaterialSchema()
        dumped = schema.dump(material)

        self.assertEqual(dumped["id"], "mat-red")
        self.assertEqual(dumped["type"], "pla")
        self.assertEqual(dumped["representation"]["color"], "#FF0000")
        self.assertEqual(dumped["representation"]["opacity"], 0.75)
        self.assertEqual(dumped["representation"]["metallic"], 0.2)
        self.assertEqual(dumped["representation"]["roughness"], 0.9)
        self.assertEqual(schema.load(dumped), material)

    def test_material_schema_defaults_and_validates_render_coefficients(self) -> None:
        serialized = {
            "id": "mat-red",
            "type": "pla",
            "vendor_info": {
                "vendor_name": "Acme",
                "vendor_material_id": None,
                "vendor_material_name": "Red PLA",
            },
            "representation": {"color": "#ff0000"},
        }

        self.assertEqual(
            MaterialSchema().load(serialized).representation.opacity,
            1.0,
        )
        self.assertEqual(
            MaterialSchema().load(serialized).representation.metallic,
            0.0,
        )
        self.assertEqual(
            MaterialSchema().load(serialized).representation.roughness,
            0.65,
        )
        serialized["representation"]["opacity"] = 1.1
        with self.assertRaises(ValidationError):
            MaterialSchema().load(serialized)
        serialized["representation"]["opacity"] = 1
        serialized["representation"]["metallic"] = -0.1
        with self.assertRaises(ValidationError):
            MaterialSchema().load(serialized)
        serialized["representation"]["metallic"] = 0
        serialized["representation"]["roughness"] = 1.1
        with self.assertRaises(ValidationError):
            MaterialSchema().load(serialized)

    def test_connection_schemas_round_trip(self) -> None:
        primitive = ConnectionPrimitive(
            self.primitive_id,
            DiscreteRotationSymmetry(rotation_count=4),
        )
        port = ConnectionPort(
            id=ConnectionPortId("stud-port"),
            provided_primitives=[
                ConnectionPort.ConnectionPrimitivePlacement(
                    self.primitive_id,
                    self.frame,
                    Formula("0 deg"),
                )
            ],
            accepted_primitives=[
                ConnectionPort.ConnectionPrimitivePlacement(
                    self.primitive_id,
                    self.frame,
                    Formula("30 deg"),
                )
            ],
            enactments=[
                ConnectionPortEnactment(
                    name=ConnectionEnactmentName("slide-in"),
                    subject_role=ConnectionParticipantRole.PROVIDER,
                    steps=[self.translation],
                )
            ],
        )
        dumped_primitive = ConnectionPrimitiveSchema().dump(primitive)
        dumped_port = ConnectionPortSchema().dump(port)

        self.assertEqual(dumped_primitive["id"], "stud")
        self.assertEqual(dumped_primitive["rotation_symmetry"]["type"], "discrete")
        self.assertEqual(dumped_primitive["rotation_symmetry"]["rotation_count"], 4)
        self.assertEqual(
            dumped_port["provided_primitives"][0]["primitive_id"],
            "stud",
        )
        self.assertEqual(
            dumped_port["provided_primitives"][0]["frame"]["direction"]["dx"],
            "1",
        )
        self.assertEqual(
            dumped_port["provided_primitives"][0]["frame"]["reference_direction"]["dz"],
            "1",
        )
        self.assertEqual(
            dumped_port["enactments"][0]["name"],
            "slide-in",
        )
        self.assertEqual(dumped_port["enactments"][0]["subject_role"], "provider")
        self.assertEqual(
            dumped_port["enactments"][0]["steps"][0]["type"],
            "translation",
        )
        self.assertEqual(
            ConnectionPrimitiveSchema().load(dumped_primitive),
            primitive,
        )
        self.assertEqual(ConnectionPortSchema().load(dumped_port), port)

    def test_continuous_rotation_symmetry_schema_round_trip(self) -> None:
        primitive = ConnectionPrimitive(
            self.primitive_id,
            ContinuousRotationSymmetry(),
        )
        dumped = ConnectionPrimitiveSchema().dump(primitive)

        self.assertEqual(dumped["rotation_symmetry"], {"type": "continuous"})
        self.assertEqual(ConnectionPrimitiveSchema().load(dumped), primitive)

    def test_brick_geometry_schema_round_trip(self) -> None:
        port = ConnectionPort(
            id=ConnectionPortId("stud-port"),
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
                    offset=RawTransformation([self.translation]),
                    connection_port_id=port.id,
                )
            ],
        )
        schema = BrickGeometrySchema()

        dumped = schema.dump(geometry)

        self.assertEqual(dumped["offset"]["steps"][0]["type"], "identity")
        self.assertEqual(
            dumped["connections"][0]["offset"]["steps"][0]["type"],
            "translation",
        )
        self.assertEqual(dumped["id"], "brick-2x4")
        self.assertEqual(dumped["connections"][0]["connection_port_id"], "stud-port")
        self.assertEqual(dumped["connections"][0]["name"], "top")
        self.assertEqual(schema.load(dumped), geometry)
        with self.assertRaisesRegex(ValidationError, "connection name string"):
            schema.load(
                {
                    **dumped,
                    "connections": [
                        {
                            **dumped["connections"][0],
                            "name": {"name": "top"},
                        }
                    ],
                }
            )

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
        dumped_single = schema.dump(single)
        dumped_multi = schema.dump(multi)

        self.assertEqual(dumped_single["id"], "red-brick")
        self.assertEqual(dumped_single["geometry_id"], "brick-2x4")
        self.assertEqual(dumped_single["materialization"]["material_id"], "mat-red")
        self.assertEqual(
            dumped_multi["materialization"]["materialized_parts"][0]["material_id"],
            "mat-red",
        )
        self.assertEqual(schema.load(dumped_single), single)
        self.assertEqual(schema.load(dumped_multi), multi)

    def test_variable_definition_schema_round_trip(self) -> None:
        variable_definition = VariableDefinition(
            id=VariableDefinitionId("height"),
            value=Formula("2 * 3 mm"),
            tags=("dimension",),
        )
        schema = VariableDefinitionSchema()

        dumped = schema.dump(variable_definition)

        self.assertEqual(dumped["id"], "height")
        self.assertEqual(dumped["value"], "2 * 3 mm")
        self.assertEqual(dumped["tags"], ["dimension"])
        self.assertEqual(schema.load(dumped), variable_definition)
        self.assertEqual(
            schema.load({**dumped, "tags": ["dimension_2"]}).tags,
            ("dimension_2",),
        )
        with self.assertRaisesRegex(ValidationError, "Duplicate asset tag"):
            schema.load({**dumped, "tags": ["dimension", "dimension"]})
        with self.assertRaisesRegex(ValidationError, "cannot be empty"):
            schema.load({**dumped, "tags": [""]})
        with self.assertRaisesRegex(
            ValidationError,
            "lowercase letters, numbers, and underscores",
        ):
            schema.load({**dumped, "tags": ["bad-tag"]})

    def test_transform_template_schema_round_trip(self) -> None:
        transform_template = TransformTemplate(
            id=TransformTemplateId("half-up"),
            transformation=RawTransformation([self.translation]),
            tags=("placement",),
        )
        schema = TransformTemplateSchema()

        dumped = schema.dump(transform_template)

        self.assertEqual(dumped["id"], "half-up")
        self.assertEqual(dumped["transformation"]["steps"][0]["type"], "translation")
        self.assertEqual(dumped["tags"], ["placement"])
        self.assertEqual(schema.load(dumped), transform_template)

    def test_camera_preset_schema_round_trip(self) -> None:
        directional = CameraPreset(
            id=CameraPresetId("isometric"),
            camera=DirectionalCameraDefinition(
                direction=RawDirectionVector(
                    Formula("1"),
                    Formula("-1"),
                    Formula("0.8"),
                ),
                up=RawDirectionVector(Formula("0"), Formula("0"), Formula("1")),
            ),
        )
        positional = CameraPreset(
            id=CameraPresetId("close-up"),
            camera=PositionalCameraDefinition(
                position=RawPoint(
                    Formula("40 mm"),
                    Formula("-40 mm"),
                    Formula("30 mm"),
                ),
                target=RawPoint(Formula("0 mm"), Formula("0 mm"), Formula("0 mm")),
                up=RawDirectionVector(Formula("0"), Formula("0"), Formula("1")),
                field_of_view=Formula("45 deg"),
            ),
        )
        schema = CameraPresetSchema()

        dumped_directional = schema.dump(directional)
        dumped_positional = schema.dump(positional)

        self.assertEqual(dumped_directional["camera"]["type"], "directional")
        self.assertEqual(dumped_directional["id"], "isometric")
        self.assertEqual(dumped_positional["camera"]["type"], "positional")
        self.assertEqual(schema.load(dumped_directional), directional)
        self.assertEqual(schema.load(dumped_positional), positional)

    def test_reflection_environment_round_trip_and_ranges(self):
        schema = LightingPresetSchema()
        base = {"id": "studio", "lights": []}
        self.assertNotIn("reflection_environment", schema.dump(schema.load(base)))
        for mode in ("current", "soft-studio", "product-studio", "high-contrast"):
            value = schema.load({**base, "reflection_environment": {"mode": mode}})
            self.assertEqual(value.reflection_environment.orientation, "world")
            self.assertEqual(schema.load(schema.dump(value)), value)
        for key, bad in [
            ("mode", "unknown"),
            ("orientation", "object"),
            ("exposure_ev", 7),
            ("rotation_degrees", -361),
            ("contrast", 1.01),
            ("strip_intensity", -1),
        ]:
            with self.subTest(key=key), self.assertRaises(ValidationError):
                schema.load(
                    {
                        **base,
                        "reflection_environment": {"mode": "product-studio", key: bad},
                    }
                )

    def test_lighting_preset_schema_round_trip(self) -> None:
        lighting_preset = LightingPreset(
            id=LightingPresetId("studio"),
            lights=[
                AmbientLightDefinition(RgbColor(1.0, 1.0, 1.0), intensity=0.4),
                DirectionalLightDefinition(
                    RgbColor(1.0, 0xF2 / 255, 0xE6 / 255),
                    intensity=1.5,
                    direction=RawDirectionVector(
                        Formula("-1"),
                        Formula("-1"),
                        Formula("-2"),
                    ),
                ),
                PointLightDefinition(
                    RgbColor(0.8, 0xE6 / 255, 1.0),
                    intensity=0.8,
                    position=RawPoint(
                        Formula("20 mm"),
                        Formula("0 mm"),
                        Formula("40 mm"),
                    ),
                ),
            ],
        )
        schema = LightingPresetSchema()

        dumped = schema.dump(lighting_preset)

        self.assertEqual(dumped["id"], "studio")
        self.assertEqual(
            [light["type"] for light in dumped["lights"]],
            ["ambient", "directional", "point"],
        )
        self.assertEqual(
            [light["color"] for light in dumped["lights"]],
            ["#FFFFFF", "#FFF2E6", "#CCE6FF"],
        )
        self.assertEqual(schema.load(dumped), lighting_preset)

    def test_scene_preset_schema_round_trip(self) -> None:
        scene_preset = ScenePreset(
            id=ScenePresetId("default"),
            camera_preset_id=CameraPresetId("isometric"),
            lighting_preset_id=LightingPresetId("studio"),
            edge_style=EdgeStyle(
                RelativeEdgeShading(-0.45),
                crease_angle_degrees=35,
                surface_offset_mm=0,
                width_mm=0.15,
            ),
            environment=SceneEnvironmentDefinition(
                shadows=SceneShadowDefinition(enabled=True),
                floor=SceneFloorDefinition(
                    enabled=True,
                    offset_z=self._mm("1"),
                    padding=self._mm("30"),
                ),
            ),
        )
        schema = ScenePresetSchema()

        dumped = schema.dump(scene_preset)

        self.assertEqual(dumped["id"], "default")
        self.assertEqual(dumped["camera_preset_id"], "isometric")
        self.assertEqual(dumped["edge_style"]["shading"]["type"], "relative")
        self.assertTrue(dumped["environment"]["shadows"]["enabled"])
        self.assertTrue(dumped["environment"]["floor"]["enabled"])
        self.assertEqual(dumped["environment"]["floor"]["offset_z"]["value"], "1")
        self.assertNotIn("color", dumped["environment"]["floor"])
        self.assertNotIn("opacity", dumped["environment"]["floor"])
        self.assertEqual(schema.load(dumped), scene_preset)

    def test_manual_style_schema_round_trip(self) -> None:
        manual_style = ManualStyle(
            id=ManualStyleId("manual"),
            subassembly=ManualSubassemblyStyle(
                scene_preset_id=ScenePresetId("default"),
                output=PixelRenderOutput(ImageSize(1200, 900)),
                background=RgbaColor(1.0, 1.0, 1.0),
                environment=ManualEnvironmentOverride(
                    floor=ManualFloorEnvironmentOverride(
                        color=RgbColor(242 / 255, 242 / 255, 242 / 255),
                    )
                ),
            ),
            buffer=ManualBufferStyle(
                view=ManualBufferViewDefinition(
                    kind=ManualBufferViewKind.COUNTED,
                ),
                presentation=FramedTilesManualBufferPresentation(
                    tile=ManualBufferTileStyle(
                        frame=ImageLayerFrame(
                            border=ImageLayerBorder(
                                thickness_px=3,
                                color=RgbaColor(
                                    51 / 255,
                                    76 / 255,
                                    102 / 255,
                                    1.0,
                                ),
                                style=BorderLineStyle.DASHED,
                            ),
                            corners=ImageLayerCorners(
                                shape=CornerShape.ROUNDED,
                                size_px=10,
                            ),
                        ),
                    ),
                    layout=GridManualFramedTileLayout(
                        spacing_px=8,
                        horizontal_alignment=ManualBufferTileHorizontalAlignment.RIGHT,
                        vertical_alignment=ManualBufferTileVerticalAlignment.TOP,
                    ),
                    frame=ImageLayerFrame(
                        corners=ImageLayerCorners(
                            shape=CornerShape.CUT,
                            size_px=6,
                        ),
                    ),
                    count_label=ManualCountLabel(
                        mode=ManualCountLabelMode.ONLY_MULTIPLE,
                        style=TextStyle(
                            color=RgbaColor(26 / 255, 51 / 255, 76 / 255),
                            font_size_px=30,
                            font=SystemFont(
                                family="system-sans",
                                fallbacks=("DejaVu Sans",),
                                weight=FontWeight.BOLD,
                                slant=FontSlant.ROMAN,
                            ),
                        ),
                        placement=TextPlacement(
                            anchor=BottomRightTextAnchor(),
                            offset_x_px=-15,
                            offset_y_px=-11,
                        ),
                    ),
                    collage_content_fit=ManualCollageContentFitMode.FIT_TO_CANVAS,
                ),
            ),
            repetition=ManualSubassemblyRepetitionStyle(),
            complex=ManualComplexStepStyle(
                allow=True,
                repetition_with_subassembly=True,
                buffer=ManualBufferStyle(
                    view=ManualBufferViewDefinition(
                        kind=ManualBufferViewKind.LOOSE,
                    ),
                    presentation=CollageManualBufferPresentation(
                        frame=ImageLayerFrame(
                            border=ImageLayerBorder(
                                thickness_px=4,
                                color=RgbaColor(0.0, 0.0, 0.0, 1.0),
                                style=BorderLineStyle.DASH_DOT_DOT,
                            ),
                            corners=ImageLayerCorners(
                                shape=CornerShape.CUT,
                                size_px=12,
                            ),
                        ),
                    ),
                ),
                repetition=ManualSubassemblyRepetitionStyle(
                    frame=ImageLayerFrame(
                        border=ImageLayerBorder(
                            thickness_px=2,
                            color=RgbaColor(0.0, 0.0, 0.0, 1.0),
                            style=BorderLineStyle.DASHED,
                        ),
                        corners=ImageLayerCorners(
                            shape=CornerShape.ROUNDED,
                            size_px=8,
                        ),
                    ),
                ),
                base_margin_ratio=0.28,
                buffer_overlay=ManualComplexStepOverlayStyle(
                    placement=ImagePlacement(
                        anchor=BottomRightImageAnchor(),
                        offset_x_px=-20,
                        offset_y_px=10,
                    ),
                    scale=0.25,
                    aspect_ratio=1.5,
                ),
            ),
            render_style=ManualRenderStyleSet(
                default=RenderStyle(edge_style=EdgeStyle(NoEdgeShading())),
                new=RenderStyle(Normal()),
                old=RenderStyle(Faded(RgbColor(0.8, 0.8, 0.8), coefficient=0.4)),
            ),
        )
        schema = ManualStyleSchema()

        dumped = schema.dump(manual_style)

        self.assertEqual(dumped["id"], "manual")
        self.assertEqual(dumped["subassembly"]["background"], "#FFFFFFFF")
        self.assertEqual(
            dumped["subassembly"]["environment"]["floor"]["color"],
            "#F2F2F2",
        )
        self.assertNotIn("shadows", dumped["subassembly"]["environment"])
        self.assertNotIn("enabled", dumped["subassembly"]["environment"]["floor"])
        self.assertNotIn("opacity", dumped["subassembly"]["environment"]["floor"])
        self.assertEqual(dumped["buffer"]["view"]["kind"], "counted")
        self.assertEqual(dumped["buffer"]["presentation"]["type"], "framed-tiles")
        self.assertEqual(
            dumped["buffer"]["presentation"]["tile"]["frame"]["border"]["style"],
            "dashed",
        )
        self.assertNotIn("aspect_ratio", dumped["buffer"]["presentation"]["tile"])
        self.assertEqual(
            dumped["buffer"]["presentation"]["layout"],
            {
                "type": "grid",
                "spacing_px": 8,
                "horizontal_alignment": "right",
                "vertical_alignment": "top",
            },
        )
        self.assertEqual(
            dumped["buffer"]["presentation"]["frame"]["corners"]["shape"],
            "cut",
        )
        self.assertEqual(
            dumped["buffer"]["presentation"]["count_label"]["style"]["color"],
            "#1A334CFF",
        )
        self.assertEqual(
            dumped["buffer"]["presentation"]["count_label"]["style"]["font"]["type"],
            "system",
        )
        self.assertEqual(
            dumped["buffer"]["presentation"]["count_label"]["style"]["font"]["weight"],
            "bold",
        )
        self.assertEqual(
            dumped["buffer"]["presentation"]["count_label"]["placement"]["anchor"],
            "bottom-right",
        )
        self.assertEqual(dumped["repetition"]["presentation"], "counted-addition")
        self.assertFalse(dumped["repetition"]["hide_original"])
        self.assertEqual(
            dumped["repetition"]["count_label"]["mode"],
            "only-multiple",
        )
        self.assertEqual(
            dumped["repetition"]["addition_symbol"]["style"]["font_size_px"],
            640,
        )
        self.assertTrue(dumped["complex"]["allow"])
        self.assertTrue(dumped["complex"]["repetition_with_subassembly"])
        self.assertEqual(dumped["complex"]["buffer"]["view"]["kind"], "loose")
        self.assertEqual(
            dumped["complex"]["buffer"]["presentation"]["frame"]["border"]["style"],
            "dash-dot-dot",
        )
        self.assertEqual(
            dumped["complex"]["buffer"]["presentation"]["frame"]["corners"]["shape"],
            "cut",
        )
        self.assertEqual(
            dumped["complex"]["repetition"]["frame"]["border"]["style"],
            "dashed",
        )
        self.assertEqual(
            dumped["complex"]["repetition"]["frame"]["corners"]["shape"],
            "rounded",
        )
        self.assertEqual(dumped["complex"]["base_margin_ratio"], 0.28)
        self.assertEqual(
            dumped["complex"]["buffer_overlay"]["placement"]["anchor"],
            "bottom-right",
        )
        self.assertNotIn("frame", dumped["complex"]["buffer_overlay"])
        self.assertEqual(
            dumped["render_style"]["default"]["edge_style"]["shading"]["type"],
            "no-lines",
        )
        self.assertEqual(
            dumped["render_style"]["old"]["emphasis"]["type"],
            "faded",
        )
        self.assertEqual(
            dumped["render_style"]["old"]["emphasis"]["target_color"],
            "#CCCCCC",
        )
        self.assertEqual(schema.load(dumped), manual_style)
        dumped_without_hide_original = schema.dump(manual_style)
        dumped_without_hide_original["repetition"].pop("hide_original")
        self.assertFalse(
            schema.load(dumped_without_hide_original).repetition.hide_original
        )
        dumped_with_hide_original = schema.dump(manual_style)
        dumped_with_hide_original["repetition"]["hide_original"] = True
        self.assertTrue(schema.load(dumped_with_hide_original).repetition.hide_original)
        invalid = schema.dump(manual_style)
        invalid["emphasis"] = invalid.pop("render_style")
        with self.assertRaises(ValidationError):
            schema.load(invalid)

        for removed_mode in ("none", "all", "only_multiple"):
            invalid = schema.dump(manual_style)
            invalid["buffer"]["presentation"]["count_label"]["mode"] = removed_mode
            with self.assertRaises(ValidationError):
                schema.load(invalid)

        invalid = schema.dump(manual_style)
        invalid["subassembly"]["environment"]["floor"]["opacity"] = 0.5
        with self.assertRaises(ValidationError):
            schema.load(invalid)

    def test_physical_size_and_padding_schema_use_evaluated_distances(self) -> None:
        size = PhysicalSize(self._mm("50.8"), self._mm("25.4"))
        padding = PhysicalPadding(
            self._mm("1"),
            self._mm("2"),
            self._mm("3"),
            self._mm("4"),
        )

        self.assertEqual(
            PhysicalSizeSchema().load(PhysicalSizeSchema().dump(size)),
            size,
        )
        self.assertEqual(
            PhysicalPaddingSchema().load(PhysicalPaddingSchema().dump(padding)),
            padding,
        )

    def test_formula_field_rejects_non_formula_value(self) -> None:
        with self.assertRaises(ValidationError):
            FormulaField().serialize(
                "value",
                VariableDefinition(
                    id=VariableDefinitionId("height"),
                    value=EvaluatedNumber(decimal.Decimal("2"), Unit.MILLIMETERS),
                ),
            )

    def _mm(self, value: str) -> Distance:
        return Distance(decimal.Decimal(value), DistanceUnit.MILLIMETERS)
