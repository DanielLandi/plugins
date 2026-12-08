# Changelog

## 0.1.1

- Windows: the commands print UTF-8 whatever the system code page, so a folder with an accent ("Vídeos") reaches
  Claude Code readable instead of as bytes it cannot decode. Output is line-buffered, so a background run's progress
  shows as it is printed.

## 0.1.0

- Plugin skeleton: packaging and repo files.
- Video engine (Remotion 4.0.540) with the `@ev/kit` scene kit; `doctor` checks the tools and installs the
  engine; `typecheck`, `studio`, `stills` and `strings check` build a video.
