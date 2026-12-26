"""Read-only manual usage for a set draft. Build combinations live in Studio."""

from dataclasses import replace

from bricklib_application.app import BricklibApplication
from bricklib_application.manual_editor.runtime import Cursor
from bricklib_core.ids.project import BrickSetId
from bricklib_manuals.dsl.metadata import extract_manual_id_from_source
from bricklib_workspace.project.asset_resolver import ProjectAssetResolver
from bricklib_workspace.project.project_schema import BrickSetBrickSchema


def set_usage(
    app: BricklibApplication, set_id: str, bricks: list, manuals: dict
) -> dict:
    """Resolve rows in draft order and evaluate only requested local manuals."""
    saved = app._get_set(BrickSetId(set_id))
    definitions = {manual.id.value: manual for manual in saved.manuals}
    if not manuals.keys() <= definitions.keys():
        raise ValueError("Selected manual does not belong to this set")
    draft = replace(saved, bricks=BrickSetBrickSchema(many=True).load(bricks))
    project = replace(
        app.registry,
        sets=tuple(draft if item is saved else item for item in app.registry.sets),
    )
    resolver = ProjectAssetResolver(project)
    keys = [
        resolver.resolve_materialized_brick(row.materialized_brick_id).qualified_name
        for row in draft.bricks
    ]
    preview = BricklibApplication(app.project_dir, project)
    usage = {}
    errors = {}
    for name, source in manuals.items():
        try:
            if source is None:
                source = app._resolve_project_file(definitions[name].path).read_text()
            if (
                not isinstance(source, str)
                or extract_manual_id_from_source(source).value != name
            ):
                raise ValueError("Manual draft must retain its ID")
            cursor = Cursor(preview, {"updated_content": source}, set_id)
            usage[name] = dict(cursor.used)
        except Exception as exc:
            errors[name] = str(exc) or "Cannot evaluate this manual"
    return dict(manual_ids=list(definitions), keys=keys, usage=usage, errors=errors)
