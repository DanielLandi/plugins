// Finds text in a video's scene code that a viewer would see but that has no translation. Started by
// `explainer-videos strings check`; writes a JSON array of {file, line, text, why}.
//
//   node tools/strings-check.mjs <video folder> --langs en,pt-BR
//
// Translated text is wrapped: t({en: 'distance', 'pt-BR': 'distância'}), tr('distance', 'distância'), or same('m/s')
// for text meant to stay as it is. The code is parsed, not rendered. Reported:
//   - plain words between JSX tags                    <Say ...>distance</Say>
//   - a string literal used as a JSX child            {'the ball lands'}
//   - a string under a name that means text           label: 'mass', title="Rolling downhill", caption: ...
//   - elsewhere, a string literal of two or more words
//   - words in \text{...} inside a KaTeX formula
//   - t({...}) or byLang({...}) missing one of the video's languages; tr(...) in a video of three or more
// Skipped: strings inside t, tr, same or byLang, cue phrases (cue, cueEnd, c, ce), file names, colours, fonts, CSS and
// SVG values, and any line carrying the comment  // i18n-ok  (for a false alarm).
import fs from 'node:fs';
import path from 'node:path';
import { createRequire } from 'node:module';

const require = createRequire(import.meta.url); // CommonJS lookup: the engine's node_modules, then NODE_PATH
const ts = require('typescript');

const argv = process.argv.slice(2);
const langsAt = argv.indexOf('--langs');
const LANGS = langsAt >= 0 ? argv[langsAt + 1].split(',').filter(Boolean) : [];
const ROOT = argv.find((a, i) => !a.startsWith('--') && (langsAt < 0 || i !== langsAt + 1));
if (!ROOT || !fs.existsSync(ROOT)) {
  console.error(`usage: node tools/strings-check.mjs <video folder> --langs en,pt-BR (got ${ROOT})`);
  process.exit(2);
}
const SKIP_DIRS = new Set(['node_modules', 'blender', 'notes', 'holds']);

const filesOf = (dir) => fs.readdirSync(dir, { withFileTypes: true }).sort((a, b) => a.name.localeCompare(b.name)).flatMap((e) => {
  if (e.name.startsWith('.')) return [];
  const p = path.join(dir, e.name);
  if (e.isDirectory()) return SKIP_DIRS.has(e.name) ? [] : filesOf(p);
  return /\.tsx?$/.test(e.name) && !e.name.endsWith('.d.ts') ? [p] : [];
});

// Functions whose string arguments never reach the screen unchanged.
const SAFE_CALLS = new Set(['t', 'tr', 'same', 'byLang', 'num', 'cue', 'cueEnd', 'c', 'ce', 'cuesFor', 'para', 'sceneT', 'sceneDur', 'img', 'hasClip', 'clipFrames', 'clipName', 'rateToLast', 'staticFile', 'require', 'Error', 'log', 'warn', 'error', 'getElementById', 'querySelector', 'replace', 'split', 'join', 'startsWith', 'endsWith', 'includes', 'indexOf', 'padStart', 'padEnd', 'match', 'test', 'toFixed', 'createElement', 'url', 'defineTheme']);
// Functions taking a {languageCode: value} object.
const LANG_CALLS = new Set(['t', 'byLang']);
// Property and prop names that hold visible text.
const TEXT_KEYS = new Set(['label', 'labels', 'sub', 'text', 'texts', 'title', 'titles', 'part', 'caption', 'captions', 'word', 'words', 'name', 'names', 'head', 'heading', 'note', 'notes', 'unit', 'credit', 'line', 'lines', 'quote', 'says', 'tag', 'hint', 'body', 'children', 'tex', 'legend', 'what', 'who', 'when', 'where', 'verb', 'noun', 'message', 'msg', 'tip', 'desc', 'description', 'place', 'year', 'left', 'right', 'top', 'bottom', 'a', 'b', 'q', 'w', 'answer', 'question', 'kicker']);
// Function names whose string argument is drawn on screen.
const TEXT_CALLS = new Set(['label', 'text', 'txt', 'caption', 'title', 'word', 'line', 'say']);
// Prop and style names whose strings are settings rather than visible text.
const VALUE_KEYS = new Set(['key', 'id', 'd', 'points', 'transform', 'fill', 'stroke', 'strokeLinecap', 'strokeLinejoin', 'strokeDasharray', 'clipPath', 'filter', 'mask', 'href', 'xlinkHref', 'src', 'image', 'fontFamily', 'fontStyle', 'fontWeight', 'textAnchor', 'anchor', 'dominantBaseline', 'alignmentBaseline', 'viewBox', 'preserveAspectRatio', 'className', 'layout', 'color', 'colour', 'dash', 'gradientUnits', 'gradientTransform', 'spreadMethod', 'offset', 'stopColor', 'type', 'values', 'mode', 'in', 'in2', 'result', 'operator', 'clipRule', 'fillRule', 'style', 'xmlns', 'position', 'background', 'foreground', 'accent', 'dim', 'panel', 'font', 'mono', 'serif', 'backgroundImage', 'border', 'borderLeft', 'borderRight', 'borderTop', 'borderBottom', 'borderRadius', 'display', 'textAlign', 'whiteSpace', 'overflow', 'textTransform', 'flexDirection', 'alignItems', 'justifyContent', 'objectFit', 'fit', 'mixBlendMode', 'transformOrigin', 'pointerEvents', 'boxShadow', 'padding', 'margin', 'easing', 'extrapolateLeft', 'extrapolateRight', 'col', 'kind', 'side', 'dir', 'align', 'shape', 'variant', 'clip', 'img', 'file', 'path', 'weight', 'cursor', 'visibility', 'direction', 'writingMode', 'markerEnd', 'markerStart', 'patternUnits', 'maskUnits', 'colorInterpolationFilters', 'stdDeviation', 'baseFrequency', 'attributeName', 'repeatCount', 'dur', 'calcMode', 'letterSpacing', 'lineHeight', 'width', 'height', 'method', 'opacity', 'glow']);

const LETTERS = /[A-Za-zÀ-ÿ]{2,}/;
const WORD = /^[("'“‘«←→↑↓—–·+-]*[A-Za-zÀ-ÿ][A-Za-zÀ-ÿ'’-]*[.,:;!?)"'”’»…←→↑↓]*$/;
const isPhrase = (s) => s.split(/\s+/).filter((t) => WORD.test(t)).length >= 2;
const isCode = (s) =>
  /^\s*[a-zA-Z-]+\(/.test(s) || // translate(...), url(...), rgba(...), drop-shadow(...)
  /^\s*#[0-9a-fA-F]{3,8}\b/.test(s) || // a colour
  /^\s*[MmLlCcQqZzHhVvAa]\s*-?[\d.$]/.test(s) || // SVG path data
  /(sans-serif|monospace|serif)\b/.test(s) || // a font list
  (/^\s*\d[\d.]*(px|em|%|s|ms|deg)?(\s+\S+)*\s*$/.test(s) && !isPhrase(s.replace(/\b(solid|dashed|dotted|auto|none|inset)\b/g, ''))) ||
  /^[\w./-]+\.(mp4|mp3|png|jpg|jpeg|json|svg|webp)$/.test(s) || // a file
  /^(\.{1,2}\/|@|https?:)/.test(s) ||
  (/\d%/.test(s) && /\b(transparent|black|white|rgba?)\b/.test(s)) || // gradient stops
  /^[a-z0-9]+([-_][a-z0-9]+)+$/.test(s); // an identifier such as scale-bar
const TEX_TEXT = /\\(?:text|textrm|textbf|textit|textsf|mathrm|operatorname)\s*\{[^{}$]*[A-Za-zÀ-ÿ]{2,}/;

const nameOf = (n) => (n && (ts.isIdentifier(n) || ts.isStringLiteral(n) || ts.isPrivateIdentifier(n)) ? n.text
  : n && ts.isPropertyAccessExpression(n) ? n.name.text : '');

const found = [];
for (const file of filesOf(ROOT)) {
  const rel = path.relative(ROOT, file).split(path.sep).join('/');
  const code = fs.readFileSync(file, 'utf8');
  const sf = ts.createSourceFile(file, code, ts.ScriptTarget.ES2022, true, file.endsWith('x') ? ts.ScriptKind.TSX : ts.ScriptKind.TS);
  const lines = code.split('\n');
  const report = (node, text, why) => {
    const { line } = sf.getLineAndCharacterOfPosition(node.getStart(sf));
    if (/\/\/\s*i18n-ok\b|\/\*\s*i18n-ok\s*\*\//.test(lines[line])) return;
    found.push({ file: rel, line: line + 1, text: text.replace(/\s+/g, ' ').trim(), why });
  };
  // A literal's characters; a template's ${...} holes are dropped.
  const textOf = (node) => (ts.isTemplateExpression(node) ? node.head.text + node.templateSpans.map((s) => '${}' + s.literal.text).join('') : node.text);
  // Follow the literal upward past wrappers (parentheses, ternaries, +, arrays) to the place that consumes it.
  const sink = (node) => {
    let n = node;
    for (;;) {
      const p = n.parent;
      if (!p) return { kind: 'other' };
      if (ts.isParenthesizedExpression(p) || ts.isAsExpression(p) || ts.isNonNullExpression(p) || ts.isSatisfiesExpression?.(p) || ts.isSpreadElement(p) || ts.isArrayLiteralExpression(p) || ts.isTemplateSpan(p) || ts.isTemplateExpression(p)) {
        n = p;
        continue;
      }
      if (ts.isConditionalExpression(p)) {
        if (p.condition === n) return { kind: 'value' };
        n = p;
        continue;
      }
      if (ts.isBinaryExpression(p)) {
        const op = p.operatorToken.kind;
        if (op === ts.SyntaxKind.PlusToken || op === ts.SyntaxKind.QuestionQuestionToken || op === ts.SyntaxKind.BarBarToken || (op === ts.SyntaxKind.AmpersandAmpersandToken && p.right === n)) {
          n = p;
          continue;
        }
        return { kind: 'value' }; // compared, not shown: mode === 'open'
      }
      if (ts.isCallExpression(p) || ts.isNewExpression(p)) {
        if (p.expression === n) return { kind: 'value' };
        return { kind: 'call', name: nameOf(p.expression) };
      }
      if (ts.isJsxExpression(p)) {
        const pp = p.parent;
        if (ts.isJsxAttribute(pp)) return { kind: 'attr', name: nameOf(pp.name), tag: nameOf(pp.parent.parent.tagName) };
        return { kind: 'child' };
      }
      if (ts.isJsxAttribute(p)) return { kind: 'attr', name: nameOf(p.name), tag: nameOf(p.parent.parent.tagName) };
      if (ts.isPropertyAssignment(p)) {
        if (p.name === n) return { kind: 'value' };
        for (let a = p.parent; a; a = a.parent) if (ts.isJsxAttribute(a)) return nameOf(a.name) === 'style' ? { kind: 'value' } : { kind: 'prop', name: nameOf(p.name) };
        return { kind: 'prop', name: nameOf(p.name) };
      }
      if (ts.isVariableDeclaration(p)) return { kind: 'var', name: nameOf(p.name) };
      if (ts.isParameter(p) || ts.isBindingElement(p)) return { kind: 'prop', name: nameOf(p.name) };
      if (ts.isElementAccessExpression(p) || ts.isCaseClause(p) || ts.isLiteralTypeNode(p) || ts.isImportDeclaration(p) || ts.isExportDeclaration(p) || ts.isTypeOfExpression(p)) return { kind: 'value' };
      return { kind: 'other' };
    }
  };
  const insideSafeCall = (node) => {
    for (let a = node.parent; a; a = a.parent) {
      if ((ts.isCallExpression(a) || ts.isNewExpression(a)) && SAFE_CALLS.has(nameOf(a.expression))) return true;
      if (ts.isLiteralTypeNode(a) || ts.isImportDeclaration(a) || ts.isExportDeclaration(a) || ts.isTypeNode?.(a)) return true;
      if (ts.isJsxAttribute(a) && nameOf(a.name) === 'style') return true;
    }
    return false;
  };
  const visit = (node) => {
    if (ts.isCallExpression(node) && LANG_CALLS.has(nameOf(node.expression)) && LANGS.length > 1) {
      const arg = node.arguments[0];
      if (arg && ts.isObjectLiteralExpression(arg) && !arg.properties.some((p) => ts.isSpreadAssignment(p))) {
        const have = new Set(arg.properties.map((p) => nameOf(p.name)));
        const lacks = LANGS.filter((l) => !have.has(l));
        const first = arg.properties.find((p) => ts.isPropertyAssignment(p) && (ts.isStringLiteral(p.initializer) || ts.isNoSubstitutionTemplateLiteral(p.initializer)));
        if (lacks.length) report(node, first ? first.initializer.text : node.getText(sf), `${nameOf(node.expression)}() has no ${lacks.join(', ')}`);
      }
    }
    if (ts.isCallExpression(node) && nameOf(node.expression) === 'tr' && LANGS.length > 2) {
      const arg = node.arguments[0];
      report(node, arg && (ts.isStringLiteral(arg) || ts.isNoSubstitutionTemplateLiteral(arg)) ? arg.text : node.getText(sf),
        `tr() has two languages; this video has ${LANGS.length}: use t({...})`);
    }
    if (ts.isJsxText(node)) {
      if (LETTERS.test(node.text)) report(node, node.text, 'plain words in JSX');
    } else if (ts.isStringLiteral(node) || ts.isNoSubstitutionTemplateLiteral(node) || ts.isTemplateExpression(node)) {
      const text = textOf(node);
      if (LETTERS.test(text) && !insideSafeCall(node)) {
        const s = sink(node);
        if (TEX_TEXT.test(text)) report(node, text, 'words in a formula');
        else if (s.kind === 'value' || isCode(text)) {
          // not text
        } else if (s.kind === 'child') report(node, text, 'a JSX child');
        else if ((s.kind === 'attr' || s.kind === 'prop') && s.name === 'tex') {
          // formula code without \text{} holds no words
        } else if ((s.kind === 'attr' || s.kind === 'prop' || s.kind === 'var') && VALUE_KEYS.has(s.name) && !(s.kind === 'attr' && s.name === 'name' && s.tag !== 'Clip')) {
          // a value
        } else if (s.kind === 'attr' && s.tag === 'Clip') {
          // a clip's name
        } else if ((s.kind === 'attr' || s.kind === 'prop' || s.kind === 'var') && TEXT_KEYS.has(s.name.toLowerCase())) report(node, text, `${s.name}:`);
        else if (s.kind === 'call' && TEXT_CALLS.has(s.name)) report(node, text, `${s.name}(...)`);
        else if (isPhrase(text)) report(node, text, 'several words');
      }
    }
    // a template counts as one string, but strings nested in its ${...} are visited too
    if (ts.isTemplateExpression(node)) node.templateSpans.forEach((sp) => visit(sp.expression));
    else ts.forEachChild(node, visit);
  };
  visit(sf);
}
console.log(JSON.stringify(found));
