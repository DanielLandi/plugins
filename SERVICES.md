# External services

> **Update rule:** any change that adds, removes, or re-keys an external
> service must update this file in the same commit/PR.

| Service | Used by | Key | Who pays |
|---|---|---|---|
| ElevenLabs text-to-speech (`api.elevenlabs.io`) | `lv/narrate.py`, `lv/keys.py` | `ELEVENLABS_API_KEY`, supplied by each user in `~/.lesson-videos/keys.env` | the user |
| Microsoft Edge Read Aloud voices, unofficial, via the `edge-tts` package (`speech.platform.bing.com`) | `lv/voices.py` | none (free; default narrator when no ElevenLabs key) | free |
| Gemini API: Veo 3.1 Lite, Lyria 3.5 (`generativelanguage.googleapis.com`) | `lv/clips.py`, `lv/music.py`, `lv/keys.py` | `GEMINI_API_KEY`, optional, same file | the user |
| GitHub Actions | `.github/workflows/ci.yml` | none | free (public repo) |
| Downloads at first run: astral.sh (uv), PyPI, Playwright browser CDN, github.com (static-ffmpeg binaries) | `skills/setup`, `lv/tools.py` | none | free |
| Suno (`suno.com`) | `music-video` skills | none: used only through the user's own signed-in Chrome via Claude in Chrome; no API | the user (their Suno plan) |
| npm registry, Remotion's headless-browser CDN, PyPI and the alignment models' hubs (first run) | `music-video` `doctor`, `align` | none | free |
| slide2video.com (decks come down; videos, captions, stills and timing go up) | `lv/site.py`, `lv/worker.py` (`pair`, `worker`) | a per-Mac device token in the macOS Keychain (service `slide2video`), created by pairing | free (invite-only site run by the maintainer) |
| OpenGameArt (`opengameart.org`), CC0 mirror of pixiv's VRoid β sample avatars | `music-video` `doctor`, `avatars install` (`scripts/musicvideo/avatars.py`); files checked against pinned sha256 | none | free |
| ElevenLabs text-to-speech (`api.elevenlabs.io`) | `explainer-videos/scripts/explainer/…` (narration) | `ELEVENLABS_API_KEY`, supplied by each user in `~/.explainer-videos/keys.env` | the user |
| Gemini API (`generativelanguage.googleapis.com`) | `explainer-videos/scripts/explainer/…` (music, generated images) | `GEMINI_API_KEY`, same file | the user |
| Wikimedia Commons (`commons.wikimedia.org`) | `explainer-videos/scripts/explainer/…` (asset search and download) | none | free |
| Poly Pizza (`poly.pizza`) | source of `music-video/studio/assets/models` (CC0), no runtime use | none | free |
| Public geodata, anonymous HTTPS: Copernicus DEM GLO-30 and ESA WorldCover on AWS S3, Meta/WRI CHMv2 canopy heights (`dataforgood-fb-data.s3.amazonaws.com`), Element 84 Earth Search STAC + Sentinel-2 COGs, MapBiomas ImageServer (`ic.imagery1.arcgis.com`, only with `--brazil-2021`) | `terrain-3d/scripts/model_region.py` (`terrain-3d.py region`) | none | free |

The repo itself holds no keys.

`building-reconstruction` (and its alias `batatais`) is an instruction-only plugin with no runtime service or API
key. Its workflow recommends public OpenStreetMap/Overpass queries, photographic research (street-level imagery such
as Google Street View, Mapillary or KartaView; Wikimedia Commons), public elevation models for sloped sites, and
optional licensed textures from sources such as Poly Haven. The user's agent makes those requests during a
reconstruction; installation only downloads the plugin from GitHub (the `install.sh` scripts fetch its files from
`raw.githubusercontent.com`) and does not contact those services.
