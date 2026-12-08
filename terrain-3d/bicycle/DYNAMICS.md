# Bicycle dynamics and calibration

## What the steering keys ask the rider to do

At road speed a steering key asks the rider to turn. The bars turn briefly toward the outside, shifting the tyre contact line outward and starting an inward lean. The rider then steers into that lean. During a sustained corner the tyres must accelerate the contact line inward sufficiently to support both bike and rider. Releasing the key initially steers farther into the turn to stand the bike up. At walking speed the rider can plant a foot and point the bars directly. The reverse control first brakes, then backs the bicycle at up to 2.1 m/s.

## Equations and their limits

The roll equation is `I φ̈ = m h (g sin φ − a cos φ)`. Here `a` is the delivered horizontal acceleration of the tyre contact line, and both acceleration and lean are positive toward +X at heading zero. Gravity amplifies an unsupported lean. On flat ground a steady circle gives `tan φ = v²/(g R)`. The combined mass of 94 kg, mass-centre height of 0.861 m, and roll inertia of 80.8 kg m² come from the published comparison of front- and rear-steered bicycles. The browser bicycle uses its modelled 1.17 m wheelbase and tracks position midway between the axles. [Front-steered pendulum derivation and comparison parameters](https://journals.plos.org/plosone/article?id=10.1371/journal.pone.0315769)

For a wheel angle δ, the midpoint travels at angle `β = atan(0.5 tan δ)` to the frame. Its lateral acceleration has two contributors, turning the frame and changing β as the bars move. The rider uses both lean error and roll velocity to choose a bounded steering rate. The integration runs at 120 Hz. Direct rider feedback takes the place of passive steering-axis inertia, trail, wheel gyroscopic terms and explicit human reaction delay. The full four-body benchmark predicts hands-free weave and capsize dynamics beyond the scope of this model. [Meijaard et al., bicycle benchmark](https://arendschwab.com/research/benchmarkbicycle/) · [Kooijman and Schwab, rider control review](https://doi.org/10.1080/00423114.2013.824990)

Pedalling supplies up to 210 N at launch and 340 W at the wheel. The speed calculation includes along-slope gravity, rolling resistance and quadratic air drag. Service braking requests up to 6 m/s². These inputs describe one simulated rider and bicycle. Martin et al. validated the underlying power-balance approach against measured road cycling. [Cycling power validation](https://collections.lib.utah.edu/dl_files/b4/8e/b48ef26086091662c561e673d7bd990d77868437.pdf)

Drive, braking and cornering draw on a shared Coulomb friction budget. Ground bank changes the force needed to hold the intended path. Once grip runs out, the path widens and roll responds to the acceleration the tyres actually deliver. The default coefficient of 0.68 and the example wet coefficient of 0.47 are assumptions for a farm track. Local tyre, soil and moisture measurements would be needed to calibrate them. Tyre test rigs measure lateral force and aligning torque separately, among other quantities that this reduced model aggregates. [Bicycle tyre force measurements](https://re.public.polimi.it/handle/11311/1169017)

A sharp crest releases ground contact when gravity cannot keep the bicycle on the sampled surface. Pitch and roll retain their angular velocities in flight. A low-side fall, fast wall impact, uncontrolled rollback or hard landing can put the rider down. Fall thresholds and post-impact sliding are approximations. The collision envelope covers wheels, frame and leaning rider. Continuous wall sweeps also apply while sliding. The rigid-bike model omits suspension travel, tyre deformation and independent rider-body collision dynamics.

## Reproducible checks

Run `node --test test_cycle_physics.mjs` from this directory.

| Check | Result |
| --- | --- |
| Full turn from 7 m/s on flat dry ground with 60% pedal | At 0.10 s the bars are 4.7° outward while the bike leans 1.7° inward. At 1.0 s it leans about 27° inward. |
| Constant 6 m/s, measured 12 m circle | The path and bank agree with the steady-turn prediction of 17.0°. Tests cover both directions and radii from 8 to 24 m. |
| Straight full brake from 8 m/s on flat dry ground | Stops in 5.08 m. |
| Full corner at 8 m/s, followed by hard braking | The tyre-force limit produces a low-side fall. Gentle braking through the same dry corner stays upright. |
| Same sustained corner on dry and wet tracks | The dry track supports the turn. On the wet track the rider loses lateral grip and tips inward. |
| Render timing | Matching control traces produce identical fixed-step state across tested frame rates from 24 to 144 Hz. |
