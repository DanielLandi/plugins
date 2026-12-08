# Evidence and the site frame

Two kinds of evidence, used in this order: **map data for geometry** (where things are)
and **images and documents for appearance** (what they look like). Never place
buildings from pixels of a map screenshot: scale estimates from a screenshot are off by
tens of metres.

## Map data from OpenStreetMap

Fetch a snapshot through a public Overpass endpoint (for example
`https://overpass-api.de/api/interpreter`), respecting its usage limits, with a
descriptive client name in the `User-Agent`. Start from a bounding box a little wider
than the agreed scope and check it on a map before treating it as final. A starting
query (south, west, north, east in degrees):

```text
[out:json][timeout:90];
(
  way["highway"](S,W,N,E);
  way["building"](S,W,N,E);  relation["building"](S,W,N,E);
  way["leisure"](S,W,N,E);   way["landuse"](S,W,N,E);
  way["amenity"](S,W,N,E);   node["amenity"](S,W,N,E);
  way["barrier"](S,W,N,E);   node["natural"="tree"](S,W,N,E);
);
out body geom;
```

`out body geom` puts coordinates on every way. Keep the raw reply, the query and the
fetch time beside the project; derive cleaned files from it with a script, and never
let a re-fetch silently replace the snapshot a model was built from. Multipolygon
relations may arrive as unordered member ways: stitch them by matching end
coordinates and fail loudly on a ring that does not close. Map data is © OpenStreetMap
contributors under the ODbL; credit it wherever the result is shown.

What the map usually gives: street centre-lines with names and one-way tags, block and
square outlines, footways, garden beds, fountains, some building footprints and
sometimes `building:levels` or `height`. What it rarely gives: heights, roof shapes,
lot divisions between unmapped buildings, kerb lines, street furniture.

## The site frame

Work in metres with `+z` up. Choose the frame once and keep it:

- **From the main building's footprint.** Origin at the footprint's centroid; one axis
  along its principal direction (for an elongated building, the longest pair of
  parallel edges). Elements of the building are then axis-aligned, which keeps the
  building's own scripts simple.
- **From an address and a street.** Origin at the geocoded address; `+x` along the
  compass bearing of the street it faces, `+y` into the block. Suits a site whose
  interest is a street front rather than one large building.

For a site up to a few kilometres across, a local equirectangular projection is
accurate enough (R = 6 378 137 m, lon0/lat0 = the origin, θ = the frame's rotation):

```text
east  = R · radians(lon − lon0) · cos(radians(lat0))
north = R · radians(lat − lat0)
x =  cos θ · north − sin θ · east
y = −sin θ · north − cos θ · east      (one convention: +x north, −y east, when θ = 0)
```

Implement the inverse too, and test the pair round-trips. Write the frame (origin,
rotation, axis convention) into a small data file every script reads; never repeat the
numbers in several scripts. Then check the frame: project three or four recognisable
intersections and compare them with the map before placing a single facade.

**Map layers disagree by metres.** A building footprint can be traced a few degrees
askew of the streets around it, and a garden's paths can sit several metres off where
an aerial photograph puts them. When the user provides an aerial or a site plan,
measure it against two street centre-lines to get its scale and compare. Decide which
source wins for each layer, keep the scene consistent with itself, and record the
decision and the residual offset. Straightening a building onto the street grid by a
small rotation, when every photograph shows it parallel, is a legitimate call; write
down the angle.

## Street-level imagery

Street-level panoramas give facades, signs, colours, storeys and ground-floor use.
Derive every camera point from the map (a point on the street centre-line opposite the
front), never from a guess:

- Google Maps:
  `https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=LAT,LON&heading=H&pitch=P&fov=F`
  (heading in degrees clockwise from north). The older
  `https://www.google.com/maps?layer=c&cbll=LAT,LON&cbp=12,H,0,0,0` form also opens the
  nearest panorama. The viewer snaps to the nearest panorama on **any** street, so keep
  points within about 10 m of the intended street.
- Openly licensed alternatives where coverage exists: Mapillary and KartaView.

Working rules that save time:

- In a narrow street a straight-on view shows only a few metres of wall. Take two
  obliques per point, heading ± 45° from the facade normal, which read the row receding
  both ways.
- The address card or caption shows where the viewer actually landed and the capture
  date; use it to confirm the house number and record the date.
- A point that resolves to a user photosphere or a shop interior is not a street view:
  move 8–20 m along the street and retry. Do not model from an interior.
- Batch a few points at a time when driving a browser; large batches drop images.
- Panoramas of the far side of a street are mirrored relative to the lot order along
  the block; record the reading direction with each capture.

Record each front as a list of lots, in the order the front line runs: estimated
width, storeys, wall colour, roof (parapet or pitched, material), ground-floor use
(shop glazing, garage, door, fence and setback), signs and their colours, and anything
distinctive (balcony, arches, awning, louvres, gate, oculus).

## Public photographs and documents

- **Wikimedia Commons** for close views of landmarks. List files with
  `https://commons.wikimedia.org/w/api.php?action=query&list=search&srsearch=TERMS&srnamespace=6&format=json`;
  download with `https://commons.wikimedia.org/wiki/Special:FilePath/FILE_NAME?width=1800`
  and a descriptive `User-Agent`. Each file carries its own licence and author.
- **Heritage inventories, municipal plans, tourism pages and historical photographs**
  give dates, names, architects and sometimes drawn elevations. A low-resolution
  elevation drawing still gives usable ratios (tower height to nave width) even when
  its dimensions are illegible. If a source cannot be downloaded, say so; do not claim
  to have used it.
- **Photographs the user supplies** (an aerial, their own snapshots) are references.
  Ask before using any of them as a texture or publishing them.

Crop and zoom: a detail is often wrong for a long time because nobody cropped the photo
(a column order, a capital, the shape of a cartouche). Inspect the image itself, not a
thumbnail. Photographs from different years do not establish one historical moment.

## Elevation

On flat ground a single plane at `z = 0` is enough; say that the site was treated as
flat. On a slope, take heights from the best public elevation model available: global
models (about 30 m cells) give the trend of a hill but not a single block, while
national lidar products (often 1–2 m) can. Drape roads and paths on the terrain, set
each building's floor at a chosen point of its footprint (usually the street entrance)
and absorb the difference with a plinth or retaining wall seen in the photographs.

## The source ledger

Keep one machine-readable file with an entry per source:

```json
{"id": "photo:front", "url": "https://…", "accessed_at": "2026-01-01T00:00:00Z",
 "capture_date": "2009", "sha256": "…", "role": "reference",
 "licence": "CC BY-SA 3.0", "attribution": "author as shown on the source page",
 "texture_use": false, "note": "east facade, morning light"}
```

`role` is `reference` (observation only) or `texture` (pixels used in the model). Only
licensed or newly made images may have `texture_use: true` in anything distributed:
CC0 surface scans (for example Poly Haven), the user's own photographs with their
permission, or images drawn for the model. Street-level panorama pixels are
references only: redraw shop signs and logos rather than cropping them. Keep
attribution and share-alike obligations with every published render or model, and
keep the local copies of reference-only images out of anything published.
