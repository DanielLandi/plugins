// Renders every thumbnail composition (Thumb-<key>, from the video's thumbs.tsx) to <out>/<key>.png at the
// composition's size, from one bundle. Started by `explainer-videos youtube thumbs`, which sets EV_ENGINE,
// EV_ENTRY_DIR, EV_VIDEO, EV_SOURCE and EV_LANG.
//
//   tsx tools/thumbs.mts --out <folder>
//
// Prints one line per thumbnail: the key and the PNG's path, and writes <out>/order.txt: the keys in THUMBS' order
// (the first is the recommended thumbnail).
import { bundle } from '@remotion/bundler';
import { getCompositions, openBrowser, renderStill } from '@remotion/renderer';
import fs from 'node:fs';
import path from 'node:path';
import { webpackOverride } from '../webpack-override';

const args = process.argv.slice(2);
const out = args[0] === '--out' ? args[1] : undefined;
if (!out) throw new Error('--out is required');
const env = (name: string): string => {
  const v = process.env[name];
  if (!v) throw new Error(`${name} is not set: run this through explainer-videos youtube thumbs`);
  return v;
};
const lang = env('EV_LANG');
const entryDir = env('EV_ENTRY_DIR');
fs.mkdirSync(out, { recursive: true });
for (const old of fs.readdirSync(out)) if (old.endsWith('.png') || old === 'order.txt') fs.unlinkSync(path.join(out, old));

const envVariables = { EV_LANG: lang };
const serveUrl = await bundle({ entryPoint: path.join(entryDir, 'index.ts'), publicDir: env('EV_SOURCE'), webpackOverride, symlinkPublicDir: true });
const browser = await openBrowser('chrome'); // one browser for every thumbnail, not one each
try {
  const thumbs = (await getCompositions(serveUrl, { inputProps: {}, envVariables, puppeteerInstance: browser }))
    .filter((c) => c.id.startsWith('Thumb-'));
  if (thumbs.length === 0) throw new Error('no Thumb-<key> compositions: add elements to THUMBS in thumbs.tsx');
  const keys: string[] = [];
  for (const composition of thumbs) {
    const key = composition.id.slice('Thumb-'.length);
    const output = path.join(out, `${key}.png`);
    await renderStill({ serveUrl, composition, frame: 0, output, envVariables, puppeteerInstance: browser });
    console.log(`${key}\t${output}`);
    keys.push(key);
  }
  fs.writeFileSync(path.join(out, 'order.txt'), keys.join('\n') + '\n');
} finally {
  await browser.close({ silent: true });
  fs.rmSync(serveUrl, { recursive: true, force: true });
}
