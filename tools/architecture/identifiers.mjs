// Syntax-aware check for literal references in Studio production sources.
import { createRequire } from "node:module";
import { readFileSync, readdirSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";

const studio = new URL("../../src/typescript/apps/studio/", import.meta.url);
const ts = createRequire(new URL("package.json", studio))("typescript");
const root = fileURLToPath(new URL("src/", studio));
const reference = /^(?:(?:asset|manual|composition|project|set|document|library|video|material|geometry|scene|camera|lighting|style|profile|preset)(?:Id|_id)|\w+(?:PresetId|StyleId|ProfileId|MaterialId|GeometryId|BrickId|PortId|FormatId|_preset_id|_style_id|_profile_id|_brick_id|_port_id))$/;
const comparisons = new Set([ts.SyntaxKind.EqualsToken, ts.SyntaxKind.EqualsEqualsToken,
  ts.SyntaxKind.EqualsEqualsEqualsToken, ts.SyntaxKind.ExclamationEqualsToken,
  ts.SyntaxKind.ExclamationEqualsEqualsToken]);

export function violations(path, source) {
  const file = ts.createSourceFile(path, source, ts.ScriptTarget.Latest, true);
  const errors = [];
  function check(name, value) {
    if (!name || !value || !reference.test(name.name?.text ?? name.text)) return;
    const derived = ts.isTemplateExpression(value) &&
      (value.head.text || value.templateSpans.some(span => !["", "."].includes(span.literal.text)));
    if ((ts.isStringLiteralLike(value) && value.text) || derived ||
        (ts.isBinaryExpression(value) && value.operatorToken.kind === ts.SyntaxKind.PlusToken &&
          (ts.isStringLiteralLike(value.left) || ts.isStringLiteralLike(value.right)))) {
      errors.push(path + ":" + (file.getLineAndCharacterOfPosition(value.getStart()).line + 1) +
        " use an explicit configured reference for " + name.getText());
    }
    if (ts.isBinaryExpression(value) && [ts.SyntaxKind.BarBarToken, ts.SyntaxKind.QuestionQuestionToken].includes(value.operatorToken.kind))
      check(name, value.right);
    if (ts.isConditionalExpression(value)) {
      check(name, value.whenTrue);
      check(name, value.whenFalse);
    }
  }
  function visit(node) {
    if (ts.isPropertyAssignment(node) || ts.isVariableDeclaration(node) || ts.isParameter(node))
      check(node.name, node.initializer);
    if (ts.isBinaryExpression(node) && comparisons.has(node.operatorToken.kind)) {
      check(node.left, node.right);
      check(node.right, node.left);
    }
    if (ts.isCallExpression(node) && ts.isPropertyAccessExpression(node.expression) &&
        ["startsWith", "endsWith"].includes(node.expression.name.text))
      check(node.expression.expression, node.arguments[0]);
    if (ts.isCallExpression(node) && ["assetReferenceDetail", "findKnownAssetByTypeAndId"].includes(node.expression.getText()))
      check({text:"asset_id", getText:() => "asset ID"}, node.arguments[node.expression.getText() === "assetReferenceDetail" ? 2 : 1]);
    ts.forEachChild(node, visit);
  }
  visit(file);
  return errors;
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  for (const name of readdirSync(root, {recursive:true})) {
    if (!/\.[jt]s$/.test(name)) continue;
    for (const message of violations(name, readFileSync(join(root, name), "utf8"))) {
      console.error(message);
      process.exitCode = 1;
    }
  }
}
