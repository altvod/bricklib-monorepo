// Small, magnified color samples. Keep the pattern fixed while editing colors.
const textures = new Map();

function paintSample(base, layers, size, pixels) {
  const canvas = document.createElement("canvas");
  canvas.width = canvas.height = pixels;
  const ctx = canvas.getContext("2d");
  ctx.scale(pixels / size, pixels / size);
  ctx.fillStyle = base;
  ctx.fillRect(0, 0, size, size);

  let seed = 42;
  function random() {
    seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0;
    return seed / 4294967296;
  }

  // Later colors cover earlier ones. Compensate for that and for overlap
  // between randomly placed circles of the same color.
  let remaining = 1;
  const fractions = [];
  for (let i = layers.length - 1; i >= 0; i--) {
    fractions[i] = remaining > 0 ? Math.min(1, layers[i].coverage / remaining) : 1;
    remaining -= layers[i].coverage;
  }
  layers.forEach(({color, size: diameter}, i) => {
    ctx.fillStyle = color;
    if (fractions[i] >= 0.999) {
      ctx.fillRect(0, 0, size, size);
      return;
    }
    // Eight CSS pixels per mm, with readable dots even on a 14px chip.
    const radius = Math.max(0.75, Math.min(size / 8, diameter * 4));
    const area = Math.PI * radius ** 2 / size ** 2;
    const count = Math.max(1, Math.round(Math.log1p(-fractions[i]) / Math.log1p(-area)));
    ctx.beginPath();
    for (let j = 0; j < count; j++) {
      const x = random() * size;
      const y = random() * size;
      // Wrap circles crossing the sample boundary to preserve edge coverage.
      const dx = x < radius ? size : x > size - radius ? -size : 0;
      const dy = y < radius ? size : y > size - radius ? -size : 0;
      function dot(cx, cy) {
        ctx.moveTo(cx + radius, cy);
        ctx.arc(cx, cy, radius, 0, 2 * Math.PI);
      }
      dot(x, y);
      if (dx) dot(x + dx, y);
      if (dy) dot(x, y + dy);
      if (dx && dy) dot(x + dx, y + dy);
    }
    ctx.fill();
  });
  return canvas.toDataURL();
}

export function applySpeckTexture(fill, base, opacity, specks, size) {
  const layers = specks?.filter(item => item.coverage > 0 && item.size > 0);
  if (!layers?.length) return;
  const pixels = Math.ceil(size * window.devicePixelRatio);
  const key = JSON.stringify([base, layers, size, pixels]);
  if (!textures.has(key)) {
    if (textures.size >= 256) textures.delete(textures.keys().next().value);
    textures.set(key, paintSample(base, layers, size, pixels));
  }
  fill.style.backgroundImage = `url("${textures.get(key)}")`;
  fill.style.backgroundSize = "100% 100%";
  fill.style.opacity = String(Number.isFinite(opacity) ? opacity : 1);
}
