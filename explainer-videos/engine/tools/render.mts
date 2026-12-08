// Renders the whole film (composition "Film") to one mp4. Started by `explainer-videos render`, which sets EV_ENGINE,
// EV_ENTRY_DIR (the video's generated entry), EV_VIDEO, EV_SOURCE and EV_LANG.
//
//   tsx tools/render.mts --out <file.mp4> [--crf 18] [--scale 1]
//
// The public folder (_source: takes, clips) is linked into the bundle, not copied; the bundle is removed after.
import { bundle } from '@remotion/bundler';
import { renderMedia, selectComposition } from '@remotion/renderer';
import fs from 'node:fs';
import path from 'node:path';
import { webpackOverride } from '../webpack-override';

const args = process.argv.slice(2);
const opts: Record<string, string> = {};
for (let i = 0; i < args.length; i++) {
  if (!args[i].startsWith('--')) throw new Error(`unexpected argument ${args[i]}`);
  opts[args[i].slice(2)] = args[++i];
}
const env = (name: string): string => {
  const v = process.env[name];
  if (!v) throw new Error(`${name} is not set: run this through explainer-videos render`);
  return v;
};
const lang = env('EV_LANG');
const out = opts.out;
if (!out) throw new Error('--out is required');
const crf = Number(opts.crf ?? 18);
const scale = Number(opts.scale ?? 1);
fs.mkdirSync(path.dirname(out), { recursive: true });

const serveUrl = await bundle({ entryPoint: path.join(env('EV_ENTRY_DIR'), 'index.ts'), publicDir: env('EV_SOURCE'), webpackOverride, symlinkPublicDir: true });
try {
  const envVariables = { EV_LANG: lang };
  const composition = await selectComposition({ serveUrl, id: 'Film', envVariables });
  let shown = -1;
  await renderMedia({
    serveUrl, composition, envVariables, outputLocation: out, codec: 'h264', crf, scale, audioBitrate: '192k', logLevel: 'error',
    onProgress: ({ progress }) => {
      const pct = Math.floor(progress * 10) * 10;
      if (pct > shown) { shown = pct; console.log(`rendering ${lang}: ${pct}%`); }
    },
  });
} finally {
  fs.rmSync(serveUrl, { recursive: true, force: true });
}
console.log(`rendered ${out}`);
