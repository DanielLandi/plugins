# The brief (stage 1)

The brief fixes what the film is for before any research or money is spent. It is short: one screen.

## What `brief.md` holds

Start from the template `new` wrote and add what it lacks:

- **The request, word for word.** Paste the person's own words as a quotation, typos included, under
  `## The request, word for word`. Later questions ("did they ask for that?") are answered from it, not from memory.
- **Question:** the one sentence a viewer should be able to answer at the end. If you cannot write it, ask.
- **Audience:** who watches and what they already know. Default: curious adults with a general education, which
  means no classroom tone and no talking down.
- **Length and tone:** a target in minutes. A film's length follows its words: at about 155 words a minute, 1,000
  words of narration is about 6.5 minutes. A first film of a new topic is easier to finish at 5 to 10 minutes.
- **Languages:** BCP 47 codes, the primary first (`en`, `pt-BR`, `es`). Default: the language of the request.
  Each further language is a second recording and a second film (`references/languages.md`).
- **Voice:** chosen by the person from samples at stage 5. Note here any wish they already have (a female or male
  voice, an accent, a calm or brisk read).
- **Budget cap:** the most this film may spend on paid calls, in US dollars, in the person's own number. There is
  no default: ask. Help them choose with a rough estimate from `references/spending.md`.
- **Style:** the house style if their project has one, otherwise the plugin's neutral `style.md`, adjusted with
  them (`references/style.md`).
- **Must include / must avoid:** what they named; also what must never be said or shown (a company, a person, a
  product), which goes into `style.md`'s banned terms so `names check` enforces it.
- **Where the request needs checking:** every claim in the request that looks weak, out of date or wrong, with
  why. Research settles each one; the film says what is true and the report says what changed. A wrong claim
  illustrated well is worse than a shorter film.

## Then

- Set `languages:` and `cap:` in `video.yaml` (the cap is the person's number; 0 refuses every paid call), and the
  title if it changed.
- Ask the questions you still have in one message, each with a default ("Audience: curious adults, no maths past
  school: OK?"), so they can answer with "yes".
- Write the first section of `report.md` with `Stage: 1. Brief` and `Waiting for: approval of the brief`.

## Deciding without the person

If they tell you to carry on without them, take the default for each open question, list each one under
**Decided without you** in `report.md` with what it would cost to change later ("the length: about 8 minutes;
changing it later means rewording and re-recording the scenes touched"), and still spend nothing they have not
approved. You may settle every other open question for them, but never the voice: it is always the person's pick
from samples, and no full recording waits on a guess.
