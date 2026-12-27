// Runs retain insertion order while the editor aggregates by full asset identity.
export function key(ref) {
  return JSON.stringify([ref.owner.id, ref.kind, ref.id]);
}

export function inventory(runs) {
  const rows = new Map();
  for (const { asset_ref, count } of runs) {
    const id = key(asset_ref);
    if (!rows.has(id)) rows.set(id, { asset_ref, count: 0 });
    rows.get(id).count += count;
  }
  return [...rows.values()];
}

export function changeCount(runs, ref, delta) {
  const next = runs.map((row) => ({ ...row }));
  const id = key(ref);
  if (delta > 0) {
    if (next.length && key(next.at(-1).asset_ref) === id) next.at(-1).count += delta;
    else next.push({ asset_ref: ref, count: delta });
  }
  for (let i = next.length - 1; i >= 0 && delta < 0; --i) {
    if (key(next[i].asset_ref) !== id) continue;
    const remove = Math.min(next[i].count, -delta);
    next[i].count -= remove;
    delta += remove;
  }
  return next.filter((row) => row.count);
}

export function validStash(s) {
  const text = (v) => typeof v === "string" && v.trim().length > 0;
  return (
    text(s?.id) &&
    text(s.name) &&
    ["brick-geometry", "materialized-brick"].includes(s.kind) &&
    ["linear", "square"].includes(s.placement) &&
    Number.isFinite(s.spacing) &&
    s.spacing >= 0 &&
    Array.isArray(s.bricks) &&
    s.bricks.every(
      ({ asset_ref: ref, count }) =>
        ref?.kind === s.kind &&
        ref.owner?.type === "library" &&
        text(ref.owner.id) &&
        text(ref.id) &&
        Number.isSafeInteger(count) &&
        count > 0,
    ) &&
    Number.isSafeInteger(s.bricks.reduce((total, row) => total + row.count, 0))
  );
}

// Move all copies together while preserving the order of every other brick.
export function moveRow(runs, row, before) {
  const others = runs.filter((r) => key(r.asset_ref) !== key(row.asset_ref));
  const index = before
    ? others.findIndex((r) => key(r.asset_ref) === key(before.asset_ref))
    : others.length;
  others.splice(index, 0, row);
  return others;
}
