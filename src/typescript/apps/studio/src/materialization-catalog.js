// Saved relationships use the referenced library, which may differ from the brick's.
export function geometryRef(item) {
  const preview = item?.preview;
  if (!preview?.geometry_library_id || !preview.brick_geometry_id) return null;
  return {
    owner: { type: "library", id: preview.geometry_library_id },
    kind: "brick-geometry",
    id: preview.brick_geometry_id,
  };
}

export function singleMaterialRef(item) {
  return item.preview?.materialization_type === "single"
    ? item.preview.assignments[0]?.material_ref
    : null;
}

export function materializationCatalog(items, key) {
  const byGeometry = new Map(),
    byBrick = new Map(),
    pairs = new Map();
  for (const item of items) {
    if (item.asset_type !== "materialized-brick") continue;
    const geometry = geometryRef(item);
    if (!geometry) continue;
    const id = key(geometry);
    byBrick.set(key(item.asset_ref), geometry);
    if (!byGeometry.has(id)) byGeometry.set(id, []);
    byGeometry.get(id).push(item);
    const material = singleMaterialRef(item);
    if (!material) continue;
    if (!pairs.has(id)) pairs.set(id, new Map());
    const matches = pairs.get(id);
    if (!matches.has(key(material))) matches.set(key(material), []);
    matches.get(key(material)).push(item.asset_ref);
  }
  return {
    related: (ref) => byGeometry.get(key(ref)) || [],
    geometry: (ref) => byBrick.get(key(ref)),
    matches: (geometry, material) => pairs.get(key(geometry))?.get(key(material)) || [],
  };
}
