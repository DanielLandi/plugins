# Changelog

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
