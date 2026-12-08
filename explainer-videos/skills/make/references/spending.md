# Spending

The person's money is spent only on what they approved, only through the CLI, and never past the cap they set.

## How the CLI protects it

- **The cap** is `cap:` in `video.yaml`, in US dollars, set from the person's own number at the brief. It starts at
  0, which refuses every paid call. Never raise it yourself; only the person can, by telling you a new number.
- **`--cap`** on a paid command lowers the cap for that one run (for example, "spend at most a dollar tonight"); it
  never raises `video.yaml`'s.
- **Every paid call writes its line in `spend.md` before the call** (time, service, what, units, cost, running
  total, state) and closes it `done` or `failed` after. A failed call counts as charged. A call that would take the
  running total past the cap is refused before anything is sent.
- **The ledger is locked while a call is checked and written**, so paid commands run in parallel still never pass
  the cap together, and never get the same take number. Never edit `spend.md`'s table: a row the CLI cannot count
  (a changed header line, a cost cell that is not a dollar amount) makes every paid command refuse, naming the line
  to fix.
- The paid commands are `narration sample`, `narration record`, `art` and `music`. Everything else is free.
  `narration voices`, `keys check` and `doctor` call the services without charge.
- To see where the video stands:

  ```bash
  uv run "${CLAUDE_PLUGIN_ROOT}/scripts/explainer-videos.py" spend <slug>
  ```

Never call a paid service any other way (a script of your own, a web page): it would bypass the ledger and the cap.

## Estimating, for the plan

Prices live in one place, the plugin's `${CLAUDE_PLUGIN_ROOT}/scripts/explainer/prices.py`: read them there,
never from memory. Then:

- **Narration:** the characters of the narration (`narration extract <slug>` writes it out; count the characters of
  the paragraphs) times the price per character. A full pass is the biggest item.
- **Retakes:** add about a third of the narration for retakes (a garbled name, a pace too fast).
- **Voice samples:** a few short lines per language.
- **Pictures and music beds:** one price each; count every candidate, not only the ones you expect to keep.
- **Held back:** keep room for one more full narration pass while the voice or the script may still change, and say
  so in the plan.

The person may be billed less than the list price (a subscription's monthly characters, for example); the ledger
always counts the list price, so the cap is never exceeded in the worst case.

## Discipline

- **Nothing paid before its gate:** samples and takes after the plan's approval, full recording only after the
  voice is picked, pictures and beds as the plan approved them.
- **Samples before a full pass.** A whole recording in a voice the person then rejects can cost as much as
  everything else in the film together.
- **Check before paying again:** a take, picture or bed that exists is never bought twice; a refused call is
  changed before it is retried, not repeated.
- **Stop optional spending** when three quarters of the cap is used, and tell the person what is left.
- **When the person is away** and asked you to carry on, spend only what they named for that time, and list every
  call in `report.md`.
- **Report every round:** what was spent this round, the running total and what is left of the cap.
