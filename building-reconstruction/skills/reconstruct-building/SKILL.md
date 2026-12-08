---
name: reconstruct-building
description: Reconstruct a real building and its surroundings (block, streets, squares, gardens, nearby frontages) as a scripted Blender model from maps and photographic evidence. Use for a new reconstruction of any building or street, or to add architectural, landscape or rendering detail to one; not for installing Blender, modelling interiors or downloading an existing model.
---

# Reconstruct a building in Blender

Build a new, scripted interpretation of a real place: one main building, the ground
it stands on, and as much of its surroundings as the user wants. OpenStreetMap says
**where** things are; photographs and other documents say **what they look like**;
Python scripts generate **every** object. The worked example, a church with its two
squares and the street fronts around them, is in
[references/example-batatais.md](references/example-batatais.md) (Igreja Matriz de Batatais, Brazil); read it when the
user names that site or wants to see the method applied end to end.

This package holds a method, not a model, generators, photographs or `.blend` files.
Write the generation scripts for the user's site. Do not promise an identical copy,
measured accuracy, a fixed object count or a build time. Interiors are out of scope
unless the user supplies plans for them.

Detail lives in two references; open each at the step that needs it:

- [references/evidence.md](references/evidence.md): map data, the site frame,
  street-level and public photographs, documents, elevation, the source ledger.
- [references/modelling.md](references/modelling.md): scene structure and speed,
  lots and frontages, massing, facades, roofs, materials, ground and planting,
  cameras, and the mistakes that cost time.

## Ground rules

- **The scripts are the model.** Every correction to geometry, materials or placement
  goes into code or its input data, so a rebuild reproduces it. Never fix geometry by
  hand in the viewport; the next rebuild discards it. Delete stray hand-made objects.
- **Evidence before geometry.** Locate from maps, shape from photographs, and write
  down which features were seen and which were inferred. Heights, hidden roofs and
  sides, lot divisions and historical changes are estimates; say so.
- **Observation is not permission.** Looking at a photograph does not license its
  pixels for a texture. Shipped assets use licensed or newly made images.
- **Look at every result.** After each pass render a view, open the image, compare it
  with the evidence and correct the script.

## Set up the working scene

Inspect the project's instructions and existing files first. For a fresh build, create
a project directory and start an empty scene. For an existing scene, keep unrelated
collections and save a new version before rebuilding. Locate the user's Blender
executable; do not assume an install path.

Use background Blender for repeatable builds and renders, or an already configured
Blender MCP connection for interactive inspection. MCP is optional. Do not install an
addon or change the user's agent configuration as a side effect. Only one Blender may
own an MCP port. Split long builds and renders into separate calls, and run work that
exceeds a tool timeout as a background job with a log. A typical command:

```sh
blender -b --factory-startup --python-exit-code 1 -P scripts/build.py -- --stage massing
```

Resolve paths from the script's own location, write outputs to explicit paths, and
seed every random choice. Keep scripts, survey data, the source ledger and a one-line
rebuild command beside the scene.

## Work in passes

Agree the scope first: the main building, how far the surroundings go, and the level
of detail per zone (main building, the street it faces, the next blocks, a low-detail
horizon). Ask what the result is for: stills, a camera tour, a web model, or several.

1. **Evidence.** Fetch and keep a dated map snapshot; collect photographs of every
   face of the main building and of each street front; start the source ledger.
2. **Site frame.** Fix the origin, axes and the projection from longitude/latitude to
   local metres; check it against recognisable intersections before placing anything.
3. **Ground and streets.** Road surfaces, raised sidewalks with kerbs, squares and
   block outlines from the map; a ground plane or terrain. Render from overhead and
   compare with the map before going on.
4. **Massing.** Extrude the main building's footprint into its principal volumes
   (nave, wings, towers, blocks) with estimated heights, and simple boxes for the
   neighbours. Check proportions against a photograph taken from a known point.
5. **Facades.** One face at a time from close photographs: openings, doors, cornices,
   pilasters or columns, balconies, signs, ornament. Build symmetric parts in loops.
6. **Roofs.** Hipped, gabled, flat with parapet, domes; tiles or sheet; ridges and
   gutters at the detail level the views need. Hidden roofs are estimates.
7. **Materials.** Physically scaled PBR surfaces, matched to photographs under the
   same light; glass and metal with their own response.
8. **Landscape.** Paths and beds from the map, trees with trunks, hedges, lawns,
   furniture, lamps, water. Planting never covers mapped paths.
9. **Surroundings.** Street fronts as structured lot data, surveyed one front at a
   time and grown outward ring by ring; a cheap horizon beyond the surveyed area.
10. **Cameras and renders.** Standard viewpoints, a quality render profile if needed,
    and a camera path for a tour.
11. **Export and publish**, only if asked.

After each pass: rebuild from scratch, render the views that pass affects, inspect them
next to the references, fix the script, and save a recoverable checkpoint. Check the
main building, the ground and the surroundings separately as well as together.

## Improve rendering deliberately

Keep a lightweight scene for iteration and a separate quality profile when needed.
Realism comes from silhouette and scale before complexity: rounded edges, recessed
openings, varied leaves and grass, believable roof caps, objects that touch the
ground. Match the sun to the intended time of day. Cycles supplies indirect light and
reflections; inspect low-sample tests before long renders, and check denoising, colour
management, glass, shadows and exposure. Procedural complexity alone makes a model
neither accurate nor realistic.

For a camera tour, author a continuous path and target track, test low-resolution
keyframes and a preview, check the camera never passes through planting or walls,
then render the agreed length and resolution. Encode a browser-friendly MP4 with
fast-start metadata and supply a poster frame.

## Export and verify

Export from a saved copy in background Blender; never modify the authoring file. Web
glTF cannot carry Blender's procedural nodes or object-space projections: provide UVs
and baked or image-based materials, check alpha and back-face culling per material,
group meshes by material and spatial tile to limit draw calls, and use compression and
texture-size limits suited to the target device. Avoid coplanar duplicate surfaces.
Open the exported file in a browser and look at it.

Before calling the work done:

- two clean rebuilds give the same object count, triangle count and vertex digest;
- every generated mesh has a material, finite coordinates and (for export) UVs;
- the generator touched only objects it owns;
- no part of a lot reaches past its neighbours; nothing stands in a road;
- trees are rooted, water is visible, openings are recessed, no surfaces flicker;
- the final views were rendered and inspected against the references.

Report the evidence used, the approximations made, the reproduction commands and the
output paths. If publishing is requested, check the delivered pages, model loading,
attribution and video seeking, and keep the credits beside the media. Never publish
private project files or captured street-level imagery as part of the result.
