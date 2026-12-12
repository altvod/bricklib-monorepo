import unittest

from bricklib_assets.asset_library.materialization import MultiMaterial, SingleMaterial
from bricklib_assets.converters.asset_library_to_rendering import (
    convert_materialization,
)
from bricklib_core.ids.asset_library import MaterialId
from bricklib_rendering.materialization import MultiRenderMaterial, SingleRenderMaterial


class AssetLibraryToRenderingConverterTest(unittest.TestCase):
    def test_convert_single_materialization(self) -> None:
        material_id = MaterialId("red")

        self.assertEqual(
            convert_materialization(SingleMaterial(material_id)),
            SingleRenderMaterial(material_id),
        )

    def test_convert_multi_materialization(self) -> None:
        first_id = MaterialId("first")
        second_id = MaterialId("second")

        self.assertEqual(
            convert_materialization(
                MultiMaterial(
                    [
                        MultiMaterial.MaterializedPart("first-part", first_id),
                        MultiMaterial.MaterializedPart("second-part", second_id),
                    ]
                )
            ),
            MultiRenderMaterial(
                (
                    MultiRenderMaterial.MaterializedPart("first-part", first_id),
                    MultiRenderMaterial.MaterializedPart("second-part", second_id),
                )
            ),
        )
