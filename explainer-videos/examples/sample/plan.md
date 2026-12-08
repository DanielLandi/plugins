# Plan: Why the sky is blue

One palette for the film (in `theme.ts` and the Blender shot): deep space black, a clear-sky blue, sunlight white,
a warm sunset orange, and one accent per colour of light (red, blue, violet).

## Scenes
| Scene | Title | Visual | Assets | Seconds |
|---|---|---|---|---|
| 1 | White light, blue sky | Hook, full frame and moving: a slow push-in on a clear blue sky; a quick cut to the thin blue line of the atmosphere seen from orbit with black space above; back to the sky, with faint drawn arrows of light arriving from every part of it. Commons pictures, Remotion arrows and cuts. | Commons `File:Clear blue sky in October.jpg` (CC0); Commons `File:ISS-51 Moon, Earth's limb and the thin blue atmosphere.jpg` (public domain); generated `sky-gazer` as the foreground layer of the push-in | 16 |
| 2 | Air that prefers blue | The Blender shot: a beam of white sunlight crossing a slab of air, blue scattering out sideways along its length, the beam leaving the far side faintly yellow (8 s, slow camera drift). Then Remotion drawings: two molecules labelled nitrogen and oxygen; a red wave (750 nm) and a blue-violet wave (400 nm); the label 1/λ⁴ and a bar that grows ×16 as a wave's length halves; the caption "Lord Rayleigh, 1871". | Blender clip `slab` (fallback: the same beam drawn in 2D, Remotion); Remotion drawings | 24 |
| 3 | Why not violet, and why sunsets are red | Remotion bar chart of scattered light by colour, violet tallest, then two overlays dim it ("less in sunlight", "eye less sensitive") until blue is brightest. Then a sunset photograph with a slow push-in, and a drawn Earth with the short noon path and the long sunset path through the air. | Commons sunset: `File:Grand Canyon South Rim at Sunset.jpg` (CC0), or `File:Juan Griego Sunset.jpg` (CC0) if the first has no low Sun in frame; generated `low-sun` only if neither works | 22 |

Total about 62 seconds: the narration's 160 words at the style's pace (about 58 s) plus the holds.

## Pictures
- sky-gazer: a person lying on summer grass seen from behind and slightly above, looking up at a cloudless deep blue sky that fills most of the frame, wide shot, midday light, no face visible
- low-sun: the Sun just above a flat sea horizon at sunset, the sky orange and red near the Sun fading to pale blue overhead, wide shot
style: realistic photograph, natural colours, 16:9, no text

## Cost estimate
Prices from the plugin's `prices.py` (ElevenLabs US$0.30 per 1,000 characters, a Gemini picture US$0.07, a Lyria
bed US$0.08), each call rounded up to the cent as the ledger counts it. Narration from `narration extract`: scene 1
230 characters, scene 2 322, scene 3 281 (833 in all).

| Item | Estimate (USD) |
|---|---|
| Voice samples: three voices on the opening line (110 characters, US$0.04 each) | 0.12 |
| Narration: one take per scene (0.07 + 0.10 + 0.09) | 0.26 |
| Retakes: one per scene in reserve | 0.26 |
| Held back: one more full pass while the voice or the script may still change | 0.26 |
| Generated pictures: `sky-gazer`, and `low-sun` only if no Commons sunset works, plus one retake each (4 × 0.07) | 0.28 |
| Music: one Lyria bed, plus one alternative if the first does not suit (2 × 0.08) | 0.16 |
| Blender shot, Commons pictures, Remotion drawings, transcription | 0.00 |
| **Total, worst case** | **1.34** |
| **Left of the US$3.00 cap** | **1.66** |

## Open choices (default taken)
- Blender shot: one shot only (the slab of air); the 2D drawing stands in if it fails.
- Hook foreground: the generated `sky-gazer` picture; without it the push-in is the Commons sky alone (saves US$0.07).
- Music: one bed as a second version of the film; the main film stays voice only.
