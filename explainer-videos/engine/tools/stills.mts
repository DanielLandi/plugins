// Renders chosen frames of one scene from a single bundle and lays them out 2×2 on sheets. Started by `explainer-videos stills`,
// which sets EV_ENGINE, EV_ENTRY_DIR (the video's generated entry), EV_VIDEO, EV_SOURCE and EV_LANG.
//
//   tsx tools/stills.mts <scene> [frames...] --out <folder> --timeline <timeline.json> [--cue-table <cues.json>]
//                        [--cues] [--after 14] [--every N] [--no-sheets]
//
// Frames are relative to the scene. --cues adds one still `after` frames past every phrase the scene's code is timed
// to (the calls `cues check` reads); --every N one still every N frames. Stills are <folder>/sNN-FFFF.png and sheets
// sNN-sheet-KK.png (a scene's earlier stills in the folder are replaced); each sheet's lines list its frames and the
// phrase each one follows.
import { bundle } from '@remotion/bundler';
import { openBrowser, renderStill, selectComposition } from '@remotion/renderer';
import { execFileSync } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import { CueTable, Timeline, sceneOf, spoken } from '../src/kit/phrases';
import { webpackOverride } from '../webpack-override';

const args = process.argv.slice(2);
const VALUED = new Set(['out', 'timeline', 'cue-table', 'after', 'every']);
const opts: Record<string, string> = {};
const flags = new Set<string>();
const positional: string[] = [];
for (let i = 0; i < args.length; i++) {
  const a = args[i];
  if (!a.startsWith('--')) positional.push(a);
  else if (VALUED.has(a.slice(2))) opts[a.slice(2)] = args[++i];
  else flags.add(a.slice(2));
}
const env = (name: string): string => {
  const v = process.env[name];
  if (!v) throw new Error(`${name} is not set: run this through explainer-videos stills`);
  return v;
};
const lang = env('EV_LANG');
const entryDir = env('EV_ENTRY_DIR');
const videoDir = env('EV_VIDEO');
const n = Number(positional[0]);
if (!Number.isInteger(n)) throw new Error('which scene? e.g. tools/stills.mts 2 --cues');
const tag = `s${String(n).padStart(2, '0')}`;
const out = opts.out;
if (!out || !opts.timeline) throw new Error('--out and --timeline are required');
fs.mkdirSync(out, { recursive: true });

const tl = JSON.parse(fs.readFileSync(opts.timeline, 'utf8')) as Timeline;
const table = opts['cue-table'] ? (JSON.parse(fs.readFileSync(opts['cue-table'], 'utf8')) as CueTable) : null;
const dur = sceneOf(tl, n).dur;

type Shot = { frame: number; why: string };
const shots: Shot[] = positional.slice(1).map((x) => ({ frame: Math.min(dur - 1, Number(x)), why: '' }));

if (flags.has('cues')) {
  const after = Number(opts.after ?? 14);
  const files = [path.join(videoDir, 'scenes', `S${String(n).padStart(2, '0')}.tsx`)];
  const sub = path.join(videoDir, 'scenes', tag);
  if (fs.existsSync(sub)) for (const f of fs.readdirSync(sub).sort()) if (/\.tsx?$/.test(f)) files.push(path.join(sub, f));
  // Matches exactly what `cues check` (scripts/explainer/cues.py) matches: cue, cueEnd and the short c, ce.
  const CALL = /\b(cueEnd|cue|ce|c)\(\s*(?:ID\s*,\s*|\d+\s*,\s*)?(['"`])((?:\\.|(?!\2).)*)\2\s*(?:,\s*(\d+))?/g;
  const seen = new Set<string>();
  let missing = 0;
  for (const file of files.filter((f) => fs.existsSync(f))) {
    for (const m of fs.readFileSync(file, 'utf8').matchAll(CALL)) {
      const phrase = m[3].replace(/\\'/g, "'").replace(/\\"/g, '"').replace(/\\`/g, '`');
      const nth = Number(m[4] ?? 1);
      const end = m[1] === 'cueEnd' || m[1] === 'ce';
      const key = `${end}|${phrase}|${nth}`;
      if (seen.has(key)) continue;
      seen.add(key);
      try {
        const at = spoken(tl, table, n, phrase, nth, end);
        shots.push({ frame: Math.min(dur - 1, (end ? at.e : at.f) + after), why: `${end ? 'after' : 'at'} "${phrase}"${nth > 1 ? ` #${nth}` : ''}` });
      } catch (e) {
        missing++;
        console.log(`NO CUE (${lang}): ${(e as Error).message} (${path.basename(file)})`);
      }
    }
  }
  if (seen.size === 0) console.log(`scene ${n} has no cue phrases in its code`);
  if (missing) console.log(`${missing} phrase(s) not found: run cues check`);
}
const every = Number(opts.every ?? 0);
if (every > 0) for (let f = Math.floor(every / 2); f < dur; f += every) shots.push({ frame: f, why: '' });

// Frames sorted and de-duplicated: cues landing on the same frame are listed together under it.
const byFrame = new Map<number, string[]>();
for (const s of shots) byFrame.set(s.frame, [...(byFrame.get(s.frame) ?? []), ...(s.why ? [s.why] : [])]);
const frames = [...byFrame.keys()].sort((a, b) => a - b);
if (frames.length === 0) throw new Error('no frames: give frame numbers, --cues (with cue phrases in the code) or --every N');

for (const old of fs.readdirSync(out)) if (old.startsWith(`${tag}-`) && old.endsWith('.png')) fs.unlinkSync(path.join(out, old));

const envVariables = { EV_LANG: lang };
// The public folder (_source: takes, clips, music) is linked into the bundle, not copied; the bundle is removed after.
const serveUrl = await bundle({ entryPoint: path.join(entryDir, 'index.ts'), publicDir: env('EV_SOURCE'), webpackOverride, symlinkPublicDir: true });
const files: string[] = [];
const browser = await openBrowser('chrome'); // one browser for every frame, not one each
try {
  const id = `Scene-${String(n).padStart(2, '0')}`;
  const composition = await selectComposition({ serveUrl, id, envVariables, puppeteerInstance: browser });
  for (const frame of frames) {
    const output = path.join(out, `${tag}-${String(frame).padStart(4, '0')}.png`);
    await renderStill({ serveUrl, composition, frame, output, envVariables, puppeteerInstance: browser });
    files.push(output);
    if (flags.has('no-sheets')) console.log(output, (byFrame.get(frame) ?? []).join('; '));
  }
} finally {
  await browser.close({ silent: true });
  fs.rmSync(serveUrl, { recursive: true, force: true });
}
if (!flags.has('no-sheets')) {
  for (let i = 0; i < files.length; i += 4) {
    const group = files.slice(i, i + 4);
    const sheet = path.join(out, `${tag}-sheet-${String(i / 4 + 1).padStart(2, '0')}.png`);
    const k = group.length;
    const layout = ['0_0', 'w0_0', '0_h0', 'w0_h0'].slice(0, k).join('|');
    const filter = group.map((_, j) => `[${j}:v]scale=960:540[v${j}]`).join(';') + ';' + group.map((_, j) => `[v${j}]`).join('')
      + (k > 1 ? `xstack=inputs=${k}:layout=${layout}${k === 3 ? ':fill=black' : ''}[o]` : 'copy[o]');
    execFileSync('ffmpeg', ['-y', '-loglevel', 'error', ...group.flatMap((f) => ['-i', f]), '-filter_complex', filter, '-map', '[o]', sheet]);
    console.log(sheet);
    group.forEach((_, j) => console.log(`   ${['top left', 'top right', 'bottom left', 'bottom right'][j]}: frame ${frames[i + j]}  ${(byFrame.get(frames[i + j]) ?? []).join('; ')}`));
  }
}
console.log(`${files.length} still(s) of scene ${n} (${lang}) in ${out}`);
