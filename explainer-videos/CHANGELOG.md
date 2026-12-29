# Changelog

## 0.2.2

- Security: the engine runs Remotion 4.0.551, which asks for the fixed `ws` (8.23.0, high) and `semver` (7.8.6,
  medium) itself. `cross-spawn` 7.1.2 (critical, Windows only), `postcss-selector-parser` 7.2.1 and `terser` 5.51.4
  (medium) move past their advisories. `doctor` updates the engine on its next run.

## 0.2.1

- Windows: the checks name a scene file with forward slashes (`scenes/S01.tsx:2`), as on macOS.

## 0.2.0

- Every finished film gets its own folder in the results folder, with everything about it inside under the same
  names every time: `<date>_<language>_<voice>[_<tag>]/` (for example `2026-12-08_pt-BR_Lucas_casual/`) holding
  `video.mp4`, `video.music.mp4`, `captions.srt`, `captions.vtt`, `description.txt`, `pinned-comment.txt`,
  `thumbnail.jpg` (then `thumbnail-b.jpg` … in `thumbs.tsx`'s order) and `youtube/` (the copy page, the previews,
  `earlier-thumbs/`). The date is the final render's local date; the voice is the narrator's name; the tag is an
  optional short word. A language's own voice name and tag go in `video.yaml` under `films:`; `render … final`
  refuses when a language's takes were recorded with another voice and no name is given.
- A final rendered on a later day starts a new folder and leaves the earlier ones alone; on the same day it goes to
  the same folder and refuses to overwrite the published film unless `--replace`, as before. `render … music`,
  `audio` and `sheets`, `youtube …`, the notes page, `transcribe-film` and `measure` find the newest folder of the
  language (with its voice and tag) that holds the film they need. `--as` names stay inside the folder.
- `where <slug>` prints each language's newest film folder; `measure <slug>` and `transcribe-film <slug>` default to
  the newest finished film.
- Videos made before 0.2.0 keep working in their flat layout (`<slug>[.<lang>].mp4`, `youtube/`). `tidy <slug>`
  lists the moves into film folders, and `tidy <slug> --apply` makes them: moves only, never over an existing
  file, logged in `MOVES.md`.

## 0.1.2

- Publishing is safer: the overwrite guard checks where a film lands, not only whether a name was given; refusals
  for `render … audio` and `render … music` point to the rename steps or `--replace`; a leftover `.part` claim from
  a stopped run names the file to delete; on Windows a film open in another program gives a one-line error.
- Many small fixes from the 0.1.0 reviews across the workspace, keys, checks, timeline, cues, narration, finish,
  engine tools, doctor, Commons, Blender, notes page and YouTube package; `spend.md.lock` is in the template
  `.gitignore`. A thumbnail that is not 16:9 is refused; earlier thumbnails move to `youtube/earlier-thumbs/`.

## 0.1.1

- Windows: the commands print UTF-8 whatever the system code page, so a folder with an accent ("Vídeos") reaches
  Claude Code readable instead of as bytes it cannot decode. Output is line-buffered, so a background run's progress
  shows as it is printed.

## 0.1.0

- Plugin skeleton: packaging and repo files.
- Video engine (Remotion 4.0.540) with the `@ev/kit` scene kit; `doctor` checks the tools and installs the
  engine; `typecheck`, `studio`, `stills` and `strings check` build a video.
