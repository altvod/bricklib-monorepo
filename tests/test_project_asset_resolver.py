import unittest
from pathlib import Path

from bricklib_assets.asset_library.brick_geometry import BrickGeometry
from bricklib_assets.asset_library.geometry.transformation import (
    RawIdentityStep,
    RawTransformation,
)
from bricklib_assets.asset_library.materialization import SingleMaterial
from bricklib_assets.asset_library.materialized_brick import MaterializedBrick
from bricklib_assets.asset_library.model import AssetLibrary
from bricklib_core.ids.assembly import BrickInstanceId
from bricklib_core.ids.asset_library import (
    BrickGeometryId,
    MaterialId,
    MaterializedBrickId,
)
from bricklib_core.ids.project import (
    AssetLibraryReferenceId,
    BrickAlias,
    BrickSetId,
    ProjectId,
)
from bricklib_core.models.asset_reference import ResolvedMaterializedBrickReference
from bricklib_core.models.reference import FileModelReference
from bricklib_manuals.dsl.ast import (
    IdReferenceExpression,
    LocalAliasReferenceExpression,
    SetAliasReferenceExpression,
)
from bricklib_workspace.converters.asset_library_to_assembly import (
    ProjectBrickInstantiator,
)
from bricklib_workspace.manual.interpreter.brick_references import (
    ManualBrickReferenceError,
    ManualBrickReferenceMode,
    ManualBrickReferenceResolver,
    ManualSetBrickReferences,
)
from bricklib_workspace.project.asset_resolver import (
    AmbiguousMaterializedBrickReferenceError,
    ProjectAssetResolver,
)
from bricklib_workspace.project.model.project import (
    AssetLibraryReference,
    BrickSet,
    Project,
    ProjectAssetLibrary,
)


class ProjectAssetResolverTest(unittest.TestCase):
    def test_resolves_unqualified_unique_and_qualified_references(self) -> None:
        registry = _project_registry(
            _project_library(
                library_id="first",
                materialized_brick_id="shared",
                filename="first-shared.3mf",
            ),
            _project_library(
                library_id="second",
                materialized_brick_id="unique",
                filename="second-unique.3mf",
            ),
        )
        resolver = ProjectAssetResolver(registry)

        self.assertEqual(
            resolver.resolve_materialized_brick("unique"),
            ResolvedMaterializedBrickReference(
                AssetLibraryReferenceId("second"),
                MaterializedBrickId("unique"),
            ),
        )
        self.assertEqual(
            resolver.resolve_materialized_brick("first.shared"),
            ResolvedMaterializedBrickReference(
                AssetLibraryReferenceId("first"),
                MaterializedBrickId("shared"),
            ),
        )

    def test_rejects_ambiguous_unqualified_references(self) -> None:
        registry = _project_registry(
            _project_library(
                library_id="first",
                materialized_brick_id="shared",
                filename="first-shared.3mf",
            ),
            _project_library(
                library_id="second",
                materialized_brick_id="shared",
                filename="second-shared.3mf",
            ),
        )

        with self.assertRaises(AmbiguousMaterializedBrickReferenceError):
            ProjectAssetResolver(registry).resolve_materialized_brick("shared")

    def test_project_instantiator_preserves_library_identity(self) -> None:
        registry = _project_registry(
            _project_library(
                library_id="first",
                materialized_brick_id="shared",
                filename="first-shared.3mf",
            ),
            _project_library(
                library_id="second",
                materialized_brick_id="shared",
                filename="second-shared.3mf",
            ),
        )
        instantiator = ProjectBrickInstantiator(registry)

        first = instantiator.instantiate(
            "first.shared",
            BrickInstanceId("first-instance"),
        )
        second = instantiator.instantiate(
            "second.shared",
            BrickInstanceId("second-instance"),
        )

        self.assertEqual(first.spec.model, FileModelReference("first-shared.3mf"))
        self.assertEqual(second.spec.model, FileModelReference("second-shared.3mf"))
        self.assertEqual(
            instantiator.get_source(BrickInstanceId("first-instance")),
            ResolvedMaterializedBrickReference(
                AssetLibraryReferenceId("first"),
                MaterializedBrickId("shared"),
            ),
        )
        self.assertEqual(instantiator.count_instances_of("first.shared"), 1)
        self.assertEqual(instantiator.count_instances_of("second.shared"), 1)


class BrickSetModelTest(unittest.TestCase):
    def test_rejects_duplicate_set_aliases(self) -> None:
        with self.assertRaises(ValueError):
            BrickSet(
                id=BrickSetId("set"),
                root_path=Path("sets/set"),
                slug="set",
                bricks=(
                    BrickSet.Brick(BrickAlias("block"), "first.shared", count=1),
                    BrickSet.Brick(BrickAlias("block"), "second.shared", count=1),
                ),
            )

    def test_rejects_invalid_set_metadata(self) -> None:
        with self.assertRaises(ValueError):
            BrickSet(
                id=BrickSetId("set"),
                root_path=Path("sets/set"),
                slug="",
                bricks=(),
            )

        with self.assertRaises(ValueError):
            BrickSet.Brick(
                alias=BrickAlias("block"),
                materialized_brick_id="first.shared",
                count=0,
            )

    def test_rejects_duplicate_project_set_ids_slugs_and_library_ids(self) -> None:
        first = _project_library(
            library_id="library",
            materialized_brick_id="first",
            filename="first.3mf",
        )
        second = _project_library(
            library_id="library",
            materialized_brick_id="second",
            filename="second.3mf",
        )

        with self.assertRaises(ValueError):
            _project_registry(first, second)

        with self.assertRaises(ValueError):
            Project(
                id=ProjectId("project"),
                asset_library=_empty_asset_library(),
                library_references=(),
                asset_libraries=(),
                sets=(
                    BrickSet(
                        id=BrickSetId("set"),
                        root_path=Path("sets/first"),
                        slug="first",
                        bricks=(),
                    ),
                    BrickSet(
                        id=BrickSetId("set"),
                        root_path=Path("sets/second"),
                        slug="second",
                        bricks=(),
                    ),
                ),
            )

        with self.assertRaises(ValueError):
            Project(
                id=ProjectId("project"),
                asset_library=_empty_asset_library(),
                library_references=(),
                asset_libraries=(),
                sets=(
                    BrickSet(
                        id=BrickSetId("first"),
                        root_path=Path("sets/first"),
                        slug="duplicate",
                        bricks=(),
                    ),
                    BrickSet(
                        id=BrickSetId("second"),
                        root_path=Path("sets/second"),
                        slug="duplicate",
                        bricks=(),
                    ),
                ),
            )


class ManualBrickReferenceResolverTest(unittest.TestCase):
    def test_resolves_global_set_local_and_set_qualified_references(self) -> None:
        registry = _project_registry(
            _project_library(
                library_id="first",
                materialized_brick_id="shared",
                filename="first-shared.3mf",
            ),
            _project_library(
                library_id="second",
                materialized_brick_id="shared",
                filename="second-shared.3mf",
            ),
            _project_library(
                library_id="third",
                materialized_brick_id="unique",
                filename="third-unique.3mf",
            ),
        )
        resolver = ManualBrickReferenceResolver(
            asset_resolver=ProjectAssetResolver(registry),
            mode=ManualBrickReferenceMode.MIXED,
            current_set_id="set-a",
            sets={
                "set-a": ManualSetBrickReferences(
                    set_id="set-a",
                    aliases={"block": "first.shared"},
                ),
                "set-b": ManualSetBrickReferences(
                    set_id="set-b",
                    aliases={"block": "second.shared"},
                ),
            },
        )

        self.assertEqual(
            resolver.resolve(LocalAliasReferenceExpression("block")),
            ResolvedMaterializedBrickReference(
                AssetLibraryReferenceId("first"),
                MaterializedBrickId("shared"),
            ),
        )
        self.assertEqual(
            resolver.resolve(SetAliasReferenceExpression("set-b", "block")),
            ResolvedMaterializedBrickReference(
                AssetLibraryReferenceId("second"),
                MaterializedBrickId("shared"),
            ),
        )
        self.assertEqual(
            resolver.resolve(IdReferenceExpression("unique")),
            ResolvedMaterializedBrickReference(
                AssetLibraryReferenceId("third"),
                MaterializedBrickId("unique"),
            ),
        )

    def test_reference_modes_reject_disallowed_reference_forms(self) -> None:
        global_resolver = ManualBrickReferenceResolver(
            mode=ManualBrickReferenceMode.GLOBAL,
            sets={
                "set-a": ManualSetBrickReferences(
                    set_id="set-a",
                    aliases={"block": "block"},
                )
            },
        )
        set_resolver = ManualBrickReferenceResolver(
            mode=ManualBrickReferenceMode.SET,
            current_set_id="set-a",
            sets={
                "set-a": ManualSetBrickReferences(
                    set_id="set-a",
                    aliases={"block": "block"},
                )
            },
        )

        with self.assertRaises(ManualBrickReferenceError):
            global_resolver.resolve(LocalAliasReferenceExpression("block"))
        with self.assertRaises(ManualBrickReferenceError):
            set_resolver.resolve(IdReferenceExpression("block"))
        with self.assertRaises(ManualBrickReferenceError):
            set_resolver.resolve(SetAliasReferenceExpression("set-a", "block"))


def _project_registry(*libraries: ProjectAssetLibrary) -> Project:
    asset_library = AssetLibrary(
        connection_primitives=(),
        connection_ports=(),
        brick_geometries=tuple(
            geometry
            for library in libraries
            for geometry in library.library.brick_geometries
        ),
        materials=(),
        materialized_bricks=tuple(
            brick
            for library in libraries
            for brick in library.library.materialized_bricks
        ),
        camera_presets=(),
        lighting_presets=(),
        variable_definitions=(),
    )
    return Project(
        id=ProjectId("project"),
        asset_library=asset_library,
        library_references=tuple(library.reference for library in libraries),
        asset_libraries=tuple(libraries),
    )


def _empty_asset_library() -> AssetLibrary:
    return AssetLibrary(
        connection_primitives=(),
        connection_ports=(),
        brick_geometries=(),
        materials=(),
        materialized_bricks=(),
        camera_presets=(),
        lighting_presets=(),
        variable_definitions=(),
    )


def _project_library(
    *,
    library_id: str,
    materialized_brick_id: str,
    filename: str,
) -> ProjectAssetLibrary:
    geometry_id = BrickGeometryId(f"{library_id}-geometry")
    materialized_id = MaterializedBrickId(materialized_brick_id)
    return ProjectAssetLibrary(
        reference=AssetLibraryReference(
            id=AssetLibraryReferenceId(library_id),
            path=Path(library_id),
        ),
        library=AssetLibrary(
            connection_primitives=(),
            connection_ports=(),
            brick_geometries=(
                BrickGeometry(
                    id=geometry_id,
                    filename=filename,
                    offset=RawTransformation((RawIdentityStep(),)),
                    connections=(),
                ),
            ),
            materials=(),
            materialized_bricks=(
                MaterializedBrick(
                    id=materialized_id,
                    geometry_id=geometry_id,
                    materialization=SingleMaterial(MaterialId("material")),
                ),
            ),
            camera_presets=(),
            lighting_presets=(),
            variable_definitions=(),
        ),
    )
