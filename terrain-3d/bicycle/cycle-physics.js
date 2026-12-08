// Units: metres, seconds, radians. Three.js world X/Z is horizontal, Y is up.
// Heading zero faces +Z. Positive steering turns toward +X.
const STEP = 1 / 120;
const GRAVITY = 9.80665;
const DRY_GRIP = .68;
const WHEELBASE = 1.17;
const WHEEL_RADIUS = 0.36;
const BODY_RADIUS = 0.34;
const REVERSE_LIMIT = 2.1; // Walking-speed maneuvering, metres/second.
// Combined rider and bicycle, using the roll inertia and centre height in
// the published front-steered comparison (doi:10.1371/journal.pone.0315769).
// I/(m*h) converts contact-line acceleration into roll acceleration.
const MASS = 94, CG_HEIGHT = .861, ROLL_INERTIA = 80.8;
const EFFECTIVE_HEIGHT = ROLL_INERTIA / (MASS * CG_HEIGHT);
const MAX_STEER = .70, MAX_STEER_RATE = 2.6;
const MAX_BANK_ACCEL = 5.4; // Rider's chosen lateral acceleration, m/s².
const MAX_PEDAL_FORCE = 210, WHEEL_POWER = 340; // N at launch, W at speed.
const ROLLING_COEFFICIENT = .014, AIR_DRAG = .5 * 1.225 * .55 / MASS;
const SIDE_DOWN = 1.34;
// Three overlapping discs cover the tyre ends, frame and handlebars during a turn.
const CENTERS = [-WHEELBASE / 2, 0, WHEELBASE / 2];
const SKIN = 0.002;
const clamp = (value, low, high) => Math.min(high, Math.max(low, value));
const angleDifference = (a, b) => Math.atan2(Math.sin(a - b), Math.cos(a - b));
const towards = (current, target, step) => current + clamp(target - current, -step, step);

// Moment about the tyre contact line. Positive acceleration moves the
// support toward a positive lean and therefore produces a negative roll moment.
export function bicycleRollAcceleration(lean, lateralAcceleration) {
  return (GRAVITY * Math.sin(lean) - lateralAcceleration * Math.cos(lean)) / EFFECTIVE_HEIGHT;
}

function makeRing(points, solid = false) {
  const edges = [];
  for (let i = 0; i < points.length; i++) {
    const [ax, az] = points[i], [bx, bz] = points[(i + 1) % points.length];
    const dx = bx - ax, dz = bz - az, length = Math.hypot(dx, dz);
    if (length > 1e-8) {
      edges.push({ ax, az, bx, bz, tx: dx / length, tz: dz / length, length, solid });
    }
  }
  if (edges.length < 3) throw Error('A bicycle boundary or footprint needs three distinct vertices.');
  return edges;
}

function inside(x, z, ring) {
  let result = false;
  for (const { ax, az, bx, bz } of ring) {
    if ((az > z) !== (bz > z) && x < ax + (bx - ax) * (z - az) / (bz - az)) result = !result;
  }
  return result;
}

function beyondSurface(x, z, edges, radius) {
  return edges.every(({ ax, az, tx, tz, length }) => {
    const t = clamp((x - ax) * tx + (z - az) * tz, 0, length);
    return (x - ax - t * tx) ** 2 + (z - az - t * tz) ** 2 >= (radius - 1e-6) ** 2;
  });
}

// Continuous collision of one moving disc with finite segment sides and rounded ends.
// The earliest approaching contact supplies the outward normal used to slide.
function contact(x, z, dx, dz, edges, best, radius = BODY_RADIUS) {
  const length2 = dx * dx + dz * dz;
  if (length2 < 1e-16) return best;
  for (const { ax, az, bx, bz, tx, tz, length, solid } of edges) {
    if (Math.max(x, x + dx) + radius < Math.min(ax, bx) ||
        Math.min(x, x + dx) - radius > Math.max(ax, bx) ||
        Math.max(z, z + dz) + radius < Math.min(az, bz) ||
        Math.min(z, z + dz) - radius > Math.max(az, bz)) continue;
    const rx = x - ax, rz = z - az;
    const distance = -rx * tz + rz * tx;
    const sign = distance >= 0 ? 1 : -1;
    const nx = -tz * sign, nz = tx * sign;
    const approach = -(dx * nx + dz * nz);
    if (approach > 1e-12) {
      const t = Math.max(0, (Math.abs(distance) - radius) / approach);
      const along = (rx + dx * t) * tx + (rz + dz * t) * tz;
      if (t <= best.t && along >= 0 && along <= length) best = { t, nx, nz, solid };
    }
    for (const [ex, ez] of [[ax, az], [bx, bz]]) {
      const px = x - ex, pz = z - ez, dot = px * dx + pz * dz;
      if (dot >= 0) continue;
      const discriminant = dot * dot - length2 * (px * px + pz * pz - radius ** 2);
      if (discriminant < 0) continue;
      const t = Math.max(0, (-dot - Math.sqrt(discriminant)) / length2);
      if (t > best.t) continue;
      const hx = px + t * dx, hz = pz + t * dz, d = Math.hypot(hx, hz);
      if (d > 1e-9) best = { t, nx: hx / d, nz: hz / d, solid };
    }
  }
  return best;
}

export function createBikePhysics({ height, footprints = [], boundary, allowed, friction = DRY_GRIP, spawn = { x: 0, z: 0, heading: 0 } }) {
  if (typeof height !== 'function') throw Error('A bicycle needs a terrain height sampler.');
  if (typeof friction !== 'function' && !(Number.isFinite(friction) && friction > 0)) throw Error('Bicycle friction must be positive.');
  const perimeter = boundary?.length ? makeRing(boundary) : null;
  const obstacles = footprints.filter(ring => ring.length >= 3).map(ring => makeRing(ring, true));
  const edges = [...(perimeter || []), ...obstacles.flat()];
  const state = {};
  let accumulator = 0, course = 0, fallSide = 0;

  function forBody(x, z, heading, check, lean = state.lean || 0) {
    const hx = Math.sin(heading), hz = Math.cos(heading);
    const disc = (d, radius, offset = 0) => check(x + d * hx + offset * hz, z + d * hz - offset * hx, radius, d, offset);
    // The planted shoe reaches 0.511 m from centre; handlebars reach 0.384 m.
    // Roll enlarges the lateral envelope of the seated torso and helmet.
    const offset = 1.3 * Math.sin(lean);
    return CENTERS.every(d => disc(d, BODY_RADIUS)) && disc(-.32, .53, offset) && disc(.36, .53, offset);
  }
  function customSpace(x, z, heading, lean) {
    if (!allowed) return true;
    return forBody(x, z, heading, (px, pz, radius) =>
      allowed(px, pz) && allowed(px - radius, pz) && allowed(px + radius, pz) &&
      allowed(px, pz - radius) && allowed(px, pz + radius), lean);
  }
  function canPlace(x, z, heading, lean = 0) {
    return customSpace(x, z, heading, lean) &&
      forBody(x, z, heading, (px, pz, radius) => Number.isFinite(height(px, pz)) && (!perimeter || inside(px, pz, perimeter)) &&
        !obstacles.some(ring => inside(px, pz, ring)) && beyondSurface(px, pz, edges, radius), lean);
  }
  function wheels(x, z, heading) {
    const dx = Math.sin(heading) * WHEELBASE / 2, dz = Math.cos(heading) * WHEELBASE / 2;
    const front = height(x + dx, z + dz), back = height(x - dx, z - dz);
    const centre = height(x, z), chord = (front + back) / 2;
    return { y: Math.max(centre, chord), grade: (front - back) / WHEELBASE, crest: centre > chord + .005 };
  }
  function reset(requested = spawn) {
    let x = requested.x, z = requested.z;
    const heading = requested.heading ?? 0;
    if (![x, z, heading].every(Number.isFinite)) throw Error('Invalid bicycle spawn.');
    // Prefer a small relocation from a requested waypoint over a distant map center.
    let found = canPlace(x, z, heading);
    for (let radius = 1; !found && radius <= 40; radius += 1) {
      const count = Math.ceil(2 * Math.PI * radius / 1.8);
      for (let i = 0; i < count; i++) {
        const theta = i * 2 * Math.PI / count;
        x = requested.x + Math.sin(theta) * radius; z = requested.z + Math.cos(theta) * radius;
        if (canPlace(x, z, heading)) { found = true; break; }
      }
    }
    if (!found && perimeter) {
      const xs = perimeter.map(e => e.ax), zs = perimeter.map(e => e.az);
      const loX = Math.min(...xs), hiX = Math.max(...xs), loZ = Math.min(...zs), hiZ = Math.max(...zs);
      for (let row = 0; row < 32 && !found; row++) for (let col = 0; col < 32 && !found; col++) {
        x = loX + (hiX - loX) * (col + .5) / 32;
        z = loZ + (hiZ - loZ) * (row + .5) / 32;
        found = canPlace(x, z, heading);
      }
    }
    if (!found) throw Error('No clear bicycle spawn within the selectable terrain.');
    const ground = wheels(x, z, heading);
    Object.assign(state, { x, z, y: ground.y, heading, pitch: Math.atan(ground.grade), pitchVelocity: 0, lean: 0, leanVelocity: 0,
      speed: 0, curvature: 0, leanTarget: 0, steer: 0, steerVelocity: 0, vy: 0, grounded: true, wheelAngle: 0, pedalAngle: 0,
      fallen: false, fallReason: null, footSupport: 1, gripUsage: 0, slipping: false, lateralAcceleration: 0 });
    accumulator = 0;
    course = heading; fallSide = 0;
    return state;
  }

  function allowRotation(next) {
    if (Math.abs(next - state.heading) < 1e-10) return true;
    const x = state.x, z = state.z;
    const clear = forBody(x, z, state.heading, (px, pz, radius, d, offset) => {
      const dx = x + d * Math.sin(next) + offset * Math.cos(next) - px;
      const dz = z + d * Math.cos(next) - offset * Math.sin(next) - pz;
      return contact(px, pz, dx, dz, edges, { t: 1, nx: 0, nz: 0 }, radius).t >= 1;
    });
    return clear && customSpace(x, z, next) &&
      forBody(x, z, next, (px, pz) => Number.isFinite(height(px, pz)));
  }

  function move(dx, dz) {
    const startX = state.x, startZ = state.z;
    let collided = false, impact = 0, impactSide = 0;
    let retainedSpeed = Math.abs(state.speed);
    for (let pass = 0; pass < 3 && Math.hypot(dx, dz) > 1e-8; pass++) {
      let hit = { t: 1, nx: 0, nz: 0 };
      forBody(state.x, state.z, state.heading, (x, z, radius) => {
        hit = contact(x, z, dx, dz, edges, hit, radius);
        return true;
      });
      let fraction = hit.t;
      if (hit.nx || hit.nz) fraction = Math.max(0, fraction - SKIN / Math.hypot(dx, dz));
      const valid = t => {
        const x = state.x + dx * t, z = state.z + dz * t;
        return customSpace(x, z, state.heading) &&
          forBody(x, z, state.heading, (px, pz) => Number.isFinite(height(px, pz)));
      };
      // A caller-supplied terrain mask can complement the exact polygon sweeps.
      if (!valid(fraction)) {
        let low = 0, high = fraction;
        for (let n = 0; n < 12; n++) {
          const mid = (low + high) / 2;
          if (valid(mid)) low = mid; else high = mid;
        }
        state.x += low * dx; state.z += low * dz; state.speed = 0;
        break;
      }
      state.x += dx * fraction; state.z += dz * fraction;
      if (!hit.nx && !hit.nz) break;
      collided = true;
      const into = dx * hit.nx + dz * hit.nz;
      const normalShare = clamp(-into / Math.hypot(dx, dz), 0, 1);
      retainedSpeed *= Math.sqrt(1 - normalShare * normalShare);
      if (hit.solid && -into / STEP > impact) {
        impact = -into / STEP;
        impactSide = Math.sign(hit.nx * Math.cos(state.heading) - hit.nz * Math.sin(state.heading));
      }
      dx = (dx - Math.min(0, into) * hit.nx) * (1 - hit.t);
      dz = (dz - Math.min(0, into) * hit.nz) * (1 - hit.t);
    }
    const mx = state.x - startX, mz = state.z - startZ;
    if (collided) {
      const distance = Math.hypot(mx, mz), sign = Math.sign(state.speed);
      state.speed = sign * Math.min(Math.abs(state.speed), retainedSpeed);
      if (distance > 1e-8 && sign !== 0 && retainedSpeed > .001) {
        const tangent = Math.atan2(mx * sign, mz * sign);
        const angle = Math.atan2(Math.sin(tangent - state.heading), Math.cos(tangent - state.heading));
        const next = state.heading + clamp(angle, -.08, .08);
        if (allowRotation(next)) state.heading = next;
      } else state.speed = 0;
    }
    return { distance: Math.hypot(mx, mz), collided, impact, impactSide };
  }

  function fall(reason, side) {
    if (state.fallen) return;
    state.fallen = true;
    state.fallReason = reason;
    state.footSupport = 0;
    fallSide = side || Math.sign(state.leanVelocity) || Math.sign(state.lean) || 1;
    // An impact supplies an initial roll impulse. The remaining rotation is
    // integrated under gravity and arrested by side contact.
    state.leanVelocity += fallSide * (reason === 'impact' ? 1.4 : .32);
  }

  function advanceRoll(acceleration) {
    state.leanVelocity = clamp(state.leanVelocity + acceleration * STEP, -5, 5);
    const next = clamp(state.lean + state.leanVelocity * STEP, -SIDE_DOWN, SIDE_DOWN);
    if (next !== state.lean && canPlace(state.x, state.z, state.heading, next)) state.lean = next;
    else state.leanVelocity = 0; // Supported against a wall or lying on the ground.
  }

  function tick(pedal, reverse, brake, steerIntent) {
    const oldY = state.y, oldGrounded = state.grounded;
    const grade = wheels(state.x, state.z, state.heading).grade;
    const cosSlope = 1 / Math.hypot(1, grade);
    const sideX = .35 * Math.cos(state.heading), sideZ = -.35 * Math.sin(state.heading);
    const sideGrade = (height(state.x + sideX, state.z + sideZ) - height(state.x - sideX, state.z - sideZ)) / .70;
    // Normal reaction and gravity along the local cross-slope. A bank can help
    // or oppose a corner; the rider's roll angle is measured from world up.
    const crossGrade = Number.isFinite(sideGrade) ? sideGrade : 0;
    const normalGravity = GRAVITY / Math.hypot(1, grade, crossGrade);
    const downhillSide = -GRAVITY * crossGrade / (1 + grade * grade + crossGrade * crossGrade);
    const mu = typeof friction === 'function' ? friction(state.x, state.z) : friction;
    const capacity = (Number.isFinite(mu) && mu > 0 ? mu : DRY_GRIP) * normalGravity;
    const intent = state.fallen ? 0 : pedal - reverse;
    const opposing = intent * state.speed < 0;
    const braking = Math.max(brake, opposing ? Math.abs(intent) : 0);
    const alongSpeed = Math.abs(state.speed) / cosSlope;
    let drive = 0, tireLong = 0;
    if (oldGrounded) {
      if (!opposing && !brake) drive = intent >= 0
        ? intent / MASS * Math.min(MAX_PEDAL_FORCE, WHEEL_POWER / Math.max(.1, alongSpeed)) : intent * 1.65;
      const gravity = -GRAVITY * grade * cosSlope;
      const rolling = ROLLING_COEFFICIENT * normalGravity;
      const next = state.speed + (drive + gravity) * cosSlope * STEP;
      // At a standstill brakes need only oppose gravity; their unused capacity
      // remains available laterally. Fallen bikes dissipate energy by sliding.
      const brakingForce = state.fallen ? .48 * normalGravity : braking * 6.0;
      const stopForce = Math.abs(next) / (cosSlope * STEP);
      const tireBrake = Math.min(brakingForce, capacity, stopForce);
      tireLong = clamp(drive, -capacity, capacity) - Math.sign(next) * tireBrake;
      const resistance = tireBrake + rolling + AIR_DRAG * alongSpeed ** 2;
      state.speed = towards(state.speed + (clamp(drive, -capacity, capacity) + gravity) * cosSlope * STEP, 0, resistance * cosSlope * STEP);
      // Backward shuffling is a walking manoeuvre. The rider can hold its
      // pace only while shoe grip can overcome downhill gravity.
      if (intent < 0 && state.speed < -REVERSE_LIMIT) {
        state.speed = towards(state.speed, -REVERSE_LIMIT, capacity * cosSlope * STEP);
      }
      if (state.speed < -3.2) fall('balance', Math.sign(downhillSide));
    } else state.speed = towards(state.speed, 0, AIR_DRAG * state.speed ** 2 * STEP);

    const v = state.speed, v2 = v * v;
    // Foot support fades out over the first few metres per second. The
    // backward manoeuvre remains foot-supported throughout.
    const blend = clamp((v - 1.2) / 1.8, 0, 1);
    const riding = blend * blend * (3 - 2 * blend);
    state.footSupport = oldGrounded && !state.fallen ? 1 - riding : 0;
    // Keyboard direction commands a turn. At speed the rider chooses a bank
    // and uses the bars to move the contact line under the falling bike.
    const maxK = Math.tan(.62) / WHEELBASE;
    const comfortAccel = v2 * maxK / Math.hypot(1, v2 * maxK / MAX_BANK_ACCEL);
    state.leanTarget = state.fallen ? 0 : Math.atan(steerIntent * comfortAccel / GRAVITY);
    const rollDemand = clamp(17 * (state.leanTarget - state.lean) - 7.5 * state.leanVelocity, -5, 5);
    // The rider avoids asking for a large steering correction while already
    // cornering near the assumed dry grip. Wet ground can still wash out.
    const neededAccel = clamp((GRAVITY * Math.sin(state.lean) - EFFECTIVE_HEIGHT * rollDemand) /
      Math.max(.35, Math.cos(state.lean)), -6.4, 6.4);
    // For a frame midpoint a=L/2 ahead of the rear contact, its lateral
    // acceleration is approximately v² tan(delta)/L + a*v*deltaDot*sec²(delta)/L.
    // Solve for steer rate. The negative entry pulse emerges from the roll
    // error and vanishes as the bank becomes established.
    const tangent = Math.tan(state.steer);
    const midpointFactor = Math.hypot(1, .5 * tangent);
    const steadyAccel = v2 * tangent / (WHEELBASE * midpointFactor);
    const dBetaDSteer = .5 * (1 + tangent * tangent) / (midpointFactor * midpointFactor);
    const balanceRate = (neededAccel - steadyAccel) / (Math.max(1.2, v) * dBetaDSteer);
    const directRate = 8 * (.62 * steerIntent - state.steer);
    let steerRate = (1 - riding) * directRate + riding * balanceRate;
    if (!oldGrounded) steerRate = directRate;
    if (state.fallen) steerRate = 3 * (.42 * fallSide - state.steer);
    const previousSteer = state.steer;
    state.steer = clamp(state.steer + clamp(steerRate, -MAX_STEER_RATE, MAX_STEER_RATE) * STEP, -MAX_STEER, MAX_STEER);
    state.steerVelocity = (state.steer - previousSteer) / STEP;

    const oldCourse = course;
    state.slipping = false; state.gripUsage = 0;
    if (oldGrounded && !state.fallen) {
      // The midpoint travels at beta relative to the frame, so changing steer
      // produces support-line acceleration even before a sizeable yaw develops.
      const beta = Math.atan(.5 * Math.tan(state.steer));
      const yawRate = v * Math.cos(beta) * Math.tan(state.steer) / WHEELBASE;
      const nextHeading = state.heading + yawRate * STEP;
      if (allowRotation(nextHeading)) state.heading = nextHeading;
      const targetCourse = state.heading + beta;
      if (Math.abs(v) < .05) course = targetCourse;
      else {
        const demand = v * angleDifference(targetCourse, course) / STEP;
        const lateralCapacity = Math.sqrt(Math.max(0, capacity ** 2 - tireLong ** 2));
        // At walking speed the planted foot also carries cross-slope load.
        const gravitySide = downhillSide * riding;
        const lateralForce = demand - gravitySide;
        const delivered = clamp(lateralForce, -lateralCapacity, lateralCapacity);
        state.gripUsage = Math.min(1, Math.hypot(delivered, tireLong) / capacity);
        const actual = delivered + gravitySide;
        course += actual / v * STEP;
        state.slipping = Math.abs(delivered - lateralForce) > .01;
      }
    }
    const midCourse = oldCourse + angleDifference(course, oldCourse) / 2;
    const motion = move(Math.sin(midCourse) * v * STEP, Math.cos(midCourse) * v * STEP);
    let lateral = oldGrounded ? v * angleDifference(course, oldCourse) / STEP : 0;
    if (motion.collided) {
      // Contact now guides the path and supports the rider at a wall.
      course = state.heading;
      lateral = 0;
      if (motion.impact > 4.4) fall('impact', motion.impactSide);
    }
    state.curvature = oldGrounded && Math.abs(v) > .05 ? lateral / (Math.abs(v) * v) : 0;
    state.lateralAcceleration = lateral;

    const ground = wheels(state.x, state.z, state.heading);
    const freeY = oldY + state.vy * STEP - .5 * GRAVITY * STEP ** 2;
    if (freeY > ground.y + (oldGrounded ? .0012 : 0)) {
      state.y = freeY; state.vy -= GRAVITY * STEP; state.grounded = false;
      state.footSupport = 0;
    } else {
      state.y = ground.y; state.grounded = true;
      if (!oldGrounded) {
        const landingSpeed = (ground.grade * state.speed - state.vy) / Math.hypot(1, ground.grade);
        if (landingSpeed > 7.0 || Math.abs(state.lean) > .76 || Math.abs(state.pitch - Math.atan(ground.grade)) > .95) fall('landing', Math.sign(state.lean));
      }
      const riseRate = (ground.y - oldY) / STEP;
      const tangentRate = Math.max(Math.abs(grade), Math.abs(ground.grade)) * Math.abs(state.speed);
      // Follow continuous support across the crest. A vertical slab tread can
      // move the support by a whole step in one tick; cap that impulse.
      state.vy = oldGrounded ? clamp(riseRate, -Math.max(tangentRate, .65 * Math.abs(v)), Math.max(tangentRate, .65 * Math.abs(v))) : ground.grade * state.speed;
    }
    if (state.grounded) {
      const distance = Math.hypot(motion.distance, state.y - oldY) * Math.sign(v);
      state.wheelAngle += distance / WHEEL_RADIUS;
      if (drive * distance > 0) state.pedalAngle += Math.abs(intent) * distance / (WHEEL_RADIUS * 2.45);
    } else state.wheelAngle += state.speed * STEP / WHEEL_RADIUS;
    if (state.grounded) {
      // On a sharp lip the front wheel is already unsupported. Follow the
      // actual support tangent until takeoff instead of pointing at the floor.
      const pitchTarget = ground.crest && Math.abs(v) > .2 ? Math.atan(state.vy / v) : Math.atan(ground.grade);
      const pitchAccel = 100 * angleDifference(pitchTarget, state.pitch) - 20 * state.pitchVelocity;
      state.pitchVelocity = clamp(state.pitchVelocity + pitchAccel * STEP, -2.5, 2.5);
    }
    // In flight gravity acts through the centre of mass; the launch rotation
    // persists independently of the changing direction of the ballistic arc.
    state.pitch += state.pitchVelocity * STEP;

    if (!state.grounded) advanceRoll(0); // No ground-contact torque in flight.
    else if (state.fallen) {
      const gravityRoll = GRAVITY / EFFECTIVE_HEIGHT * Math.sin(state.lean);
      advanceRoll(gravityRoll + fallSide * .7 - .75 * state.leanVelocity);
    } else {
      const pendulum = bicycleRollAcceleration(state.lean, lateral);
      const supported = -32 * state.lean - 10 * state.leanVelocity;
      advanceRoll(motion.collided ? supported : riding * pendulum + (1 - riding) * supported);
      if (Math.abs(state.lean) > .84) fall(state.slipping ? 'grip' : 'balance', Math.sign(state.lean));
    }
  }

  function update(seconds, controls = {}) {
    // A suspended tab resumes in place. Normal rendering frequencies share the same steps.
    if (!Number.isFinite(seconds) || seconds <= 0) return state;
    accumulator += Math.min(seconds, .25);
    const pedal = clamp(Number(controls.pedal) || 0, 0, 1), brake = clamp(Number(controls.brake) || 0, 0, 1);
    const reverse = clamp(Number(controls.reverse) || 0, 0, 1);
    const steer = clamp(Number(controls.steer) || 0, -1, 1);
    while (accumulator + 1e-12 >= STEP) {
      tick(pedal, reverse, brake, steer);
      accumulator -= STEP;
    }
    return state;
  }

  reset();
  function cameraFraction(x, z, dx, dz) {
    return contact(x, z, dx, dz, edges, { t: 1, nx: 0, nz: 0 }, .14).t;
  }
  return { state, reset, update, cameraFraction };
}
