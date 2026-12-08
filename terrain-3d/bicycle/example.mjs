import { createBikePhysics } from './cycle-physics.js';

// Give the same rider the same ten seconds of pedalling on three new terrains.
for (const grade of [-0.05, 0, 0.05]) {
  const bike = createBikePhysics({ height: (x, z) => grade * z });
  for (let frame = 0; frame < 600; frame++) {
    bike.update(1 / 60, { pedal: 0.85 });
  }
  const { z, speed } = bike.state;
  console.log(`Grade ${grade * 100}%: ${z.toFixed(1)} m traveled, ${(speed * 3.6).toFixed(1)} km/h`);
}
