---
name: model-terrain-vegetation
description: Use when someone wants a 3D model of real terrain and vegetation from a coordinate or a property outline — a farm, plantation, woodland or rural area (Brazil's crop inventory is built in) — to explore on foot, fly over or ride by bicycle in a web page, film, Blender or Unity. Builds a georeferenced study (terrain OBJ, land-cover, crop and canopy layers, dated imagery, credits) and guides the detailed reconstruction and the page that presents it.
---

# Model terrain and vegetation from a coordinate

Start with WGS84 latitude, longitude and the footprint the camera needs. A 2 km square is the default. Use the imagery date the person wants to reproduce, when they know it.

`${CLAUDE_PLUGIN_ROOT}` below is this plugin's folder: the one holding `skills/`, `scripts/` and `bicycle/`, two folders up from this skill's folder (follow a linked skill folder to its real place first). If your agent does not set the variable, put that folder's path in its place. Every command runs with `uv`, which installs Python and the dependencies on first use.

Write every output into the person's own project folder (for example a Unity or web repository), never into the plugin folder. Keep their coordinates, property outlines, owner names and renders there too: they are the person's project, not part of this plugin.

For a property outline, an interactive landscape, a bicycle ride or a matched fly-by, read `references/geolocation-to-landscape.md` before you plan. The baseline command takes a centre and a width. For a supplied outline, choose a square that covers the whole projected outline and the area the visitor will travel, then clip the parcel separately.

Open the point in Google Maps satellite view or Google Earth for orientation, and come back to the same field, woodland edge or landmark after building. The study's `study.json` links both views. Google's guidelines cover reuse of Earth output in 3D reconstruction: https://about.google/brand-resource-center/products-and-services/geo-guidelines/

## 1. Build the baseline study

Each run needs a new output folder.

```sh
uv run "${CLAUDE_PLUGIN_ROOT}/scripts/terrain-3d.py" region 45 6 alpine-study --imagery-date 2025-08-31
uv run "${CLAUDE_PLUGIN_ROOT}/scripts/terrain-3d.py" region -21.37 -45.51 coffee-study --width-m 4000 --brazil-2021
uv run "${CLAUDE_PLUGIN_ROOT}/scripts/terrain-3d.py" region --help
```

The second example is a public town in a Brazilian coffee region; replace it with the person's own point.

The baseline uses Copernicus GLO-30 surface elevation, ESA WorldCover 2021 and the WRI/Meta canopy-height estimates wherever they exist. It also searches the 90 days before the imagery date (today by default) for a Sentinel-2 scene that is at least 98% clear inside the footprint. Read the actual acquisition date and the terrain-shadow fraction in `study.json`.

- **Finer imagery.** Pass `--imagery` with a georeferenced 8-bit RGB GeoTIFF or COG (file or URL) and `--imagery-credit` with its provider, acquisition date, licence and source. It replaces the automatic search.
- **No imagery or no canopy.** `--class-only` leaves optical imagery out; `--no-canopy` leaves canopy heights out.
- **Brazil.** `--brazil-2021` adds MapBiomas Collection 7.1 (2021) to tell coffee, sugarcane, planted forest and other uses apart.
- **Another region's inventory.** Pass `--land-use <raster> --land-use-legend <legend.json> --land-use-credit "<provider, date, licence, source>"`. The raster is single-band, unsigned 8-bit classes. Each JSON key is a source pixel value and each value a study class name, for example `{"46": "coffee", "20": "sugarcane", "9": "planted_forest"}` with MapBiomas codes. Use the provider's real codebook. Unmapped pixels keep the global cover. Choose one inventory: `--brazil-2021` or `--land-use`.
- **Size.** `--width-m` (up to 20 000) and `--cell-m` (20 by default) must give 2 to 500 cells across.

Check source dates, class counts, missing elevation and the canopy status before you describe the area to the person.

## 2. Read what it made

Open `terrain.obj` with the `terrain.mtl` and `optical.jpg` beside it. Y is up and north is along −Z. The height and land-use GeoTIFFs share one projected, north-up extent; the finer canopy and optical GeoTIFFs share the same edges. `study.json` records the coordinate frame, the local vertical origin, sources, credits, observations and file hashes.

The OBJ carries simplified crowns and hedges at the land-cover sampling scale. Canopy estimates set the height of woody proxies and separate short vegetation from tall trees. GLO-30 measures the surface, so canopy and roofs are in it. The baseline is a starting point; a detailed scene for a film, a page or a game engine is built on top of it.

## 3. Go further for a detailed recreation

- Compare matched viewpoints in a Google Earth Studio video or the Google Maps view of the coordinate. Look for field edges, regular hedges, forest corridors, bare headlands and open grass. Use that comparison for visual review only; derive textures, boundaries and placements from licensed spatial layers.
- Check source dates. Where woody cover and a dated crop inventory disagree, compare independent optical imagery. Record confirmed land use apart from crop-like form: a green canopy, NDVI or a municipal crop statistic alone cannot identify coffee. Keep mixed agricultural mosaics and unresolved woody cover distinguishable.
- Look for open orthophotos or finer satellite data. In Brazil, query INPE's CBERS-4A WPM fused 2 m RGB collection (https://data.inpe.br/bdc/stac/v1/collections/CB4A-WPM-PCA-FUSED-1) by footprint and date, and state orthophoto portals. Read a bounded COG window and check alignment, nodata, clouds and whether rows really resolve. A row bearing can be visible even when single plants cannot be separated; use an inferred spacing when it is below the sensor's resolving power, and say so.
- Use nearest-neighbour reprojection for classes and continuous interpolation for heights and reflectance. Keep roads, water, buildings and farm clearings out of planting. Feed the same class and row layout to far-field ground materials and near-field geometry.
- Inspect a terrain render on the approach, over the site and on the return when there is a route. Report dated crop and tree conflicts, missing evidence, and inferred spacing or height. Deliver the source credits with every exported model (`study.json` ▸ `credits`, and the plugin's `CREDITS.md`).

## 4. Present it in a page

For a web page where the visitor orbits, walks, flies or rides, follow the page section of `references/geolocation-to-landscape.md`. The bicycle is a ready module: copy it into the page folder and run its checks.

```sh
uv run "${CLAUDE_PLUGIN_ROOT}/scripts/terrain-3d.py" bicycle copy <page folder>
uv run "${CLAUDE_PLUGIN_ROOT}/scripts/terrain-3d.py" bicycle test
```

Its guide is `bicycle/README.md` in the plugin folder, and the physics behind it `bicycle/DYNAMICS.md`.
