# The script (stage 3)

`script.md` is the film: every word the narrator says, what is on screen while they say it, and the source behind
each claim. The checks, the recording, the timeline, the captions and the YouTube chapters are all read from it, so
its format is exact.

## Shape of a film

- **Hook, in the first ten seconds.** Open on the most concrete, surprising thing in the topic: an image, an event,
  a question the viewer did not know they had. Full-frame, layered, moving pictures with quick cuts (several in
  the first ten seconds is not too many). Not a title card, not a long quotation on an empty background, not "In
  this video we will…".
- **Teaser (optional).** A glimpse of the payoff: the strangest result, shown for a moment and left unexplained,
  or the question the ending answers. It earns the viewer's next five minutes.
- **Intro.** Say plainly what the film will do and why it matters, in two or three sentences.
- **Parts and chapters.** Group scenes into parts when the film changes mode (how it works, then where it
  fails; the history, then the open question). Announce a change of mode once, in the narration and with
  a part card, so the viewer knows the ground has shifted.
- **Recap and close.** Come back to the hook's image with the answer, then one line that looks forward. No list of
  everything that was said.

## Scenes and chapters

- **Every scene is a YouTube chapter**, titled by its `## Scene N.` heading. So: at least three scenes, the first
  starting at 0:00, each at least ten seconds long, and titles a viewer would click on ("Why the Moon drifts away",
  not "Scene about orbits").
- **One idea per scene**, typically 30 seconds to two minutes. A scene ends where an idea ends; a new idea starts a
  new scene. Ten to fifteen scenes suit a ten-minute film.
- **A paragraph is one `> ` line.** Each line starting with `> ` is one paragraph, however many sentences it holds;
  do not wrap a paragraph over several `> ` lines. The recording is cut at the silences between paragraphs, so a
  paragraph break is where the picture can pause on its own (a hold), without re-recording. Put a break before any
  beat that needs time to look: a reveal, a replay, a part card.
- **Cue phrases.** The pictures are timed to phrases the narrator says (`references/remotion.md`). Give each event
  a phrase that is said once in its scene. When you reword a recorded scene, keep the phrases its pictures are
  timed to, or plan to update the cues (`cues check` lists any that are no longer said).

## Writing for the ear

- Write for adults, the way a person explains something across a table. Join clauses ("which", "but", "so"); avoid
  runs of short fragments, colons before a reveal and lists of three in a row, which read as machine-written.
- Humour, if any, is dry and sparse: understatement, a wry aside. No classroom jokes or cute comparisons.
- Every name, date and number has to earn its place. Fewer of them, said plainly, beat a dense paragraph; a date or
  a full name can go on screen as a label instead of being narrated.
- Round numbers for the ear ("nearly a quarter of a million"), and put the exact figure on screen if it matters.
- Say each term the same way every time. Define it once, the first time it is needed.
- The narrator's person (`we`, `I`, none) is set in `style.md`; keep to it.

## Length and timeline thinking

`script check` prints the word count and the minutes at the voice's pace (the style's pace range until a voice is
measured). The finished film runs longer than the narration by the holds: four tenths of a second before each
scene, a second after it, a quarter of a second between paragraphs, plus every hold you add. Picture-only beats
cost screen time, not money; narration costs both. Plan the film's length from the words, not from the pictures.

## The format the checks read

```markdown
# The Moon is leaving

## Pronunciation
- Poincaré → pwan-kah-RAY
- 3.8 → three point eight

## Scene table
| # | Title | Part |
|---|---|---|
| 1 | Two tides a day | Hook |
| 2 | The bulge that pulls back | Part one |
| 3 | Where it ends | Close |

## Scene 1. Two tides a day
> Twice a day the sea climbs the beach and falls back, and it does so on a timetable the Moon keeps, not the Sun.
> That much sailors have always known. What they did not know is that every tide is quietly pushing the Moon away.

**Show:** a harbour at low tide, the water climbing a measuring post in a time-lapse. Sources: [S3]

## Scene 2. The bulge that pulls back
> The Earth spins faster than the Moon goes round it, so the bulge of water it raises is carried slightly ahead of the Moon.
> That bulge tugs the Moon forward, and the Moon climbs into a wider orbit, about 3.8 centimetres further every year.

**Show:** the Earth from above, the water's bulge drawn ahead of the Moon's line; a ruler grows by 3.8 cm. Sources: [S1] [S2]

## Scene 3. Where it ends
> The same tug slows the Earth's spin, so the day is getting longer too, by a sliver each century.
> Wait long enough and the day and the month would match, and the Moon would hang over one side of the Earth for good.

**Show:** a clock's day hand slowing; the Earth turning under a still Moon. Sources: [S1]

## Every number and name on screen
| Scene | Text on screen | Source |
|---|---|---|
| 2 | 3.8 cm a year | [S2] |
| 3 | 1.7 milliseconds per century | [S1] |
```

- **Scene headings** are `## Scene N. Title`, numbered 1, 2, 3 in order. A translated script may use its own word
  for "Scene" (`## Cena 3. Título`).
- **The scene table** gives each scene its **Part** (the column must be called Part). The part names the chapter
  groups and the part cards.
- **`**Show:**`** says what is on screen, specifically enough to build from, and ends with `Sources: [S#]` for the
  claims of that scene. A claim made only on screen cites its source there too. A scene with no claims (a pure
  transition) has no `Sources:`.
- **Pronunciation** lists `written → respelled` pairs: names, foreign words and numbers the voice gets wrong. They
  are sent to the voice only when recording with `--respell`; the captions and cues keep the written form.
- **Every number and name on screen** lists each figure, date and proper name the viewer reads or hears, with its
  source. `numbers check` refuses a number in the narration or the scene code that is not in this table (not in
  the Show lines: they describe the picture, and what is drawn is checked in the scene code). Keep figures in the
  same form everywhere ("3.8", not "3.8" in one place and "three point eight" in another).
- **Notes on simplifications** (where the film rounded, simplified, or drew its own inference) go into `youtube.md`
  as you write, not into `script.md`: they end up in the pinned comment.
- **Title options** go into `youtube.md` (`## Title options`, the recommended one first, at most 100 characters).

## The checks before the gate

```bash
uv run "${CLAUDE_PLUGIN_ROOT}/scripts/explainer-videos.py" script check <slug>
uv run "${CLAUDE_PLUGIN_ROOT}/scripts/explainer-videos.py" names check <slug>
uv run "${CLAUDE_PLUGIN_ROOT}/scripts/explainer-videos.py" numbers check <slug>
uv run "${CLAUDE_PLUGIN_ROOT}/scripts/explainer-videos.py" sources check <slug>
```

Each prints nothing but its summary when all is well. Then read the script aloud in your head once, at speaking
pace, listening for sentences that only work on the page.
