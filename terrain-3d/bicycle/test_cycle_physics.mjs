import assert from 'node:assert/strict';
import test from 'node:test';
import { bicycleRollAcceleration, createBikePhysics } from './cycle-physics.js';

const flat = () => 0;
const box = (left, bottom, right, top) => [[left, bottom], [right, bottom], [right, top], [left, top]];
function run(bike, time, controls, fps = 60) {
  for (let i = 0; i < Math.round(time * fps); i++) bike.update(1 / fps, controls);
  return bike.state;
}
function approximately(actual, expected, tolerance) {
  assert.ok(Math.abs(actual - expected) <= tolerance, `${actual} differs from ${expected} by more than ${tolerance}`);
}

test('identical fixed steps at 30, 60 and 144 frames per second', () => {
  const values = [30, 60, 144].map(fps => {
    const b = createBikePhysics({ height: flat });
    run(b, 5, { pedal: .9 }, fps);
    run(b, 3, { pedal: .7, steer: .62 }, fps);
    run(b, 2, { brake: .2 }, fps);
    return { ...b.state };
  });
  assert.deepEqual(values[0], values[1]); assert.deepEqual(values[1], values[2]);
  assert.ok(values[0].grounded && values[0].wheelAngle > values[0].pedalAngle && values[0].pedalAngle > 0);
});

test('grade changes speed and brake holds a stopped bicycle on a hill', () => {
  const speed = grade => {
    const bike = createBikePhysics({ height: (_, z) => z * grade });
    const result = run(bike, 10, { pedal: .85 });
    approximately(result.pitch, Math.atan(grade), .01);
    assert.ok(result.grounded);
    return result.speed;
  };
  assert.ok(speed(-.1) > speed(0) + 1.2);
  assert.ok(speed(.1) < speed(0) - 1.2);
  const bike = createBikePhysics({ height: (_, z) => z * .14 });
  run(bike, 4, { brake: 1 });
  approximately(bike.state.z, 0, .00001);
  run(bike, 1, {});
  assert.ok(bike.state.speed < -.5, 'gravity starts rollback when the brake releases');
});

test('rear-to-front wheelbase steers while moving; steering alone cannot rotate stopped bike', () => {
  const bike = createBikePhysics({ height: flat });
  run(bike, 1, { steer: 1 });
  approximately(bike.state.heading, 0, 1e-8);
  run(bike, 2, { pedal: 1, steer: .6 });
  assert.ok(bike.state.heading > .3 && bike.state.x > .3 && bike.state.lean > 0);
  run(bike, 2, { brake: 1 });
  assert.equal(bike.state.speed, 0);
});

test('an off-site synthetic ramp produces a ballistic arc and a terrain landing', () => {
  const height = (_, z) => z < 0 ? 0 : z < 6 ? .44 * z : z < 12 ? 2.64 - .44 * (z - 6) : 0;
  const bike = createBikePhysics({ height, spawn: { x: 0, z: -30, heading: 0 } });
  bike.state.speed = 6; // A rolling approach to the 2.64 m tall crest.
  const flight = [];
  let touchedDown = false;
  for (let i = 0; i < 2400; i++) {
    bike.update(1 / 120, { pedal: 1 });
    const st = bike.state;
    if (!st.grounded) flight.push({ y: st.y, z: st.z, vy: st.vy });
    if (flight.length && st.grounded) { touchedDown = true; break; }
  }
  assert.ok(flight.length >= 15 && touchedDown);
  assert.ok(Math.max(...flight.map(p => p.y - height(0, p.z))) > .3);
  for (let i = 1; i < flight.length; i++) approximately(flight[i].vy - flight[i-1].vy, -9.80665 / 120, 1e-6);
  approximately(bike.state.y, height(0, bike.state.z), .13);
  const still = createBikePhysics({ height: flat });
  run(still, 5, { jump: true, pedal: 1 });
  assert.ok(still.state.grounded && still.state.y === 0);
});

test('a wall stops the front tyre before contact even across a quarter-second catch-up', () => {
  const bike = createBikePhysics({ height: flat, footprints: [box(-3, 0, 3, .035)], spawn: { x: 0, z: -25, heading: 0 } });
  for (let i = 0; i < 50; i++) bike.update(.25, { pedal: 1 });
  assert.ok(bike.state.z < -.92 && bike.state.z > -1.04);
  assert.ok(Math.abs(bike.state.speed) < .02);
});

test('a glancing collision retains along-wall motion and respects the rounded corner', () => {
  const obstacle=box(0, -80, 3, 80);
  const bike=createBikePhysics({ height: flat, footprints:[obstacle], spawn:{x:-3,z:-10,heading:.24} });
  let close=false;
  for(let i=0;i<1200;i++){
    const s=bike.update(1/120,{pedal:1});
    assert.ok(s.x < -.33);
    if(s.x>-.7) close=true;
  }
  assert.ok(close && bike.state.z > 0, 'a glancing approach can ride down the wall');
  const corner=createBikePhysics({ height:flat, footprints:[box(0,0,8,8)],spawn:{x:-5,z:-5,heading:Math.PI/4} });
  run(corner,8,{pedal:1});
  assert.ok(corner.state.x<0 && corner.state.z<0);
  const frontX=corner.state.x+.585*Math.sin(corner.state.heading);
  const frontZ=corner.state.z+.585*Math.cos(corner.state.heading);
  assert.ok(Math.hypot(frontX,frontZ)>=.339);
});

test('both the supplied property polygon and explicit ground mask enforce rideable extents', () => {
  const perimeter=[[-10,-12],[10,-12],[10,8],[2,8],[2,0],[-2,0],[-2,8],[-10,8]];
  const bike=createBikePhysics({height:flat,boundary:perimeter,spawn:{x:0,z:-7}});
  run(bike,6,{pedal:1});
  assert.ok(bike.state.z<-.92, 'bike cannot cut the concave notch');
  const square=createBikePhysics({height:flat,boundary:box(-10,-10,10,10)});
  run(square,8,{pedal:1});
  assert.ok(square.state.z<9.08 && square.state.z>8.9);
  const masked=createBikePhysics({height:flat,allowed:(x,z)=>Math.abs(x)<5&&Math.abs(z)<7});
  run(masked,8,{pedal:1});
  assert.ok(masked.state.z<6.08 && masked.state.z>5.9);
});

test('respawn relocates out of structures and resets accumulated control and motion', () => {
  const bike=createBikePhysics({height:flat,boundary:box(-15,-15,15,15),footprints:[box(-3,-3,3,3)]});
  assert.ok(Math.max(Math.abs(bike.state.x),Math.abs(bike.state.z))>3);
  run(bike,2,{pedal:1,steer:.7});
  const reset=bike.reset({x:8,z:-6,heading:.4});
  assert.equal(reset.x,8);assert.equal(reset.z,-6);assert.equal(reset.speed,0);assert.equal(reset.pedalAngle,0);
});

test('front and rear support stay on valid elevation where the terrain ends', () => {
  const height = (_, z) => z < 3 ? 10 : NaN;
  const bike = createBikePhysics({ height });
  run(bike, 5, { pedal: 1 });
  assert.ok(Number.isFinite(bike.state.y) && Number.isFinite(bike.state.pitch));
  assert.ok(bike.state.z > 2.3 && bike.state.z + .585 < 3);
  assert.equal(bike.state.speed, 0);
});

test('reverse brakes through zero, backs at walking speed, and turns the steering and wheels correctly', () => {
  const bike = createBikePhysics({ height: flat });
  run(bike, 3, { pedal: 1 });
  const originalSpeed = bike.state.speed;
  let previousSpeed = originalSpeed;
  let stopped = false;
  for (let i = 0; i < 240 && !stopped; i++) {
    const { speed } = bike.update(1 / 120, { reverse: 1 });
    assert.ok(speed >= 0 && speed < previousSpeed);
    stopped = speed === 0;
    previousSpeed = speed;
  }
  assert.ok(stopped);
  const stop = { ...bike.state };
  run(bike, 5, { reverse: 1 });
  assert.ok(bike.state.z < stop.z - 7);
  approximately(bike.state.speed, -2.1, .00001);
  assert.ok(bike.state.wheelAngle < stop.wheelAngle && bike.state.pedalAngle < stop.pedalAngle);
  run(bike, .5, { reverse: 1, steer: 1 });
  assert.ok(bike.state.steer > 0 && bike.state.heading < -.1);
  const reverseStop = run(bike, 1, { reverse: 1, brake: 1 });
  assert.equal(reverseStop.speed, 0);
  const held = { ...reverseStop };
  run(bike, 2, { pedal: 1, brake: 1 });
  assert.equal(bike.state.x, held.x);
  assert.equal(bike.state.z, held.z);
  run(bike, 2, { reverse: 1 });
  run(bike, 2, { pedal: 1 });
  assert.ok(bike.state.speed > 1, 'forward drive can recover from reverse');
});

test('both ends of the bicycle can drive away after a sustained wall contact', () => {
  const bike = createBikePhysics({ height: flat, footprints: [box(-5, 0, 5, 2), box(-5, -10, 5, -8)],
    spawn: { x: 0, z: -4, heading: 0 } });
  run(bike, 4, { pedal: 1 });
  const atFront = bike.state.z;
  assert.ok(atFront > -1 && atFront < -.92);
  run(bike, 2, { reverse: 1 });
  assert.ok(bike.state.z < atFront - 2 && bike.state.speed < -1);
  run(bike, 5, { reverse: 1 });
  const atRear = bike.state.z;
  assert.ok(atRear > -7.08 && atRear < -7);
  assert.equal(bike.state.speed, 0);
  run(bike, 2, { pedal: 1 });
  assert.ok(bike.state.z > atRear + 2 && bike.state.speed > 1);
});

test('entry countersteers, the bank then sustains the turn, and opposite steering reverses it', () => {
  for (const sign of [-1, 1]) {
    const bike = createBikePhysics({height: flat});
    bike.state.speed = 7;
    const turn = {pedal: .6, steer: sign};
    const first = bike.update(1 / 120, turn);
    assert.ok(sign * first.steer < 0 && sign * first.lateralAcceleration < 0);
    assert.ok(sign * first.leanVelocity > 0 && sign * first.heading < 0);
    run(bike, .25, turn, 120);
    assert.ok(sign * bike.state.lean > .09 && sign * bike.state.x < 0);
    run(bike, 1, turn, 120);
    assert.ok(sign * bike.state.steer > 0 && sign * bike.state.heading > 0 && sign * bike.state.lean > .4);
    const bank = bike.state.lean;
    run(bike, .1, {steer: -sign}, 120);
    assert.ok(sign * bike.state.leanVelocity < 0 && Math.abs(bank - bike.state.lean) < .07);
    run(bike, 2, {steer: -sign, pedal: .6});
    assert.ok(!bike.state.fallen && sign * bike.state.lean < -.44);
    run(bike, 2, {pedal: .6});
    assert.ok(Math.abs(bike.state.lean) < .008 && Math.abs(bike.state.steer) < .005);
  }
});

test('reverse travel, directional changes and inertial lean agree across frame rates', () => {
  function trajectory(fps) {
    const bike = createBikePhysics({ height: flat });
    for (const [seconds, controls] of [[4, { pedal: 1 }], [1, { steer: .8 }], [.5, {}],
      [2, { reverse: 1 }], [2, { reverse: 1, steer: -.6 }], [.5, { brake: 1 }]]) {
      run(bike, seconds, controls, fps);
    }
    return { ...bike.state };
  }
  assert.deepEqual(trajectory(30), trajectory(60));
  assert.deepEqual(trajectory(60), trajectory(144));
});

test('steady lean follows the measured circle at controlled speed and radius', () => {
  for (const [speed, radius] of [[3, 12], [6, 12], [6, 8], [6, 24], [6, -12], [8, 24]]) {
    const bike = createBikePhysics({height: flat});
    bike.state.speed = speed;
    // Choose pedal input from power balance, then ask the rider for the bank
    // needed to trace this radius. Measure the resulting path independently.
    const resistance = .014 * 9.80665 + .5 * 1.225 * .55 / 94 * speed ** 2;
    const availableDrive = Math.min(210, 340 / speed) / 94;
    const k = Math.tan(.62) / 1.17;
    const maxLateral = speed ** 2 * k / Math.hypot(1, speed ** 2 * k / 5.4);
    const controls = {pedal: resistance / availableDrive, steer: speed ** 2 / radius / maxLateral};
    run(bike, 6, controls);
    const points = [];
    for (let i = 0; i < 3; i++) {
      const {x, z} = run(bike, .5, controls);
      points.push([x, z]);
    }
    const [[ax, az], [bx, bz], [cx, cz]] = points;
    const twiceArea = (bz-az)*(cx-ax) - (bx-ax)*(cz-az);
    const curvature = 2 * twiceArea / (Math.hypot(bx-ax, bz-az) *
      Math.hypot(cx-bx, cz-bz) * Math.hypot(cx-ax, cz-az));
    approximately(1 / curvature, radius * Math.sign(speed), .001);
    approximately(bike.state.curvature, curvature, .00001);
    approximately(bike.state.speed, speed, .001);
    const actual = bike.state.speed;
    const equilibrium = Math.atan(actual * Math.abs(actual) * curvature / 9.80665);
    approximately(bike.state.leanTarget, equilibrium, .00001);
    approximately(bike.state.lean, equilibrium, .00001);
  }
});

test('braking and stopping remove cornering demand even while steering is held', () => {
  const bike = createBikePhysics({height: (_, z) => .05 * z});
  run(bike, 4, {pedal: 1, steer: .32});
  const peak = bike.state.leanTarget;
  run(bike, .3, {brake: 1, steer: .32});
  assert.ok(bike.state.leanTarget < peak && bike.state.leanTarget > 0);
  run(bike, 3, {brake: 1, steer: .32});
  assert.equal(bike.state.speed, 0);
  assert.equal(bike.state.curvature, 0);
  assert.equal(bike.state.leanTarget, 0);
  approximately(bike.state.lean, 0, .0001);
});

test('a wall-guided path retains no steady bank from unresolved steering', () => {
  const bike = createBikePhysics({height: flat, footprints: [box(0, -200, 3, 200)],
    spawn: {x: -.55, z: -5, heading: 0}});
  const s = run(bike, 7, {pedal: 1, steer: .06}, 120);
  assert.ok(s.z > 5 && s.x < -.52 && !s.fallen);
  assert.ok(Math.abs(s.lean) < .035 && Math.abs(s.curvature) < .01);
});

test('published roll inertia predicts instability, steering response, and the steady bank equilibrium', () => {
  // Published comparison values m=94 kg, h=.861 m and I=80.8 kg m².
  const lean = .05, gravity = 9.80665;
  const angularGrowth = 94 * gravity * .861 / 80.8;
  approximately(bicycleRollAcceleration(lean, 0), angularGrowth * Math.sin(lean), 1e-12);
  approximately(bicycleRollAcceleration(0, 2), -94 * .861 * 2 / 80.8, 1e-12);
  approximately(bicycleRollAcceleration(lean, gravity * Math.tan(lean)), 0, 1e-12);
  const bike = createBikePhysics({height: flat});
  Object.assign(bike.state, {speed: 7, lean});
  const s = bike.update(1/120);
  approximately(s.leanVelocity * 120, bicycleRollAcceleration(lean, s.lateralAcceleration), 1e-10);
  assert.ok(s.steer > 0, 'rider steers toward an uncommanded lean');
  run(bike, 2, {pedal: .6});
  assert.ok(Math.abs(s.lean) < .001 && !s.fallen);
});

test('pedalling is power-limited at road speed and stopping distance matches braking work', () => {
  const coast = createBikePhysics({height: flat}), drive = createBikePhysics({height: flat});
  coast.state.speed = drive.state.speed = 8;
  coast.update(1/120); drive.update(1/120, {pedal: 1});
  approximately((drive.state.speed - coast.state.speed) * 120 * 94 * 8, 340, 1e-8);
  const bike = createBikePhysics({height: flat});
  bike.state.speed = 8;
  run(bike, 2, {brake: 1});
  assert.equal(bike.state.speed, 0);
  // 6 m/s² brake plus rolling and speed-dependent air drag.
  assert.ok(bike.state.z > 8**2 / (2 * 6.5) - .05 && bike.state.z < 8**2 / (2 * 6.1));
  assert.ok(!bike.state.fallen && bike.state.footSupport === 1);
});

test('low-speed foot support releases as the rider gains speed and supports reverse', () => {
  const b = createBikePhysics({height: flat});
  run(b, 2, {steer: 1});
  assert.equal(b.state.footSupport, 1); assert.equal(b.state.lean, 0);
  assert.equal(b.state.heading, 0); assert.ok(b.state.steer > .6);
  run(b, 3, {pedal: 1});
  assert.ok(b.state.speed > 3 && b.state.footSupport === 0);
  run(b, 5, {reverse: 1, steer: .3});
  assert.ok(b.state.speed < 0 && b.state.footSupport === 1 && Math.abs(b.state.lean) < .002);
});

test('the same sustained corner is rideable dry and washes out on a wet patch', () => {
  const dry = createBikePhysics({height: flat});
  let wet = false;
  const changeable = createBikePhysics({height: flat, friction: () => wet ? .47 : .68});
  dry.state.speed = changeable.state.speed = 8;
  const turn = {steer: 1, pedal: 1};
  run(dry, 3, turn); run(changeable, 3, turn);
  assert.deepEqual(dry.state, changeable.state);
  wet = true;
  let slipSeen = false, firstFall;
  for (let i = 0; i < 240; i++) {
    const s = changeable.update(1/120, turn);
    slipSeen ||= s.slipping;
    assert.ok(s.gripUsage <= 1 + 1e-12);
    if (s.fallen && firstFall === undefined) firstFall = s.lean;
  }
  run(dry, 2, turn);
  assert.ok(slipSeen && !dry.state.fallen);
  assert.equal(changeable.state.fallReason, 'grip');
  assert.ok(firstFall > .8 && firstFall < 1 && changeable.state.lean > 1.3, 'low-side rotation continues after grip loss');
  run(changeable, 3, turn);
  assert.equal(changeable.state.speed, 0);
  assert.equal(changeable.reset().fallReason, null); assert.equal(changeable.state.fallen, false);
});

test('brakes consume lateral tyre grip and a straight or gently braked rider stays upright', () => {
  for (const [turn, brake, shouldFall] of [[1, 1, true], [1, .4, false], [0, 1, false]]) {
    const b = createBikePhysics({height: flat});
    b.state.speed = 8;
    run(b, 3, {steer: turn, pedal: 1});
    run(b, 2.5, {steer: turn, brake});
    assert.equal(b.state.fallen, shouldFall);
  }
});

test('impact falls depend on normal approach speed, settle without crossing walls, and persist until reset', () => {
  const wall = box(-10, 0, 10, .03);
  for (const [speed, shouldFall] of [[2, false], [8, true]]) {
    const b = createBikePhysics({height: flat, footprints: [wall], spawn: {x: 0, z: -2}});
    b.state.speed = speed;
    run(b, 1.5, {});
    assert.equal(b.state.fallen, shouldFall);
    if (shouldFall) {
      assert.equal(b.state.fallReason, 'impact');
      assert.ok(Math.abs(b.state.lean) > 1.3);
      const stopped = b.state.z; run(b, 2, {reverse: 1});
      assert.equal(b.state.z, stopped);
      assert.ok(stopped < -.92);
      assert.ok(!b.reset().fallen && b.state.lean === 0);
    }
  }
});

test('ballistic flight preserves roll and pitch angular momentum with no tyre steering in midair', () => {
  const b = createBikePhysics({height: flat});
  Object.assign(b.state, {y: 4, grounded: false, vy: 1, speed: 6, lean: .15, leanVelocity: .2,
    pitch: .25, pitchVelocity: -.1});
  run(b, .5, {steer: 1, brake: 1});
  approximately(b.state.y, 4 + .5 - .5 * 9.80665 * .5**2, 1e-12);
  approximately(b.state.pitch, .2, 1e-12);
  approximately(b.state.lean, .25, 1e-12);
  assert.equal(b.state.heading, 0); assert.equal(b.state.x, 0); assert.equal(b.state.footSupport, 0);
  run(b, 1, {});
  assert.equal(b.state.fallReason, 'landing'); assert.ok(b.state.grounded);
});

test('adverse camber uses more grip than a turn banked toward the same rider', () => {
  const grip = crossGrade => {
    const b = createBikePhysics({height: x => x * crossGrade});
    b.state.speed = 8;
    const s = run(b, 1, {steer: .7, pedal: .6});
    assert.ok(!s.fallen && !s.slipping);
    return s.gripUsage;
  };
  assert.ok(grip(.12) > grip(0) + .12);
  assert.ok(grip(0) > grip(-.12) + .12);
});

test('falls agree across frame rates, finite controls and tab suspension', () => {
  const outcome = fps => {
    const b = createBikePhysics({height: flat, friction: .47});
    b.state.speed = 8;
    run(b, 4, {steer: 1, pedal: 1}, fps);
    assert.ok(b.state.fallen);
    return {...b.state};
  };
  assert.deepEqual(outcome(24), outcome(144));
  const b = createBikePhysics({height: flat}), ordinary = createBikePhysics({height: flat});
  b.update(100, {pedal: 1}); ordinary.update(.25, {pedal: 1});
  assert.deepEqual(b.state, ordinary.state);
  b.update(NaN); b.update(Infinity); b.update(-1);
  assert.deepEqual(b.state, ordinary.state);
  b.update(.25, {steer: NaN, brake: NaN, pedal: NaN});
  assert.ok(Object.values(b.state).every(value => typeof value !== 'number' || Number.isFinite(value)));
});

test('uncontrolled fast rollback on a steep grade exceeds walking support', () => {
  const b = createBikePhysics({height: (_, z) => .33 * z});
  run(b, 2, {});
  assert.ok(b.state.fallen && b.state.fallReason === 'balance');
});
