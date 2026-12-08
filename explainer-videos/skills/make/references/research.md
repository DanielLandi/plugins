# Research and sources (stage 2)

The research stage is what makes an explainer worth trusting. Every claim the film makes, in the narration or on
screen, rests on a source that was **opened and read**, and `sources.md` records which part was read and the exact
words that back the claim. `sources check` refuses a script whose citations do not line up.

## How to research

1. **List the claims first.** Go through the brief (and later the script) and write down every factual claim: each
   number, date, name, quotation, cause and "first" or "only". The brief's "Where the request needs checking" items
   go first.
2. **Prefer primary sources:** the paper, the agency's or standards body's own page, the dataset, the official
   record, the author's own text. Use an encyclopedia or a news article to find them, and cite it only for what it
   says itself.
3. **Open and read each one.** Fetch the page or the paper and read the part that bears on the claim. A search
   result's snippet, an AI summary or your own memory is not a read source: if you could not open it, it goes
   under "Not verified". An abstract alone is a legitimate read, but say so (`Read: the abstract only`).
4. **Copy the supporting words exactly**, in quotation marks, short enough to check at a glance. If the source
   says "38.4" and the script says "nearly forty", that is a rounding: keep it, and note it.
5. **Check the citation itself.** Open the link you are about to record and confirm it is the work you name: a
   common slip is a link to a different paper with a similar title, or a figure attributed to a page that does not
   contain it. Correct the entry, not just the claim.
6. **Look for disagreement.** For anything contested, read one source on the other side and say in a `Caveat:`
   what is settled and what is argued over. Give the majority view in the narration and the shade in the notes on
   simplifications.
7. **Challenge the brief.** When a source contradicts the request or the draft, write a `Correction:` and tell the
   person at the script gate. Do not illustrate a claim you know to be wrong; propose what is true instead.
8. **Quotations are the source's words.** A line in quotation marks on screen or in the narration must be found,
   word for word, in a primary source with its attribution. A well-known line you cannot find is dropped or
   paraphrased without quotation marks. A paraphrase of a critic never wears quotation marks.
9. **Keep the film's own reasoning apart.** Where the film draws its own conclusion from sources (a calculation, an
   inference, an analogy), say so in the notes on simplifications instead of putting it in a source's mouth.

## The format `sources check` reads

One line per source, numbered `[S1]`, `[S2]`… in the order you found them, then a `## Not verified` section:

```markdown
# Sources

- **[S1]** A. Author and B. Author, "Tidal friction and the length of the day", Journal of Examples 12 (2019). https://example.org/papers/tidal-friction — Read: the abstract and section 3 (pages 4 to 9). Supports: "the day lengthens by about 1.7 milliseconds per century". Caveat: the rate varies over geological time; the paper gives the present-day figure.
- **[S2]** Example Space Agency, "The Moon's orbit", fact sheet. https://example.org/moon/orbit — Read: the whole page. Supports: "the Moon moves away from the Earth by about 3.8 centimetres a year". Correction: the request said "a metre a year"; the source gives centimetres.
- **[S3]** Example Encyclopedia, "Tide". https://example.org/wiki/Tide — Read: the sections on spring and neap tides. Supports: "spring tides occur when the Sun, Moon and Earth are aligned".

## Not verified

- Scene 4, "sailors timed the tides by the Moon for thousands of years": no source opened says it; the only page found refused the connection. To settle it, open the archived copy of the harbour museum's page in a browser.
```

- `Read:` says how much was read: "the whole page", "the abstract only", "sections 2 and 3", "chapter 4, pages 61
  to 70".
- `Supports:` holds the exact words, in quotation marks. Several claims from one source: several quoted phrases.
- `Correction:` and `Caveat:` are optional and come after `Supports:`.
- The link is the page you read. A paper may be given by its DOI (`doi:10.…`) or arXiv number (`arXiv:2101.00001`)
  instead. A source with no link at all (the film's own unpublished analysis) says `unpublished` in its citation,
  before `Read:` (the word in a quote does not count); `sources check` lists those sources each time, so a missing
  link is never silent.
- A long entry may wrap onto indented lines below its `- **[S#]**` line.
- Write `<` and `>` in words or as "less than": the sources go into the YouTube pinned comment, which refuses angle
  brackets.
- A picture's or model's licence is a credit, not a source: it goes into `_source/credits.json`, in the shape
  `references/youtube.md` gives. A dataset the film draws numbers from is both: a source here for the claims, and a
  credit there (kind `dataset`) for its author and licence.

## "Not verified"

List every claim you could not tie to a read source, with why (paywall, the site refused, only a summary was found,
nothing found at all) and what would settle it (a library copy, an archived page, a named book). Each one then gets
one of three fates at the script gate, the person's call: dropped, softened ("is reported to", "about"), or kept
with a line in the notes on simplifications.

## Running the check

```bash
uv run "${CLAUDE_PLUGIN_ROOT}/scripts/explainer-videos.py" sources check <slug>
```

It prints each `[S#]` the scripts cite that `sources.md` lacks, each source with no link or no `Read:`, and each
source never cited. It needs `script.md`; while there is no script yet, every source shows as never cited, which is
expected. A source you read but no longer cite is deleted, not left in.

## Telling the person

At the script gate, list in a few lines: the corrections to their request, the claims still not verified and what
you propose for each, and any place where a source says something close to, but not exactly, what the film says
(a table with scene, the narration, the source's words and your reading works well).
