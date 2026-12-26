// Groups share stock. Builds within a group need separate copies of every part.
export function calculateCounts(bricks, keys, groups, usage, exact) {
  const pools = new Map();
  bricks.forEach((brick, i) => {
    const key = keys[i];
    if (!pools.has(key)) pools.set(key, []);
    pools.get(key).push(i);
  });
  const counts = bricks.map(brick => Number(brick.count));
  const rows = [];
  for (const [key, indices] of pools) {
    const current = indices.reduce((sum, i) => sum + counts[i], 0);
    const quantities = groups.map(group => {
      let total = 0;
      for (const [id, builds] of group) {
        total += builds * (usage.get(id)[key] ?? 0);
      }
      return total;
    });
    const required = Math.max(0, ...quantities);
    const next = exact ? required : Math.max(current, required);
    if (![current, required, next].every(Number.isSafeInteger)) {
      throw new Error("Quantity too large. Reduce the number of builds.");
    }
    const change = next - current;
    // Keep existing splits where possible. The first alias is the manual picker's default.
    if (change > 0) counts[indices[0]] += change;
    let remove = -change;
    for (let j = indices.length - 1; remove > 0; j--) {
      const i = indices[j];
      const reduction = Math.min(remove, counts[i]);
      counts[i] -= reduction;
      remove -= reduction;
    }
    rows.push({ key, indices, current, quantities, required, next, change });
  }
  return { rows, counts };
}
