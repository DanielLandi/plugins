# Daniel Landi's agent plugins

| Plugin | What it does |
|---|---|
| [`building-reconstruction`](./building-reconstruction) | Reconstructs a real building and its surroundings in Blender from maps and photographs with a scripted workflow; the Igreja Matriz de Batatais is its worked example. Supports Claude Code and Codex. Start with its [README](./building-reconstruction/README.md). |
| [`music-video`](./music-video) | Turns a theme into a finished music video: lyrics, a song from your own Suno account, word timings, and a code-rendered 2D/3D video. Start with its [README](./music-video/README.md). |
| [`explainer-videos`](./explainer-videos) | Turns a topic into a narrated explainer video: research, script, narration, real assets and a code-rendered video, in one or more languages. Start with its [README](./explainer-videos/README.md). |
| [`terrain-3d`](./terrain-3d) | Builds a 3D terrain and vegetation model of a rural area from a coordinate (Brazil's crop inventory built in), with a portable bicycle simulation for the page that presents it. Supports Claude Code and Codex. Start with its [README](./terrain-3d/README.md). |

Videos made with `music-video` and `explainer-videos` are linked from the "Made with this plugin" section of
each one's README.

Install in Claude Code:

```
/plugin marketplace add DanielLandi/plugins
/plugin install music-video@daniellandi
/plugin install explainer-videos@daniellandi
/plugin install building-reconstruction@daniellandi
/plugin install terrain-3d@daniellandi
```

## Spin-off: slide2video

[**slide2video**](https://github.com/slide2video/slide2video-plugin) turns a slide deck into narrated study videos. It
began here as the `lesson-videos` plugin and now has its own repository and website,
[slide2video.com](https://slide2video.com). `lesson-videos` is no longer in this marketplace; to switch, install
slide2video:

```
/plugin marketplace add slide2video/slide2video-plugin
/plugin install slide2video@slide2video
```

Then type `/slide2video:setup` once, and `/slide2video:make` in your deck's folder.
