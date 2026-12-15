// Run from the repository root to regenerate the reference directly from Studio's sprite.
import { readFileSync, writeFileSync } from "node:fs";

const sprite = readFileSync(new URL("../src/icons.svg", import.meta.url), "utf8");
const symbols = [...sprite.matchAll(/<symbol id="icon-([^"]+)"[\s\S]*?<\/symbol>/g)];
const rows = Math.ceil(symbols.length / 3);
const svg = [
  `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1050 ${rows * 42 + 24}">`,
  "<title>Bricklib Studio icon names</title>",
  '<rect width="100%" height="100%" fill="#f5f6f8"/>',
  "<defs>", ...symbols.map(([definition]) => definition), "</defs>",
];
for (const [i, [, name]] of symbols.entries()) {
  const x = 20 + Math.floor(i / rows) * 350;
  const y = 20 + (i % rows) * 42;
  svg.push(`<use href="#icon-${name}" x="${x}" y="${y}" width="24" height="24" color="#166579" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/>`,
    `<text x="${x + 38}" y="${y + 17}" font-family="monospace" font-size="15" fill="#1e252d">${name}</text>`);
}
writeFileSync("docs/internal/architecture/studio/icons.svg", [...svg, "</svg>", ""].join("\n"));
