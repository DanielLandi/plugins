// Finding a narration phrase in a scene's words: the same rules as `cues check` (scripts/explainer/cues.py) and the
// Blender helper (blender/cuelib.py), so the three always agree. Pure functions of the timeline: the kit uses them
// in the bundle, tools/stills.mts in Node.

export type Word = { w: string; f: number; e: number; p: number };
export type Para = {
  n: number; start: number; end: number; audioFrom: number; audioFrames: number; srcStart: number; srcEnd: number; text: string;
};
export type SceneT = {
  id: number; title: string; part?: string | null; audio: string; take: number | null; start: number; dur: number;
  paras: Para[]; words: Word[];
};
export type Timeline = { lang?: string; fps: number; total: number; scenes: SceneT[] };
/** cues.<lang>.json: {"<scene>": {"<primary phrase>[#n]": "<phrase in this language>[#n]", "end:<phrase>": ...}}.
 *  "#n" selects a repeat (omit it for the first); keys with "end:" apply to cueEnd alone; keys beginning "//" are
 *  comments. */
export type CueTable = Record<string, Record<string, string>>;
export type Phrase = { phrase: string; nth: number };

/** Lower-cased words with accents removed ("canção" becomes "cancao"); any character other than a-z, 0-9 or an
 *  apostrophe separates words. */
export const norm = (s: string): string[] =>
  s.normalize('NFD').replace(/\p{Mn}/gu, '').toLowerCase().replace(/[’‘]/g, "'").replace(/[^a-z0-9' ]+/g, ' ')
    .split(/\s+/).filter(Boolean);

const word = (w: string): string => norm(w).join('');

export const keyOf = (phrase: string, nth: number): string => norm(phrase).join(' ') + (nth > 1 ? `#${nth}` : '');

/** "phrase#2" -> {phrase: "phrase", nth: 2}. */
export const split = (s: string): Phrase => {
  const m = /^(.*?)(?:#(\d+))?$/.exec(s.trim());
  return { phrase: m ? m[1] : s, nth: m && m[2] ? Number(m[2]) : 1 };
};

/** Every [first, last] word index where the scene's narration contains the phrase. The phrase is compared word by
 *  word first (so "well-known" matches the single narrated word), then again split at its hyphens. */
export const occurrences = (scene: SceneT, phrase: string): [number, number][] => {
  const have = scene.words.map((w) => word(w.w));
  const byWord = phrase.split(/\s+/).map(word).filter(Boolean);
  for (const want of [byWord, norm(phrase)]) {
    const hits: [number, number][] = [];
    if (want.length) {
      for (let i = 0; i + want.length <= have.length; i++) {
        if (want.every((w, j) => have[i + j] === w)) hits.push([i, i + want.length - 1]);
      }
    }
    if (hits.length) return hits;
  }
  return [];
};

/** {f: frame it starts, e: frame it has just been spoken} for the nth occurrence, or null. */
export const findPhrase = (scene: SceneT, phrase: string, nth = 1): { f: number; e: number } | null => {
  const hits = occurrences(scene, phrase);
  if (hits.length < nth) return null;
  const [a, b] = hits[nth - 1];
  return { f: scene.words[a].f, e: scene.words[b].e };
};

/** The phrase spoken in a second language at the moment the primary language says `phrase`, from its cue table. */
export const translated = (table: CueTable, id: number, phrase: string, nth: number, end: boolean): Phrase | null => {
  const raw = table[String(id)] ?? {};
  const want = keyOf(phrase, nth);
  let plain: Phrase | null = null;
  let atEnd: Phrase | null = null; // a later entry for the same phrase wins, as in cues check
  for (const [k, v] of Object.entries(raw)) {
    if (k.startsWith('//')) continue;
    const isEnd = k.startsWith('end:');
    const p = split(isEnd ? k.slice(4) : k);
    if (keyOf(p.phrase, p.nth) !== want) continue;
    if (isEnd) atEnd = split(v);
    else plain = split(v);
  }
  return (end && atEnd) || plain;
};

export const sceneOf = (tl: Timeline, id: number): SceneT => {
  const s = tl.scenes.find((x) => x.id === id);
  if (!s) throw new Error(`the ${tl.lang ?? ''} timeline has no scene ${id}`.replace('  ', ' '));
  return s;
};

/** Where the primary language's phrase is spoken in this timeline: through the cue table when there is one (a
 *  second language), directly otherwise. Throws with the scene and phrase when it is not said. */
export const spoken = (tl: Timeline, table: CueTable | null, id: number, phrase: string, nth = 1, end = false): { f: number; e: number } => {
  const scene = sceneOf(tl, id);
  let p: Phrase = { phrase, nth };
  if (table) {
    const hit = translated(table, id, phrase, nth, end);
    if (!hit) throw new Error(`scene ${id}: the ${tl.lang ?? 'second-language'} cue table has no phrase for "${phrase}"${nth > 1 ? ` #${nth}` : ''}: add it to cues.${tl.lang ?? '<lang>'}.json`);
    p = hit;
  }
  const at = findPhrase(scene, p.phrase, p.nth);
  if (!at) throw new Error(`scene ${id}: the ${tl.lang ?? ''} narration does not say "${p.phrase}"${p.nth > 1 ? ` (occurrence ${p.nth})` : ''}`.replace('  ', ' '));
  return at;
};
