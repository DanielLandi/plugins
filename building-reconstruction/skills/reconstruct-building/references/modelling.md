# Modelling patterns

Facts and patterns from earlier reconstructions. Each item cost real time once.

## Scene structure and speed

- **Split the generator into modules** along the work: a helper library (materials,
  primitives, facade elements), the main building, the ground and landscape, the
  surroundings, rendering, export. Create only the modules the task needs. A `--stage`
  argument (frame, massing, building, landscape, surroundings, complete) lets a build
  stop early for a check.
- **Build meshes directly** with `bmesh` or from vertex lists, link them to a
  collection, and bake scale into the vertices. `bpy.ops` primitives and
  `transform_apply` re-evaluate the whole scene on every call: thousands of them in a
  loop take tens of minutes where `bmesh` takes seconds. Share mesh data or instance
  repeated props (trees, lamps, benches, cars).
- **Remove in one call.** Deleting objects one by one over a large scene is slow;
  `bpy.data.batch_remove(...)` clears the same set in a fraction of a second.
- **Own what you build.** Put generated objects in named collections and tag them
  (a custom property naming the generator). Clear only tagged objects before a
  rebuild, and refuse to run if an untagged object has a name the generator is about to
  use.
- **Stable names.** Blender renames duplicates with numeric suffixes, which change
  between runs once a name is reused often. Derive names from the data (lot id,
  coordinates) so two builds produce the same scene and the same vertex digest.
- **Long calls.** An MCP call that runs past its timeout loses its reply while Blender
  keeps working, and queued calls time out behind it. Build in one call, render in
  another, render checks at reduced resolution, and save before any big rebuild. If
  Blender hangs, stop it, reopen the saved file and rebuild from the scripts.
- Wrap MCP-executed code so it prints the traceback; often only standard output
  comes back.

## Ground, streets and blocks

- Roads are ribbons along the centre-lines. Sidewalks are solid slabs a little above
  the asphalt (about 15 cm) with a kerb whose faces do not coincide with the slab's;
  coincident faces flicker.
- Offset copies of a centre-line run straight across every crossing street. Cut
  sidewalks, kerbs and paths where they enter another carriageway, put pedestrian
  crossings just outside the junction, and pull square and lawn outlines back from
  the carriageway if the map lets them overlap it.
- **Blocks are the faces of the street graph.** Build the planar graph of the street
  centre-lines; its faces are the city blocks. Number blocks by rings outward from the
  main site (ring 0 holds the site, ring 1 every block sharing a street with it, and
  so on) and grow the model one ring at a time.
- **Frontages are the unit of survey.** For each side of a block keep the street name,
  the centre-line, the building line (offset from the centre-line by half the road
  plus the sidewalk), the inward normal and camera points facing it. Trim each front
  line where it comes within a sidewalk's width of a crossing street, and start it a
  corner gap in from the block corner so the four sides of a block do not stack lots
  into the same corner. A lot that appears to stand in a road usually means an
  untrimmed front line.
- Keep a ledger of fronts (pending, surveyed, modelled) so the loop can resume at any
  point and an agent never has to ask which front is next.
- A low-detail horizon (simple masses along mapped roads beyond the surveyed rings,
  clumps of trees) stops the model ending at a cliff edge in wide views.

## Lots as data

- Store each front's lots as structured data: id, relative width, storeys, colour,
  roof, ground-floor type, signs, notes, source capture. A generic lot builder turns
  most entries into geometry; write a bespoke builder only for a lot the generic one
  cannot express.
- Widths are estimates: scale the row so it fits the trimmed front line, keeping the
  relative widths. A builder must place its parts from the lot's actual width, never
  from fixed offsets, because the scaled lot can be narrower than its estimate.
- Give every lot a local frame: `u` along the front, `v` into the lot (negative toward
  the street), `z` up. Derive the outward normal from the front line's real direction,
  not from a world axis: front lines a few degrees off the axes otherwise skew signs
  and text into their walls. Let `u` follow the reading direction of the photograph so
  builders can be written as seen from the street, and flip it for mirrored fronts.
- Fail the build when a lot's part has negative size or reaches past the lot's side
  lines by more than a small tolerance.

## Massing

- Extrude footprints as polygons. A non-rectangular plan (a rounded corner, a
  chamfer, a curved apse) is a polygon with arc points, not a box with a cylinder
  set into it.
- Estimate heights from storey counts (about 3 m a storey for houses, more for
  ground-floor shops and public buildings), from features of known size (doors,
  steps, people) and from drawn elevations. Two independent reconstructions of the
  same building can disagree on tower height by metres: record the estimate and its
  basis.
- Check the massing from overhead against the map and from street level against one
  photograph whose camera position you know, before any detail.

## Facades

- List the facade top to bottom from a close photograph: parapet or cornice, upper
  windows (shutters, balconies, arches), sign band, awning, ground floor (glazing,
  door position, plinth), attachments (air-conditioning units, house numbers, posts,
  gates, cables), colours.
- Build each element at the origin facing one fixed direction, then rotate and move
  it onto its wall. Openings, doors, pilasters and signs then work on walls facing any
  direction.
- Recess glass behind a frame that stands slightly proud of the wall; windows standing
  proud of the wall look wrong.
- Build symmetric architecture in loops over both sides so towers and wings get the
  same detail.
- Offset signs and panels a centimetre or two off the wall to avoid flicker, and make
  sure no 3D element hides a sign.
- Half-cylinders and arch rings are safer built from explicit vertices than by
  deleting half of a cylinder, which also deletes its caps.
- Discs with many smooth-shaded segments render as shallow domes; keep flat discs
  (portholes, plaques) to about 20 segments.
- Art and statues: an abstract or simplified version is honest; do not imply an exact
  reproduction of artwork the evidence cannot show.

## Roofs

- A hipped roof over a rectangle is simple; over an arbitrary plan, lift every eave
  point to its own point on a ridge line so the hips follow the plan.
- Flat roofs get a parapet and coping; pitched roofs an overhang, fascia and gutter
  where the views see them; domes a drum, ribs and lantern as observed.
- Individual tiles or roof caps are for close views; check their normals face up.
- Roofs no photograph shows are estimates; keep them plain.

## Materials

- Use image-based PBR sets (CC0 scans) at physical scale, with roughness and normal
  maps where the views are close. Object-space box projection needs no UVs while
  authoring, but export needs real UVs.
- Retint a texture by desaturating it and multiplying by the target colour over its
  mean luminance, rather than mixing colours.
- Patterns that depend on orientation (bricks, grids) degrade into stripes on walls
  facing other directions; use orientation-independent patterns or real UVs.
- Judge colour in a render under the scene's light, not by the RGB numbers. A facade
  facing away from the sun sits in shade all day; compare it with another render, not
  with a sunlit photograph.
- A grey viewport is not a broken model: solid shading ignores shader nodes. Set each
  material's viewport colour, or use Material Preview.
- A `Standard` view transform keeps pale plaster pale at modest exposure; check which
  transform suits the scene.

## Planting, water and props

- A tree is a trunk with a canopy. A canopy alone is a floating ball, which goes
  unnoticed behind rooflines and is obvious over an open field.
- Place planting after the paths are known and check each plant's full radius
  (crown plus path half-width) against the mapped paths.
- Water is a thin surface inside a rim; a solid basin polygon buries it.
- Library models (vehicles, people, trees) arrive with arbitrary origins, scales and
  facing: wrap each in an empty at its base centre, record its yaw and height, and
  check which end is the front. Static figures are often in a T-pose; look before
  using them.
- Parked vehicles follow the one-way direction of their street, keep realistic gaps,
  and never overlap.

## Cameras and light

- Raise the camera's far clip distance to at least 1 000 m for site views; the
  default clips distant domes and towers.
- A useful street view: camera on the road centre-line, opposite the front, at 1.7 m
  (pedestrian) to 6 m (overview), lens about 32 mm, looking along the row.
- Keep a fixed set of named viewpoints (aerial, each facade, a street per front, a
  garden or square view) and re-render the same set after each pass so changes are
  comparable.
- A camera placed near a tree can end up inside it; if a render is a wall of bark,
  move the camera before suspecting the build.
- For a camera path, check every position against the expanded bounds of nearby
  objects (planting included) and limit pan speed.

## Export

- Exported one object per mesh, a large scene is one draw call per object, which
  stalls a phone long before its GPU is busy. Regroup by material and spatial tile.
- glTF clamps base-colour factors to 0–1 and has no equivalent for many shader nodes;
  bake or replace them, and check alpha and double-sidedness per material (thin
  leaves need both faces; solid walls do not).
- Drop or clip a huge ground plane, and keep it from sharing a plane with paving.
- Large extents with centimetre-separated surfaces need enough position precision in
  compression and a logarithmic depth buffer in the viewer.
- Version the asset URL so a browser cache cannot keep serving an old model.
