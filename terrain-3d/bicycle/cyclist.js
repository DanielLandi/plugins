// All dimensions are metres. The bicycle points along +Z, with the rider's right at +X.
export function createCyclist(T) {
  const v = (x, y, z) => new T.Vector3(x, y, z);
  const up = v(0, 1, 0);
  const tau = 2 * Math.PI;
  const radius = 0.36,
    wheelbase = 1.17,
    spindleY = 0.325,
    crankLength = 0.17;
  const geometries = new Set(),
    materials = new Set();
  function paint(color, metalness = 0, roughness = 0.75) {
    const material = new T.MeshStandardMaterial({ color, metalness, roughness });
    materials.add(material);
    return material;
  }
  const rubber = paint(0x242729),
    charcoal = paint(0x343e41),
    shoeColor = paint(0x354448);
  const alloy = paint(0xa8b6b6, 0.66, 0.33),
    steel = paint(0x657676, 0.57, 0.44);
  const frame = paint(0x146f72, 0.4, 0.32),
    frameTrim = paint(0x96ded1, 0.25, 0.35);
  const orange = paint(0xf6a34f),
    jersey = paint(0xc95a40),
    jerseyDark = paint(0x8e3f36);
  const bib = paint(0x2c3742),
    sock = paint(0xd5cfb9),
    skin = paint(0xb97d60);
  const lip = paint(0x8b594a),
    helmet = paint(0xe8b44e, 0.08, 0.46);
  const darkLens = paint(0x304951, 0.32, 0.28),
    pack = paint(0x495e53);
  function node(parent, name) {
    const g = new T.Group();
    g.name = name;
    parent?.add(g);
    return g;
  }
  const group = node(null, 'Trail cyclist'),
    rig = node(group, 'Bicycle pitch and lean');
  function mesh(parent, geo, mat, name = '') {
    geometries.add(geo);
    const m = new T.Mesh(geo, mat);
    m.name = name;
    m.castShadow = true;
    parent.add(m);
    return m;
  }
  const sphere = new T.SphereGeometry(1, 14, 10);
  const cylinder = new T.CylinderGeometry(1, 1, 1, 10);
  function oval(p, pos, dims, mat) {
    const m = mesh(p, sphere, mat);
    m.position.copy(pos);
    m.scale.copy(dims);
    return m;
  }
  const alignment = v(0, 0, 0);
  function align(m, a, b, r = 1) {
    alignment.subVectors(b, a);
    m.position.copy(a).addScaledVector(alignment, 0.5);
    m.scale.set(r, alignment.length(), r);
    m.quaternion.setFromUnitVectors(up, alignment.normalize());
    return m;
  }
  function rod(p, a, b, radius, mat) {
    return align(mesh(p, cylinder, mat), a, b, radius);
  }
  function ring(p, center, radius, thickness, mat, segments = 52) {
    const m = mesh(p, new T.TorusGeometry(radius, thickness, 6, segments), mat);
    m.rotation.y = Math.PI / 2;
    m.position.copy(center);
    return m;
  }
  function box(p, pos, dims, mat) {
    const m = mesh(p, new T.BoxGeometry(dims.x, dims.y, dims.z), mat);
    m.position.copy(pos);
    return m;
  }
  function line(p, pts, r, mat) {
    const path = new T.CatmullRomCurve3(pts);
    return mesh(p, new T.TubeGeometry(path, 24, r, 5, false), mat);
  }
  // Combine pieces with the same finish on each rigid part to keep draw calls bounded.
  function bake(p) {
    const batches = new Map();
    for (const m of p.children.slice()) {
      if (!m.isMesh) continue;
      const data = batches.get(m.material) || { positions: [], normals: [] };
      batches.set(m.material, data);
      m.updateMatrix();
      const g = m.geometry;
      const pos = g.attributes.position,
        normal = g.attributes.normal,
        index = g.index;
      const count = index ? index.count : pos.count;
      const vertex = v(0, 0, 0),
        n = v(0, 0, 0),
        nm = new T.Matrix3().getNormalMatrix(m.matrix);
      for (let i = 0; i < count; ++i) {
        const j = index ? index.getX(i) : i;
        vertex.fromBufferAttribute(pos, j).applyMatrix4(m.matrix);
        n.fromBufferAttribute(normal, j).applyNormalMatrix(nm);
        data.positions.push(vertex.x, vertex.y, vertex.z);
        data.normals.push(n.x, n.y, n.z);
      }
      p.remove(m);
    }
    for (const [mat, data] of batches) {
      const g = new T.BufferGeometry();
      g.setAttribute('position', new T.Float32BufferAttribute(data.positions, 3));
      g.setAttribute('normal', new T.Float32BufferAttribute(data.normals, 3));
      mesh(p, g, mat);
    }
  }
  const rear = v(0, radius, -wheelbase / 2),
    front = v(0, radius, wheelbase / 2);
  const spindle = v(0, spindleY, -0.14),
    seat = v(0, 0.785, -0.315);
  const head = v(0, 0.875, 0.36),
    crown = v(0, 0.742, 0.415);
  const chassis = node(rig, 'Teal hardtail frame');
  rod(chassis, seat, spindle, 0.026, frame);
  rod(chassis, seat, head, 0.031, frame);
  rod(chassis, spindle, crown, 0.041, frame);
  rod(chassis, head, crown, 0.039, frame);
  rod(chassis, seat, v(0, 1.035, -0.384), 0.016, charcoal);
  const saddle = oval(chassis, v(0, 1.052, -0.36), v(0.085, 0.032, 0.142), rubber);
  saddle.rotation.x = 0.05;
  oval(chassis, v(0, 1.047, -0.235), v(0.038, 0.022, 0.098), rubber);
  rod(chassis, v(0, 0.509, 0.12), v(0, 0.562, 0.191), 0.042, frameTrim);
  for (const side of [-1, 1]) {
    const dropout = v(side * 0.071, rear.y, rear.z);
    rod(chassis, dropout, v(side * 0.033, seat.y, seat.z), 0.016, frame);
    rod(chassis, dropout, v(side * 0.044, spindle.y, spindle.z), 0.018, frame);
    rod(chassis, v(side * 0.039, 1.018, -0.4), v(side * 0.039, 1.03, -0.27), 0.004, alloy);
  }
  // Bottle and cage follow the down tube.
  const bottleBottom = v(0, 0.468, -0.005),
    bottleTop = v(0, 0.58, 0.142);
  rod(chassis, bottleBottom, bottleTop, 0.034, sock);
  rod(chassis, bottleTop, v(0, 0.595, 0.162), 0.022, charcoal);
  rod(chassis, v(0.03, 0.484, 0.013), v(0.03, 0.551, 0.1), 0.004, charcoal);
  // A single-chainring drivetrain with two chain spans and a derailleur cage.
  ring(chassis, v(0.112, spindle.y, spindle.z), 0.074, 0.005, steel, 42);
  for (let i = 0; i < 5; ++i)
    ring(chassis, v(0.075 + i * 0.006, rear.y, rear.z), 0.071 - i * 0.009, 0.004, steel, 36);
  const cage = v(0.112, rear.y - 0.095, rear.z + 0.02);
  ring(chassis, cage, 0.019, 0.004, charcoal, 18);
  rod(chassis, v(cage.x, rear.y, rear.z), cage, 0.012, charcoal);
  rod(chassis, v(0.11, rear.y + 0.047, rear.z), v(0.112, spindle.y + 0.074, spindle.z), 0.0037, steel);
  rod(chassis, v(cage.x, cage.y - 0.018, cage.z), v(0.112, spindle.y - 0.074, spindle.z), 0.0037, steel);
  bake(chassis);

  const fork = node(rig, 'Steering fork');
  fork.position.copy(head);
  const forkStatic = node(fork, 'Suspension and cockpit');
  function atFork(p) {
    return p.clone().sub(head);
  }
  for (const side of [-1, 1]) {
    rod(
      forkStatic,
      atFork(v(side * 0.078, front.y, front.z)),
      atFork(v(side * 0.078, 0.58, 0.484)),
      0.023,
      charcoal,
    );
    rod(
      forkStatic,
      atFork(v(side * 0.078, 0.58, 0.484)),
      atFork(v(side * 0.078, crown.y, crown.z)),
      0.016,
      alloy,
    );
  }
  rod(forkStatic, atFork(v(-0.081, crown.y, crown.z)), atFork(v(0.081, crown.y, crown.z)), 0.022, charcoal);
  rod(forkStatic, atFork(crown), v(0, 0.049, -0.017), 0.02, steel);
  rod(forkStatic, v(0, 0.049, -0.017), v(0, 0.078, 0.042), 0.019, charcoal);
  const grip = (side) => v(side * 0.333, 0.1, -0.015);
  for (const side of [-1, 1]) {
    const turn = v(side * 0.125, 0.083, 0.036),
      barEnd = v(side * 0.379, 0.102, -0.027);
    rod(forkStatic, v(0, 0.078, 0.042), turn, 0.014, charcoal);
    rod(forkStatic, turn, barEnd, 0.012, charcoal);
    rod(forkStatic, v(side * 0.285, 0.098, -0.003), barEnd, 0.018, rubber);
    rod(forkStatic, v(side * 0.263, 0.097, -0.002), v(side * 0.324, 0.06, 0.047), 0.006, alloy);
    line(
      forkStatic,
      [v(side * 0.264, 0.079, 0.024), v(side * 0.14, -0.014, 0.14), v(0.027, -0.19, 0.04)],
      0.0035,
      rubber,
    );
  }
  bake(forkStatic);
  const steeringAxis = v(0, 1, -0.42).normalize();
  function wheel(p, center, name) {
    const hub = node(p, name);
    hub.position.copy(center);
    ring(hub, v(0, 0, 0), radius - 0.032, 0.032, rubber, 72);
    ring(hub, v(0, 0, 0), 0.308, 0.012, charcoal, 72);
    ring(hub, v(-0.054, 0, 0), 0.08, 0.0065, alloy, 36);
    rod(hub, v(-0.071, 0, 0), v(0.071, 0, 0), 0.023, steel);
    for (let i = 0; i < 28; ++i) {
      const a = (tau * i) / 28,
        side = i % 2 ? 1 : -1,
        b = a + 0.54 * side;
      rod(
        hub,
        v(side * 0.04, 0.024 * Math.cos(b), 0.024 * Math.sin(b)),
        v(side * 0.004, 0.306 * Math.cos(a), 0.306 * Math.sin(a)),
        0.002,
        steel,
      );
      if (i % 4 === 0)
        rod(hub, v(-0.054, 0, 0), v(-0.054, 0.079 * Math.cos(a), 0.079 * Math.sin(a)), 0.004, alloy);
    }
    for (let i = 0; i < 44; ++i) {
      const a = (tau * i) / 44;
      const tread = box(
        hub,
        v((i % 2 ? 1 : -1) * 0.014, 0.354 * Math.cos(a), 0.354 * Math.sin(a)),
        v(0.024, 0.011, 0.023),
        charcoal,
      );
      tread.rotation.x = a;
    }
    for (const side of [-1, 1]) {
      const mark = box(hub, v(side * 0.014, 0.305, 0), v(0.003, 0.01, 0.056), frameTrim);
      mark.rotation.x = -0.05;
    }
    bake(hub);
    return hub;
  }
  const rearWheel = wheel(rig, rear, 'Rear wheel'),
    frontWheel = wheel(fork, atFork(front), 'Front wheel');
  const crank = node(rig, 'Crank arms');
  crank.position.copy(spindle);
  for (const side of [-1, 1]) {
    const end = v(side * 0.145, -crankLength * side, 0);
    rod(crank, v(side * 0.088, 0, 0), end, 0.012, charcoal);
    rod(crank, end, v(side * 0.183, end.y, end.z), 0.005, alloy);
  }
  bake(crank);
  const pedals = [-1, 1].map((side) => {
    const platform = node(rig, side < 0 ? 'Left pedal' : 'Right pedal');
    box(platform, v(0, 0, 0), v(0.083, 0.015, 0.086), charcoal);
    return platform;
  });

  // Shaped elliptical cross-sections form a tapered jersey and bib, with a real waist and neck.
  function garment(p, rings, mat) {
    const positions = [],
      indices = [];
    const n = 18;
    for (const [y, z, rx, rz] of rings) {
      for (let j = 0; j < n; ++j) {
        const angle = (tau * j) / n;
        positions.push(rx * Math.cos(angle), y, z + rz * Math.sin(angle));
      }
    }
    for (let k = 0; k < rings.length - 1; ++k)
      for (let j = 0; j < n; ++j) {
        const a = k * n + j,
          b = k * n + ((j + 1) % n);
        indices.push(a, a + n, b, b, a + n, b + n);
      }
    const g = new T.BufferGeometry();
    g.setAttribute('position', new T.Float32BufferAttribute(positions, 3));
    g.setIndex(indices);
    g.computeVertexNormals();
    return mesh(p, g, mat);
  }
  const upper = node(rig, 'Cyclist upper body');
  const body = node(upper, 'Jersey head and helmet');
  // The pelvis stays over the saddle as the torso reaches forward toward the stem.
  const torsoReach = 0.62;
  body.matrixAutoUpdate = false;
  body.matrix.set(1, 0, 0, 0, 0, 1, 0, 0, 0, torsoReach, 1, 0, 0, 0, 0, 1);
  garment(
    body,
    [
      [-0.07, -0.02, 0.063, 0.06],
      [0, -0.018, 0.133, 0.115],
      [0.1, 0.014, 0.122, 0.099],
      [0.14, 0.047, 0.12, 0.087],
    ],
    bib,
  );
  garment(
    body,
    [
      [0.077, 0.008, 0.127, 0.103],
      [0.12, 0.039, 0.121, 0.106],
      [0.22, 0.105, 0.139, 0.113],
      [0.33, 0.176, 0.17, 0.126],
      [0.365, 0.17, 0.172, 0.112],
      [0.387, 0.16, 0.145, 0.098],
      [0.403, 0.172, 0.104, 0.083],
      [0.416, 0.180, 0.06, 0.058],
    ],
    jersey,
  );
  for (const side of [-1, 1]) {
    line(
      body,
      [v(side * 0.103, 0.16, 0.008), v(side * 0.139, 0.32, 0.088), v(side * 0.118, 0.39, 0.175)],
      0.014,
      charcoal,
    );
  }
  const backpack = oval(body, v(0, 0.265, 0.003), v(0.113, 0.173, 0.069), pack);
  backpack.rotation.x = 0.55;
  const packTrim = oval(body, v(0, 0.277, -0.04), v(0.083, 0.103, 0.033), charcoal);
  packTrim.rotation.x = 0.53;
  line(body, [v(0, 0.225, -0.068), v(0, 0.276, -0.071), v(0, 0.32, -0.053)], 0.006, orange);
  // The collar sits on the shoulder girdle. The nape grows out of the upper
  // back and follows the jaw, separately from the forward tilt of the torso.
  garment(
    body,
    [
      [0.411, 0.179, 0.072, 0.065],
      [0.418, 0.180, 0.059, 0.056],
    ],
    jerseyDark,
  );
  const neck = node(upper, 'Nape and jaw transition');
  garment(
    neck,
    [
      [0.39, 0.412, 0.055, 0.058],
      [0.414, 0.440, 0.052, 0.054],
      [0.438, 0.461, 0.046, 0.047],
      [0.456, 0.4765, 0.052, 0.05],
    ],
    skin,
  );
  bake(neck);
  const headPivot = node(upper, 'Head anchor');
  headPivot.position.set(0, 0.499, 0.4855);
  const headShell = node(headPivot, 'Face and vented helmet');
  garment(
    headShell,
    [
      [-0.093, 0.03, 0.027, 0.029],
      [-0.08, 0.017, 0.056, 0.055],
      [-0.059, 0.006, 0.071, 0.073],
      [-0.033, 0.002, 0.077, 0.078],
      [-0.007, 0, 0.081, 0.085],
      [0.033, -0.002, 0.083, 0.087],
      [0.071, -0.007, 0.083, 0.083],
      [0.099, -0.012, 0.061, 0.065],
      [0.113, -0.012, 0.008, 0.011],
    ],
    skin,
  );
  const nose = oval(headShell, v(0, -0.002, 0.086), v(0.015, 0.021, 0.02), skin);
  nose.rotation.x = -0.24;
  oval(headShell, v(0, -0.043, 0.081), v(0.021, 0.003, 0.004), lip);
  rod(headShell, v(-0.019, 0.023, 0.085), v(0.019, 0.023, 0.085), 0.004, charcoal);
  for (const s of [-1, 1]) {
    oval(headShell, v(s * 0.078, -0.004, -0.001), v(0.015, 0.023, 0.014), skin);
    const lens = oval(headShell, v(s * 0.039, 0.023, 0.073), v(0.043, 0.017, 0.012), darkLens);
    lens.rotation.y = s * 0.41;
    rod(headShell, v(s * 0.064, 0.026, 0.062), v(s * 0.086, 0.019, -0.016), 0.004, charcoal);
    line(
      headShell,
      [v(s * 0.086, 0.052, 0.032), v(s * 0.075, -0.043, 0.01), v(s * 0.042, -0.083, 0.025)],
      0.0045,
      rubber,
    );
    line(
      headShell,
      [v(s * 0.079, 0.044, -0.061), v(s * 0.08, -0.015, -0.035), v(s * 0.075, -0.043, 0.01)],
      0.004,
      rubber,
    );
  }
  // Raised shell ribs over a recessed foam liner leave real channels in the helmet.
  oval(headShell, v(0, 0.067, -0.015), v(0.1, 0.07, 0.119), charcoal);
  oval(headShell, v(0, 0.065, 0.083), v(0.091, 0.009, 0.052), helmet);
  const shellBands = [
    [0, 0.039, 0.075, 0.075],
    [0.054, 0.027, 0.071, 0.063],
    [0.086, 0.017, 0.063, 0.046],
  ];
  for (const [x, w, hp, hh] of shellBands)
    for (const side of x === 0 ? [1] : [-1, 1]) {
      const band = oval(headShell, v(side * x, hp, -0.017), v(w, hh, 0.122 - x * 0.24), helmet);
      band.rotation.z = -side * x * 2.45;
    }
  for (const side of [-1, 1]) {
    const edge = oval(headShell, v(side * 0.085, 0.061, -0.013), v(0.016, 0.019, 0.077), helmet);
    edge.rotation.x = 0.12;
  }
  bake(body);
  bake(headShell);

  // Segments use joint centres and taper toward wrist, knee and ankle.
  function limb(parent, name, sections, cap = 0) {
    const g = node(parent, name);
    if (cap > 0) oval(g, v(0, 0, 0), v(sections[0][2], cap, sections[0][2]), sections[0][4]);
    for (const [lo, hi, r0, r1, mat] of sections) {
      const geo = new T.CylinderGeometry(r1, r0, hi - lo, 12);
      const m = mesh(g, geo, mat);
      m.position.y = (lo + hi) / 2;
    }
    bake(g);
    return g;
  }
  function poseSegment(g, a, b) {
    alignment.subVectors(b, a);
    g.position.copy(a);
    g.scale.y = alignment.length();
    g.quaternion.setFromUnitVectors(up, alignment.normalize());
  }
  const limbs = [-1, 1].map((s) => {
    const thigh = limb(
      rig,
      'Thigh',
      [
        [0, 0.17, 0.079, 0.084, bib],
        [0.17, 0.67, 0.084, 0.059, bib],
        [0.67, 0.72, 0.06, 0.059, jerseyDark],
        [0.72, 1, 0.058, 0.046, skin],
      ],
      0.12,
    );
    const shin = limb(rig, 'Shin', [
      [0, 0.12, 0.047, 0.048, skin],
      [0.12, 0.36, 0.048, 0.054, skin],
      [0.36, 0.76, 0.054, 0.032, skin],
      [0.76, 1, 0.035, 0.03, sock],
    ]);
    const knee = oval(rig, v(0, 0, 0), v(0.045, 0.051, 0.046), skin);
    const upperArm = limb(
      rig,
      'Upper arm',
      [
        [0, 0.25, 0.056, 0.059, jersey],
        [0.25, 0.57, 0.059, 0.046, jersey],
        [0.57, 0.65, 0.047, 0.044, orange],
        [0.65, 1, 0.042, 0.034, skin],
      ],
      0.15,
    );
    const forearm = limb(rig, 'Forearm', [
      [0, 0.31, 0.034, 0.04, skin],
      [0.31, 0.86, 0.04, 0.023, skin],
      [0.86, 1, 0.025, 0.026, charcoal],
    ]);
    const elbow = oval(rig, v(0, 0, 0), v(0.035, 0.037, 0.035), skin);
    const hand = node(rig, s < 0 ? 'Left gloved hand' : 'Right gloved hand');
    oval(hand, v(0, 0.012, -0.005), v(0.038, 0.028, 0.043), charcoal);
    for (let finger = 0; finger < 4; ++finger) {
      const x = s * (0.022 - finger * 0.013);
      rod(hand, v(x, 0.011, 0.016), v(x, -0.014, 0.026), 0.0065, skin);
    }
    oval(hand, v(-s * 0.023, -0.005, -0.013), v(0.013, 0.018, 0.02), charcoal);
    bake(hand);
    const shoe = node(rig, s < 0 ? 'Left shoe sole' : 'Right shoe sole');
    oval(shoe, v(0, 0.015, -0.021), v(0.049, 0.015, 0.122), rubber);
    oval(shoe, v(0, 0.041, -0.032), v(0.047, 0.039, 0.111), shoeColor);
    oval(shoe, v(0, 0.061, -0.086), v(0.039, 0.037, 0.054), shoeColor);
    for (const z of [-0.04, -0.013, 0.014])
      rod(shoe, v(-0.026, 0.077, z), v(0.026, 0.077, z + 0.004), 0.0045, sock);
    bake(shoe);
    return { s, thigh, shin, knee, upperArm, forearm, elbow, hand, shoe };
  });
  const chase = node(upper, 'Chase target');
  chase.position.set(0, 0.24, 0.1);
  const bar = node(fork, 'Handlebar anchor');
  bar.position.set(0, 0.078, 0.042);
  const poleVector = v(0, 0, 0),
    axis = v(0, 0, 0);
  function joint(a, b, pole, first, second, result) {
    axis.subVectors(b, a);
    const d = Math.max(0.0001, axis.length());
    axis.multiplyScalar(1 / d);
    poleVector.copy(pole).addScaledVector(axis, -pole.dot(axis)).normalize();
    const along = Math.max(0, Math.min(first, (first * first - second * second + d * d) / (2 * d)));
    return result
      .copy(a)
      .addScaledVector(axis, along)
      .addScaledVector(poleVector, Math.sqrt(Math.max(0, first * first - along * along)));
  }
  const hip = v(0, 0, 0),
    ankle = v(0, 0, 0),
    shoulder = v(0, 0, 0);
  const kneeAt = v(0, 0, 0),
    elbowAt = v(0, 0, 0),
    gripAt = v(0, 0, 0),
    pole = v(0, 0, 0);
  const plantGround = v(0, 0, 0),
    target = v(0, 0, 0),
    localNormal = v(0, 0, 0),
    forward = v(0, 0, 0);
  const basis = new T.Matrix4(),
    right = v(0, 0, 0),
    rigRotation = new T.Quaternion(),
    plantRotation = new T.Quaternion();
  let planted = 0,
    firstUpdate = true;
  function update(state, dt = 1 / 60, groundHeight) {
    const {
      x = 0,
      y = 0,
      z = 0,
      heading = 0,
      steer = 0,
      pitch = 0,
      lean = 0,
      speed = 0,
      grounded = true,
      wheelAngle = 0,
      pedalAngle = 0,
    } = state;
    const speedAbs = Math.abs(speed);
    const t = Math.max(0, Math.min(1, (0.86 - speedAbs) / 0.66));
    const aim = grounded && !state.fallen ? (state.footSupport ?? t * t * (3 - 2 * t)) : 0;
    planted = firstUpdate || dt === 0
      ? aim
      : planted + (aim - planted) * (1 - Math.exp(-Math.min(Math.max(dt, 0), 0.25) * 9));
    firstUpdate = false;
    if (Math.abs(planted - aim) < 0.0006) planted = aim;
    // During a fall the rider comes off the saddle and releases the bars.
    // Use the simulated roll as the pose clock so airborne and slow falls agree.
    const spill = state.fallen ? T.MathUtils.smoothstep(Math.abs(lean), 0.28, 1.35) : 0;
    const fallSide = Math.sign(lean);
    group.position.set(x, y, z);
    group.rotation.y = heading;
    rig.rotation.order = 'ZXY';
    rig.rotation.z = -lean + planted * 0.082;
    rig.rotation.x = -pitch;
    fork.quaternion.setFromAxisAngle(steeringAxis, steer);
    rearWheel.rotation.x = frontWheel.rotation.x = wheelAngle;
    crank.rotation.x = pedalAngle;
    const bob = Math.cos(2 * pedalAngle) * 0.008 * (1 - planted) * Math.min(1, speedAbs);
    upper.position.set(-0.055 * planted + fallSide * 0.10 * spill,
      1.13 - 0.143 * planted + bob + 0.17 * spill, -0.312 + 0.135 * planted - 0.13 * spill);
    upper.rotation.z = planted * 0.018 + (1 - planted) * Math.sin(pedalAngle) * 0.012 - fallSide * .58 * spill;
    upper.rotation.x = planted * -0.085;
    upper.updateMatrix();
    fork.updateMatrix();
    rig.updateWorldMatrix(true, false);
    rig.getWorldQuaternion(rigRotation).invert();
    // Terrain-normal alignment makes the planted sole contact both heel and toe on an incline.
    for (let i = 0; i < limbs.length; ++i) {
      const l = limbs[i],
        s = l.s,
        pedal = pedals[i];
      pedal.position.set(
        s * 0.168,
        spindle.y - s * crankLength * Math.cos(pedalAngle),
        spindle.z - s * crankLength * Math.sin(pedalAngle),
      );
      const rocking = -s * 0.11 * Math.sin(pedalAngle) * (1 - planted);
      pedal.rotation.x = rocking;
      l.shoe.position.copy(pedal.position);
      l.shoe.position.y += 0.01;
      l.shoe.position.x += s * 0.12 * spill;
      l.shoe.position.z -= (s === fallSide ? 0.08 : 0.25) * spill;
      l.shoe.rotation.set(rocking, 0, 0);
      if (s < 0 && planted > 0) {
        target.set(-0.34, 0, -0.146).applyAxisAngle(up, heading);
        const wx = x + target.x,
          wz = z + target.z;
        const sample = (a, b) => {
          const h = groundHeight?.(a, b);
          return Number.isFinite(h) ? h : y;
        };
        plantGround.set(wx, sample(wx, wz), wz);
        localNormal
          .set(
            sample(wx - 0.05, wz) - sample(wx + 0.05, wz),
            0.1,
            sample(wx, wz - 0.05) - sample(wx, wz + 0.05),
          )
          .normalize();
        forward.set(Math.sin(heading), 0, Math.cos(heading));
        right.crossVectors(localNormal, forward).normalize();
        forward.crossVectors(right, localNormal).normalize();
        basis.makeBasis(right, localNormal, forward);
        plantRotation.setFromRotationMatrix(basis).premultiply(rigRotation);
        rig.worldToLocal(plantGround);
        l.shoe.position.lerp(plantGround, planted);
        l.shoe.position.y += 0.065 * Math.sin(Math.PI * planted);
        l.shoe.quaternion.slerp(plantRotation, planted);
      }
      ankle.set(0, 0.084, -0.087).applyQuaternion(l.shoe.quaternion).add(l.shoe.position);
      hip.set(s * 0.095, 0, -0.005).applyMatrix4(upper.matrix);
      joint(hip, ankle, pole.set(s * 0.13, 0.01, 1), 0.469, 0.458, kneeAt);
      l.knee.position.copy(kneeAt);
      poseSegment(l.thigh, hip, kneeAt);
      poseSegment(l.shin, kneeAt, ankle);
      gripAt.copy(grip(s)).applyMatrix4(fork.matrix);
      gripAt.x += s * 0.12 * spill;
      gripAt.y += 0.20 * spill;
      gripAt.z -= 0.16 * spill;
      shoulder.set(s * 0.155, 0.352, 0.173 + torsoReach * 0.352).applyMatrix4(upper.matrix);
      // Relaxed elbows point down and out while the fingers stay wrapped around the grips.
      joint(shoulder, gripAt, pole.set(s * 0.57, -0.4, -0.84), 0.322, 0.309, elbowAt);
      l.elbow.position.copy(elbowAt);
      poseSegment(l.upperArm, shoulder, elbowAt);
      poseSegment(l.forearm, elbowAt, gripAt);
      l.hand.position.copy(gripAt);
      l.hand.quaternion.copy(fork.quaternion);
    }
    if (state.fallen && grounded && groundHeight) {
      // The side of the rider, handlebars and pedals become ground contacts.
      // Sample their world positions on the actual slope before placing the rig.
      let lift = 0;
      const support = (part, radius) => {
        part.getWorldPosition(target);
        lift = Math.max(lift, groundHeight(target.x, target.z) + radius - target.y);
      };
      support(headPivot, 0.10);
      for (const l of limbs) {
        support(l.hand, 0.05);
        support(l.elbow, 0.045);
        support(l.knee, 0.05);
        support(l.shoe, 0.05);
      }
      group.position.y += lift;
    }
  }
  const headPoint = v(0, 0, 0),
    chasePoint = v(0, 0, 0),
    barPoint = v(0, 0, 0);
  const cameraAnchors = { head: headPoint, chaseTarget: chasePoint, handlebar: barPoint };
  function anchors() {
    headPivot.getWorldPosition(headPoint);
    chase.getWorldPosition(chasePoint);
    bar.getWorldPosition(barPoint);
    return cameraAnchors;
  }
  function dispose() {
    group.removeFromParent();
    for (const geo of geometries) geo.dispose();
    for (const material of materials) material.dispose();
  }
  return { group, update, anchors, dispose };
}
