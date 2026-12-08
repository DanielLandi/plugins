// When each narrated phrase is heard, in frames from the start of its scene. Scene code times its pictures with
// these lookups instead of fixed numbers, so recording a new take moves the pictures with it.
//
// Phrases are always written in the primary language: cue(ID, 'the ball lands'). For another language the kit reads
// timeline.<lang>.json and first maps the phrase through cues.<lang>.json to the words said at that point.
// `cues check` parses the same calls and reports any phrase the narration no longer contains.
import { CUES, SLUG, TIMELINES } from '@ev/video-data';
import { IS_PRIMARY, LANG, PRIMARY } from './lang';
import { CueTable, Para, SceneT, Timeline, sceneOf, spoken } from './phrases';

export type { CueTable, Para, SceneT, Timeline, Word } from './phrases';

const command = (lang: string): string => `timeline ${SLUG || '<video>'}${lang === PRIMARY ? '' : ` --lang ${lang}`}`;

/** Whether the language being built has its timeline yet. */
export const hasTimeline = (): boolean => Boolean(TIMELINES[LANG]);

/** The timeline of the language being built. */
export const timeline = (): Timeline => {
  const tl = TIMELINES[LANG] as Timeline | undefined;
  if (!tl) throw new Error(`no timeline for ${LANG} yet: run \`${command(LANG)}\``);
  return tl;
};

const table = (): CueTable | null => {
  if (IS_PRIMARY) return null;
  const t = CUES[LANG] as CueTable | undefined;
  if (!t) throw new Error(`no cues.${LANG}.json: it maps each cue phrase of the scene code to the ${LANG} words`);
  return t;
};

const cache = new Map<string, { f: number; e: number }>();
const at = (id: number, phrase: string, nth: number, end: boolean): { f: number; e: number } => {
  const key = `${id}|${phrase}|${nth}|${end}`;
  let hit = cache.get(key);
  if (!hit) {
    hit = spoken(timeline(), table(), id, phrase, nth, end);
    cache.set(key, hit);
  }
  return hit;
};

/** The scene's entry in the timeline. */
export const sceneT = (id: number): SceneT => sceneOf(timeline(), id);
/** The frame where the phrase begins; nth picks a later repeat (1 is the first time it is said). */
export const cue = (id: number, phrase: string, nth = 1): number => at(id, phrase, nth, false).f;
/** The frame where the phrase's last word ends. */
export const cueEnd = (id: number, phrase: string, nth = 1): number => at(id, phrase, nth, true).e;
/** The scene's paragraph n, counting from 1: where its words start and end, and its slice of the take. */
export const para = (id: number, n: number): Para => {
  const p = sceneT(id).paras[n - 1];
  if (!p) throw new Error(`scene ${id} has no paragraph ${n}`);
  return p;
};
/** The scene's length in frames. */
export const sceneDur = (id: number): number => sceneT(id).dur;
/** The short forms for one scene: const {c, ce} = cuesFor(ID); c('phrase'), ce('phrase', 2). */
export const cuesFor = (id: number) => ({
  c: (phrase: string, nth = 1): number => cue(id, phrase, nth),
  ce: (phrase: string, nth = 1): number => cueEnd(id, phrase, nth),
});
