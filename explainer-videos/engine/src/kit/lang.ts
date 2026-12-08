// Which language a build is in. explainer-videos passes EV_LANG to every tool (the Remotion CLI hands it to the
// bundle as REMOTION_EV_LANG); video.yaml lists the languages, primary first. LANG decides the timeline and cue
// table (timeline.ts), the on-screen words (t, tr) and the per-language clips (Clip).
import { LANGUAGES } from '@ev/video-data';

const fromEnv = (): string | undefined => {
  if (typeof process === 'undefined' || !process.env) return undefined;
  return process.env.EV_LANG || process.env.REMOTION_EV_LANG || undefined;
};

/** Every language of the video, primary first (video.yaml `languages:`). */
export const LANGS: readonly string[] = LANGUAGES.length ? LANGUAGES : ['en'];
/** The primary language: the one the scene code's cue phrases are written in. */
export const PRIMARY: string = LANGS[0];
/** The language being built. */
export const LANG: string = fromEnv() ?? PRIMARY;
if (!LANGS.includes(LANG)) {
  throw new Error(`EV_LANG is "${LANG}", which is not one of this video's languages (${LANGS.join(', ')}): see video.yaml`);
}
export const IS_PRIMARY = LANG === PRIMARY;

/** A string shown on screen, in every language: t({en: 'distance', 'pt-BR': 'distância'}). A language left out falls
 *  back to the primary one (strings check lists such calls). */
export const t = (strings: Record<string, string>): string => {
  const s = strings[LANG] ?? strings[PRIMARY];
  if (s === undefined) throw new Error(`t(): no "${LANG}" or "${PRIMARY}" string in ${JSON.stringify(strings)}`);
  return s;
};

/** The two-language shorthand: tr('distance', 'distância') is the primary language's string, or the second's. */
export const tr = (primary: string, second: string): string => (LANG !== PRIMARY && LANG === LANGS[1] ? second : primary);

/** An on-screen string kept identical in all languages on purpose (a symbol, a proper name), so strings check skips it. */
export const same = (s: string): string => s;

/** A non-string value chosen per language, e.g. a box width: byLang({en: 320, 'pt-BR': 380}). */
export const byLang = <V,>(values: Record<string, V>): V => {
  const v = values[LANG] ?? values[PRIMARY];
  if (v === undefined) throw new Error(`byLang(): no value for "${LANG}" or "${PRIMARY}"`);
  return v;
};

/** A number written the language's way: num(1.5) is "1.5" in English and "1,5" in Portuguese. `digits` fixes the
 *  decimals; a string keeps the decimals it was written with: num('2.50') is "2,50" in Portuguese. Thousands are
 *  grouped from 10 000 up (num(12500) is "12,500" or "12.500"), so a year stays as it is. */
export const num = (x: number | string, digits?: number): string => {
  const v = typeof x === 'string' ? Number(x) : x;
  if (!Number.isFinite(v)) throw new Error(`num(): "${x}" is not a number`);
  const d = digits ?? (typeof x === 'string' ? (x.split('.')[1] ?? '').length : undefined);
  const decimals = d === undefined ? { maximumFractionDigits: 20 } : { minimumFractionDigits: d, maximumFractionDigits: d };
  return new Intl.NumberFormat(LANG, { ...decimals, useGrouping: Math.abs(v) >= 10000 }).format(v);
};
