
function assetOwnerLabel(asset) {
  if (asset.owner_type === "project") {
    return asset.project_id || asset.owner_id || "project";
  }
  return asset.library_id || asset.owner_id || "library";
}

export { assetOwnerLabel };
