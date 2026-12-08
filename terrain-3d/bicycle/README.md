# A bicycle for another landscape

Copy these modules into a JavaScript project. The physics runs in Node or a browser with a terrain-height function as its only required input. The rider and touch controls are optional. The plugin copies the three modules (`cycle-physics.js`, `cyclist.js`, `thumbstick.js`) into a page folder, runs the example (one rider on a descent, level ground and a climb) and runs the tests. None of them installs dependencies; they need Node 20 or newer.

```sh
uv run "${CLAUDE_PLUGIN_ROOT}/scripts/terrain-3d.py" bicycle copy <page folder>
uv run "${CLAUDE_PLUGIN_ROOT}/scripts/terrain-3d.py" bicycle example
uv run "${CLAUDE_PLUGIN_ROOT}/scripts/terrain-3d.py" bicycle test
```

From this folder, `npm run example` and `npm test` do the same.

## Connect a world

```js
import { createBikePhysics } from './cycle-physics.js';

const height = (x, z) => 0.03 * z; // metres above the local origin
const bike = createBikePhysics({
  height,
  boundary: [[-80, -80], [80, -80], [80, 80], [-80, 80]],
  footprints: [[[5, 10], [9, 10], [9, 18], [5, 18]]],
  spawn: { x: 0, z: 0, heading: 0 },
});

// Once per animation frame, passing elapsed seconds and the current inputs.
const state = bike.update(1 / 60, { pedal: 0.8, steer: 0.2 });
```

Use metres, seconds and radians. Y is up. At heading zero the rider faces +Z and positive steering turns toward +X. Supply a continuous height wherever either wheel or the rider can reach. On a triangle mesh, sample the same triangle diagonal as the renderer. A single height per location supports tracks, ramps and shed floors. Stacked roads or bridges with usable space underneath require a different contact representation.

| World input | How to adapt it |
| --- | --- |
| `boundary` | Optional polygon enclosing the playable area. Choose it for riding distance. A separately displayed property line can be crossed. |
| `footprints` | Array of solid X/Z polygons. For a passable shed, supply thin wall and post polygons and leave the doorways clear. Obstacles act as vertical barriers. |
| `allowed(x, z)` | Optional boolean ground mask for additional riding restrictions. |
| `friction` | Positive coefficient or function of X/Z. The default is 0.68, a dry farm track; the tests use 0.47 for a wet one. Calibrate these assumptions for another surface. |
| `spawn` | Start in a clear patch with both wheels supported. Reset searches for nearby clearance if the chosen pose is obstructed. |

## Connect a rider and controls

Pass `steer` in [−1, 1] and `pedal`, `reverse`, `brake` in [0, 1]. Reverse brakes a forward-moving bicycle before backing it up. To park on a slope, hold the brake. The integrator advances in 1/120 s steps and caps catch-up at a quarter second per update. Read the returned state immediately for position, heading, lean, pitch, wheel rotation and fall status. Copy any values you need to keep as history because the state object is reused.

```js
import { createCyclist } from './cyclist.js';

const rider = createCyclist(THREE); // pass the host's Three.js namespace
scene.add(rider.group);

function frame(seconds, controls) {
  rider.update(bike.update(seconds, controls), seconds, height);
}

function remount() {
  const { x, z, heading } = bike.state;
  bike.reset({ x, z, heading });
}
```

The rig plants a foot at rest and animates the wheels, pedals and rider from the simulation state. Use `rider.anchors().chaseTarget` to aim a chase camera. `bike.cameraFraction(x, z, dx, dz)` clips its horizontal travel against wall and boundary segments. Check terrain clearance separately. Remove the group from the scene and call `rider.dispose()` when finished. It was built and tested with Three.js 0.186.1.

For a touchscreen, attach `attachThumbstick(base)` once to a pad with a centered knob as its first element child. Size both elements and apply `touch-action: none`, `user-select: none` and `-webkit-touch-callout: none` on the pad. Map `axes.x` to steer, `Math.max(0, axes.y)` to pedal and `Math.max(0, -axes.y)` to reverse. A separate brake permits braking through a turn. Call `release()` when leaving ride mode so a held touch returns to neutral.

## What transfers to another engine

Keep the support-height queries at the wheels, the fixed timestep, the shared tyre-force budget and the roll response to the acceleration the tyres actually deliver. A target-lean animation alone loses both the brief countersteer at turn-in and the widening path when tyres lose grip. Use the headless tests as reference traces when porting the solver. They cover turn radius, stopping distance, slope, reverse, loss of grip, falls, collisions and ballistic landings. The derivation and parameter sources are in the [dynamics notes](DYNAMICS.md).
