# From a geolocation to an explorable 3D landscape

Start with a coordinate and an intended view. Aerial imagery can place a roof or establish a planting direction. A visitor riding past that roof also needs a believable doorway, room to turn, visible gaps between plants and a ground surface that matches the wheels. Build both views in one geographic frame.

## Start a study

Run the baseline with latitude first, longitude second and a new output folder inside the person's project. This example asks for a 1.6 km square, 10 m cells, imagery up to 31 August 2025 and the Brazilian crop inventory. Replace the point, date and extent with the person's own, and use `--brazil-2021` only where it covers the site.

```sh
uv run "${CLAUDE_PLUGIN_ROOT}/scripts/terrain-3d.py" region -21.37 -45.51 gis --width-m 1600 --cell-m 10 --imagery-date 2025-08-31 --brazil-2021
```

Open `terrain.obj` with its MTL and optical texture, then read `study.json` for the real acquisition date, source URLs, vertical origin, missing cells and class counts. The result is a terrain and vegetation baseline. Buildings, planting rows, flights and web exports are project work built on it, in the person's project folder.

## Decide what the model covers

| Question | What to decide | Check |
| --- | --- | --- |
| What outlines the property? | A supplied KML or GeoJSON outline, kept as received, with its provenance. Official listings and a drawn outline often disagree on area. | Validate closure, holes and concavity. Compute area in a local metric projection. Write down every disagreement before you attribute buildings to the parcel. |
| Where does close-up detail matter? | A full-parcel export that follows the outline, and a separate square around the farm and its surroundings. | Compare the exported triangles with the original polygon: the whole outline, narrow tips and neighbouring facilities. |
| How far can the visitor go or see? | A riding or walking extent larger than the property, and a wider landscape for the horizon. | Set the playable extent from speed, stopping distance and destinations. Place the visual horizon for the longest sightline. Keep both apart from the cadastral overlay. |

Project every input into one metric frame before meshing: the study uses the UTM zone of its centre and records it in `study.json`, with the local vertical origin. Blender usually works with +X east and +Y grid north; a browser scene with +X east and −Z grid north. After every export, check two recognisable features in different parts of the image to catch a flipped texture or a double axis conversion.

## Read the land before planting it

1. **Relief.** Keep the native spacing and datum in the manifest. GLO-30 is a surface model and can include roofs and canopy. Interpolating it onto a 10 m grid makes a smoother mesh, but the real observation spacing stays about 30 m. Use the same triangle interpolation for wheel support and rendered ground. Where a detailed inner terrain meets a coarser context, blend height offsets on the outer side so the inner terrain stays fixed.
2. **Image and land cover.** Choose an optical scene with local cloud, shadow and nodata checks. A 2 m image can resolve row direction and some roofs; a near-date Sentinel-2 scene gives colour reference and regional coverage. Reproject classes with nearest-neighbour sampling and keep height and reflectance continuous. Carry the imagery dates beside the dates of the crop inventory and the canopy estimate.
3. **Plantations.** Look at each field for visible row orientation, breaks and headlands. Crop identity, plant spacing and row direction have different evidence: record them separately. Place single plants along the accepted rows with varied branches, crown gaps, leaves and understory. Use the same stations for near geometry and the distant field pattern so rows stay aligned as the camera approaches.
4. **Woodland and lanes.** Use land cover, canopy heights and optical evidence together. Remove road corridors, yards, water and building footprints before placing trees. Check the lane at rider eye height for floating trunks and blocked views. In the outer landscape, use instanced trees and shrubs, and drive wind from each instance's world position so distant groves move in their own terrain frame.

## Reconstruct facilities at the confidence the sources allow

Compare dated aerials in matching windows. Give each footprint a stable ID and record the observed roof outline, orientation, access, image date and condition. Keep modelled wall heights, door layouts, fittings and possible uses identifiable as interpretations. Where a roof is clear in an older survey but uncertain now, show that uncertainty (for example a low remnant) rather than a confident building.

A roof footprint is enough to exclude planting. An open shed the visitor can ride into needs real geometry: extract the slab, thresholds and wall segments from the finished mesh, then test a rider through every opening, checking head and side clearance, and reversing back out. Measure each building from its own model.

## Present the same place in several views

- **Models.** Keep an editable model and a smaller web export. Check that the browser loads the compressed asset and its decoder. Decode representative textures and video frames from the assembled page: a valid file name can still hold a Git LFS pointer or the wrong image.
- **Camera path.** Store one geographic camera path with timestamps, altitude convention, heading and field of view, and reuse it for the model film and the imagery comparison. Compare landmarks at matching frames and keep attribution on each film. A Google Earth Studio project is a camera handoff; label the comparison with the imagery actually rendered.
- **Seams.** Check that the detailed mesh and the player height agree on both sides of each seam. Ride across the old boundaries, turn round and come back to the buildings. Check the horizon from a ridge, not only from the overview.
- **The page.** Let the opening view show the property at once, in Orbit. Offer landform and facility viewpoints in a location menu. For a ride, start on a clear lane, keep any practice ramp opt-in, and let a phone rider steer, brake and back away from a wall (the plugin's bicycle does this: `bicycle/README.md`). If the page has two languages, check both after the model loads. Put the data credits from `study.json` on the page.
- **What stays private.** A public page needs only the compressed models, the films, the credits and the texts you choose. Keep the outline file, raw rasters, observation notes and review images in the local project unless the person decides to publish them.
