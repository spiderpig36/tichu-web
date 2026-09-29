/** Generate articulated, card-inspired creatures without requiring a graphics context. */
import * as T from "../frontend/node_modules/three/build/three.module.js";
import { mergeGeometries } from "../frontend/node_modules/three/examples/jsm/utils/BufferGeometryUtils.js";
import { GLTFExporter } from "../frontend/node_modules/three/examples/jsm/exporters/GLTFExporter.js";
import { writeFileSync } from "node:fs";
import { fileURLToPath } from "node:url";

/** Provide the Blob reader used by Three's exporter in a Node process. */
class BlobReader {
  /** Read binary GLB output. @param blob Blob to read. */
  async readAsArrayBuffer(blob) {
    this.result = await blob.arrayBuffer();
    this.onloadend?.();
  }
  /** Read an embedded buffer. @param blob Blob to read. */
  async readAsDataURL(blob) {
    this.result = `data:${blob.type};base64,${Buffer.from(await blob.arrayBuffer()).toString("base64")}`;
    this.onloadend?.();
  }
}
globalThis.FileReader = BlobReader;
/** Create a rough surface. @param color Base color. @param roughness Surface roughness. @returns Material. */
const mat = (color, roughness = 0.55) =>
  new T.MeshStandardMaterial({ color, roughness });
const jade = mat("#248750"),
  dark = mat("#173e30"),
  gold = mat("#e5b44b"),
  ivory = mat("#eee4c7"),
  ink = mat("#111d21"),
  red = mat("#b73528"),
  blue = mat("#285d95"),
  teal = mat("#338a94"),
  bark = mat("#69412b");
const exporter = new GLTFExporter();
let serial = 0;

/** Add a named ellipsoid. @param parent Parent node. @param name Part name. @param p Position. @param scale Radii. @param material Surface. @returns Mesh. */
function oval(parent, name, p, scale, material) {
  const mesh = new T.Mesh(new T.SphereGeometry(1, 16, 10), material);
  mesh.name = `${name}_${serial++}`;
  mesh.position.set(...p);
  mesh.scale.set(...scale);
  parent.add(mesh);
  return mesh;
}
/** Add a curved tapered detail. @param parent Parent node. @param name Part name. @param points Centerline. @param radius Width. @param material Surface. @returns Mesh. */
function tube(parent, name, points, radius, material) {
  const curve = new T.CatmullRomCurve3(points.map((p) => new T.Vector3(...p)));
  const geometry = new T.TubeGeometry(curve, 24, radius, 7, false);
  const mesh = new T.Mesh(geometry, material);
  mesh.name = `${name}_${serial++}`;
  parent.add(mesh);
  return mesh;
}
/** Add a tapered beak or horn. @param parent Parent node. @param name Part name. @param from Base. @param to Tip. @param radius Base width. @param material Surface. @returns Mesh. */
function point(parent, name, from, to, radius, material) {
  const start = new T.Vector3(...from),
    end = new T.Vector3(...to),
    direction = end.clone().sub(start);
  const mesh = new T.Mesh(
    new T.ConeGeometry(radius, direction.length(), 12),
    material,
  );
  mesh.name = `${name}_${serial++}`;
  mesh.position.copy(start.add(end).multiplyScalar(0.5));
  mesh.quaternion.setFromUnitVectors(
    new T.Vector3(0, 1, 0),
    direction.normalize(),
  );
  parent.add(mesh);
  return mesh;
}
/** Create an articulation pivot. @param parent Parent node. @param name Stable track target. @param position Local position. @returns Group. */
function joint(parent, name, position) {
  const node = new T.Group();
  node.name = name;
  node.position.set(...position);
  parent.add(node);
  return node;
}
/** Generate a looping joint rotation. @param node Joint. @param axis Rotation axis. @param amount Swing amplitude. @param phase Phase offset. @returns Quaternion track. */
function swing(node, axis, amount, phase = 0) {
  const times = [],
    values = [];
  for (let i = 0; i <= 24; i++) {
    times.push(i / 12);
    values.push(
      ...new T.Quaternion()
        .setFromAxisAngle(
          new T.Vector3(...axis),
          amount * Math.sin((i / 24) * Math.PI * 2 + phase),
        )
        .toArray(),
    );
  }
  return new T.QuaternionKeyframeTrack(
    `${node.name}.quaternion`,
    times,
    values,
  );
}
/** Merge static surfaces within each joint to keep draw calls low.
 * @param root Model hierarchy retaining independently animated pivots.
 */
function batchSurfaces(root) {
  for (const child of [...root.children])
    if (!child.isMesh) batchSurfaces(child);
  const groups = new Map();
  for (const child of root.children) {
    if (!child.isMesh || child.morphTargetInfluences) continue;
    const meshes = groups.get(child.material) ?? [];
    meshes.push(child);
    groups.set(child.material, meshes);
  }
  for (const [material, meshes] of groups) {
    if (meshes.length < 2) continue;
    const geometries = meshes.map((mesh) => {
      mesh.updateMatrix();
      return mesh.geometry.clone().applyMatrix4(mesh.matrix);
    });
    const geometry = mergeGeometries(geometries);
    if (!geometry) throw new Error("Cannot merge creature surfaces");
    const mesh = new T.Mesh(geometry, material);
    mesh.name = `${root.name}_surface_${serial++}`;
    root.remove(...meshes);
    root.add(mesh);
    geometries.forEach((part) => part.dispose());
  }
}
/** Export a complete model and its loop. @param kind Asset name. @param root Scene root. @param tracks Animation tracks. */
async function save(kind, root, tracks) {
  batchSurfaces(root);
  root.name = `${kind}_root`;
  const animations = tracks.length
    ? [new T.AnimationClip("CreatureLoop", 2, tracks)]
    : [];
  const output = await exporter.parseAsync(root, { binary: true, animations });
  writeFileSync(
    fileURLToPath(
      new URL(`../frontend/public/models/${kind}.glb`, import.meta.url),
    ),
    Buffer.from(output),
  );
  console.log(
    `${kind}: ${output.byteLength} bytes, ${tracks.length} animated tracks`,
  );
}
/** Evaluate a travelling spinal wave. @param x Spine coordinate. @param t Seconds. @returns Lateral offset. */
function wave(x, t) {
  return 0.37 * Math.sin(1.65 * x - Math.PI * t);
}
/** Animate a detail along the deforming spine. @param node Detail pivot. @param x Longitudinal coordinate. @returns Position and rotation tracks. */
function spineTracks(node, x) {
  const times = [],
    positions = [],
    rotations = [];
  for (let i = 0; i <= 24; i++) {
    const t = i / 12;
    times.push(t);
    positions.push(x, 0.85, wave(x, t));
    rotations.push(
      ...new T.Quaternion()
        .setFromAxisAngle(
          new T.Vector3(0, 1, 0),
          -Math.atan(0.6105 * Math.cos(1.65 * x - Math.PI * t)),
        )
        .toArray(),
    );
  }
  return [
    new T.VectorKeyframeTrack(`${node.name}.position`, times, positions),
    new T.QuaternionKeyframeTrack(`${node.name}.quaternion`, times, rotations),
  ];
}

const dragon = new T.Group(),
  dragonTracks = [];
const vertices = [],
  normals = [],
  indices = [];
for (let i = 0; i <= 100; i++) {
  const x = -3.5 + i * 0.064,
    r = 0.025 + 0.21 * Math.min(1, i / 40);
  for (let j = 0; j <= 16; j++) {
    const a = (j / 16) * Math.PI * 2;
    vertices.push(x, 0.85 + Math.sin(a) * r, Math.cos(a) * r);
    normals.push(0, Math.sin(a), Math.cos(a));
    if (i < 100 && j < 16) {
      const k = i * 17 + j;
      indices.push(k, k + 17, k + 1, k + 1, k + 17, k + 18);
    }
  }
}
const skinGeo = new T.BufferGeometry();
skinGeo.setAttribute("position", new T.Float32BufferAttribute(vertices, 3));
skinGeo.setAttribute("normal", new T.Float32BufferAttribute(normals, 3));
skinGeo.setIndex(indices);
skinGeo.morphAttributes.position = [0, Math.PI / 2].map((phase) => {
  const points = vertices.slice();
  for (let i = 0; i < points.length; i += 3)
    points[i + 2] = 0.37 * Math.sin(points[i] * 1.65 - phase);
  for (let i = 0; i < points.length; i += 3) {
    points[i] = 0;
    points[i + 1] = 0;
  }
  return new T.Float32BufferAttribute(points, 3);
});
skinGeo.morphTargetsRelative = true;
const skin = new T.Mesh(skinGeo, jade);
skin.name = "Serpentine_body";
dragon.add(skin);
const times = [],
  weights = [];
for (let i = 0; i <= 24; i++) {
  times.push(i / 12);
  weights.push(Math.cos((i / 12) * Math.PI), Math.sin((i / 12) * Math.PI));
}
dragonTracks.push(
  new T.NumberKeyframeTrack(
    "Serpentine_body.morphTargetInfluences",
    times,
    weights,
  ),
);
for (let i = 0; i < 38; i++) {
  const x = -3.4 + (i / 37) * 6.1,
    r = 0.025 + 0.21 * Math.min(1, (x + 3.5) / 2.56),
    ring = joint(dragon, `Scale_ring_${i}`, [x, 0.85, 0]);
  for (let j = 0; j < 5; j++) {
    const a = (j / 5) * Math.PI * 2;
    const scale = oval(
      ring,
      "Jade_scale",
      [0, Math.sin(a) * r, Math.cos(a) * r],
      [0.105, 0.045, r * 0.52],
      (i + j) % 3 ? jade : dark,
    );
    scale.rotation.x = a - Math.PI / 2;
  }
  oval(ring, "Belly_plate", [0, -r, 0], [0.095, 0.035, r * 0.8], gold);
  tube(
    ring,
    "Dorsal_spine",
    [
      [0.04, r, 0],
      [-0.08, r + 0.18, 0],
      [-0.23, r + 0.24, 0],
    ],
    0.027,
    ivory,
  );
  if (i === 23 || i === 33) {
    for (const side of [-1, 1]) {
      tube(
        ring,
        "Bent_dragon_leg",
        [
          [0, 0, side * 0.12],
          [-0.18, -0.17, side * 0.38],
          [0.08, -0.37, side * 0.49],
        ],
        0.07,
        jade,
      );
      for (let toe = 0; toe < 3; toe++)
        tube(
          ring,
          "Curved_talon",
          [
            [0.08, -0.37, side * (0.43 + toe * 0.07)],
            [0.25, -0.4, side * (0.43 + toe * 0.07)],
            [0.31, -0.48, side * (0.43 + toe * 0.07)],
          ],
          0.019,
          ivory,
        );
    }
  }
  dragonTracks.push(...spineTracks(ring, x));
}
const head = joint(dragon, "Dragon_head", [2.7, 0.85, 0]);
oval(head, "Sculpted_skull", [0.1, 0.1, 0], [0.39, 0.28, 0.27], jade);
oval(head, "Long_muzzle", [0.42, -0.02, 0], [0.34, 0.14, 0.2], jade);
oval(head, "Mouth", [0.47, -0.13, 0], [0.3, 0.045, 0.18], red);
oval(head, "Lower_jaw", [0.42, -0.18, 0], [0.33, 0.045, 0.19], jade);
for (const side of [-1, 1]) {
  oval(head, "Amber_eye", [0.22, 0.19, side * 0.23], [0.09, 0.08, 0.035], gold);
  oval(
    head,
    "Slit_pupil",
    [0.24, 0.2, side * 0.26],
    [0.018, 0.055, 0.012],
    ink,
  );
  oval(
    head,
    "Eye_glint",
    [0.25, 0.222, side * 0.271],
    [0.008, 0.012, 0.007],
    ivory,
  );
  oval(head, "Nostril", [0.64, 0.065, side * 0.13], [0.04, 0.016, 0.025], ink);
  tube(
    head,
    "Brow",
    [
      [0.09, 0.26, side * 0.24],
      [0.25, 0.29, side * 0.25],
      [0.34, 0.24, side * 0.2],
    ],
    0.04,
    jade,
  );
  tube(
    head,
    "Antler",
    [
      [-0.03, 0.24, side * 0.16],
      [-0.22, 0.6, side * 0.27],
      [-0.11, 0.87, side * 0.36],
    ],
    0.045,
    ivory,
  );
  tube(
    head,
    "Antler_fork",
    [
      [-0.2, 0.55, side * 0.25],
      [-0.43, 0.7, side * 0.35],
      [-0.47, 0.83, side * 0.4],
    ],
    0.026,
    ivory,
  );
  tube(
    head,
    "Silk_whisker",
    [
      [0.58, 0.02, side * 0.16],
      [0.93, 0.08, side * 0.41],
      [0.75, 0.38, side * 0.66],
      [0.23, 0.37, side * 0.7],
    ],
    0.018,
    ivory,
  );
  for (let i = 0; i < 5; i++) {
    tube(
      head,
      "Cheek_mane",
      [
        [-0.07, 0.16 - i * 0.065, side * 0.23],
        [-0.4, -0.03 - i * 0.06, side * (0.34 + i * 0.025)],
        [-0.65, 0.11 - i * 0.07, side * (0.29 + i * 0.03)],
      ],
      0.026,
      ivory,
    );
    tube(
      head,
      "Fang",
      [
        [0.23 + i * 0.09, -0.08, side * 0.155],
        [0.25 + i * 0.09, -0.15, side * 0.155],
      ],
      0.015,
      ivory,
    );
  }
}
dragonTracks.push(...spineTracks(head, 2.7));
await save("dragon", dragon, dragonTracks);

for (const kind of ["bird", "phoenix"]) {
  const phoenix = kind === "phoenix",
    root = new T.Group(),
    tracks = [];
  oval(
    root,
    "Feathered_body",
    [0, 0.59, 0],
    [0.28, 0.31, 0.46],
    phoenix ? ink : jade,
  );
  oval(root, "Red_breast", [0, 0.61, 0.27], [0.23, 0.29, 0.26], red);
  const head = joint(
    root,
    phoenix ? "Phoenix_head" : "Bird_pecking_head",
    [0, 0.88, 0.38],
  );
  oval(head, "Crowned_head", [0, 0.05, 0.08], [0.2, 0.23, 0.21], red);
  point(head, "Golden_beak", [0, 0.025, 0.25], [0, -0.035, 0.49], 0.07, gold);
  for (const side of [-1, 1]) {
    oval(
      head,
      "White_eye",
      [side * 0.177, 0.09, 0.14],
      [0.044, 0.045, 0.039],
      ivory,
    );
    oval(head, "Pupil", [side * 0.209, 0.094, 0.15], [0.017, 0.025, 0.02], ink);
    oval(
      head,
      "Glint",
      [side * 0.22, 0.11, 0.16],
      [0.008, 0.009, 0.008],
      ivory,
    );
    tube(
      root,
      "Leg",
      [
        [side * 0.12, 0.4, 0],
        [side * 0.12, 0.16, 0.12],
      ],
      0.024,
      gold,
    );
    for (let toe = 0; toe < 3; toe++)
      tube(
        root,
        "Toe",
        [
          [side * 0.12, 0.16, 0.12],
          [side * 0.12 + (toe - 1) * 0.075, 0.15, 0.29],
        ],
        0.014,
        ink,
      );
    const wing = joint(root, `${kind}_wing_${side}`, [
      side * 0.19,
      0.72,
      -0.03,
    ]);
    for (let i = 0; i < 10; i++) {
      const feather = oval(
        wing,
        "Flight_feather",
        [side * (0.12 + i * 0.105), -i * 0.018, -0.11 - i * 0.047],
        [0.115, 0.035, 0.43 - i * 0.012],
        [jade, phoenix ? blue : dark, red][i % 3],
      );
      feather.rotation.y = side * (0.4 + i * 0.04);
      tube(
        wing,
        "Feather_shaft",
        [
          [side * (0.12 + i * 0.105), 0.04 - i * 0.018, 0.1 - i * 0.047],
          [side * (0.12 + i * 0.105), 0.04 - i * 0.018, -0.42 - i * 0.047],
        ],
        0.006,
        gold,
      );
    }
    for (let i = 0; i < 9; i++)
      oval(
        wing,
        "Wing_covert",
        [side * (0.05 + (i % 3) * 0.13), 0.075, -Math.floor(i / 3) * 0.13],
        [0.13, 0.04, 0.16],
        phoenix ? blue : jade,
      );
    if (phoenix) tracks.push(swing(wing, [0, 0, 1], side * 0.65));
    else {
      wing.rotation.z = -side * 1.15;
      wing.scale.set(0.4, 0.7, 0.75);
    }
  }
  for (let i = 0; i < 7; i++) {
    const tail = joint(root, `${kind}_tail_${i}`, [(i - 3) * 0.11, 0.5, -0.34]);
    if (phoenix) {
      tube(
        tail,
        "Curling_tail",
        [
          [0, 0, 0],
          [(i - 3) * 0.13, -0.12, -0.9],
          [(i - 3) * 0.24, -0.26, -1.7],
          [(i - 3) * 0.27, 0.13, -2.4],
          [(i - 3) * 0.19, 0.36, -2.55],
        ],
        0.045,
        [jade, red, blue, gold][i % 4],
      );
    } else
      oval(tail, "Fan_tail", [0, -0.01, -0.39], [0.075, 0.034, 0.46], jade);
    tracks.push(swing(tail, [1, 0, 0], 0.11, i * 0.45));
  }
  if (phoenix) {
    for (let i = 0; i < 3; i++)
      tube(
        head,
        "Fine_crest",
        [
          [0, 0.19, 0],
          [(i - 1) * 0.1, 0.43, -0.1],
          [(i - 1) * 0.18, 0.48, -0.25],
        ],
        0.017,
        ink,
      );
    tracks.push(swing(head, [0, 1, 0], 0.17));
  }
  await save(kind, root, tracks);
}

const dog = new T.Group(),
  dogTracks = [];
oval(dog, "Guardian_body", [0, 0.62, 0], [0.57, 0.32, 0.3], teal);
const dogHead = joint(dog, "Guardian_head", [0.46, 0.89, 0]);
oval(dogHead, "Broad_head", [0, 0.1, 0], [0.31, 0.3, 0.29], teal);
for (let i = 0; i < 15; i++) {
  const a = (i / 15) * Math.PI * 2;
  oval(
    dogHead,
    "Curled_mane",
    [-0.14, 0.1 + Math.sin(a) * 0.3, Math.cos(a) * 0.29],
    [0.15, 0.13, 0.12],
    ivory,
  );
}
oval(dogHead, "Soft_muzzle", [0.26, -0.01, 0], [0.22, 0.16, 0.23], ivory);
oval(dogHead, "Nose", [0.45, 0.05, 0], [0.075, 0.06, 0.1], ink);
for (const side of [-1, 1]) {
  oval(
    dogHead,
    "Amber_eye",
    [0.18, 0.21, side * 0.22],
    [0.074, 0.067, 0.051],
    gold,
  );
  oval(dogHead, "Pupil", [0.21, 0.22, side * 0.26], [0.024, 0.035, 0.016], ink);
  oval(
    dogHead,
    "Eye_glint",
    [0.22, 0.234, side * 0.276],
    [0.008, 0.01, 0.005],
    ivory,
  );
  oval(
    dogHead,
    "Folded_ear",
    [-0.13, 0.32, side * 0.23],
    [0.13, 0.14, 0.12],
    blue,
  );
  for (let i = 0; i < 4; i++)
    tube(
      dogHead,
      "Cheek_fur",
      [
        [-0.1, 0.04 + i * 0.055, side * 0.26],
        [-0.27, -0.02 + i * 0.055, side * 0.34],
        [-0.4, 0.03 + i * 0.055, side * 0.28],
      ],
      0.019,
      ivory,
    );
  for (const x of [-0.39, 0.37]) {
    const leg = joint(dog, `Dog_leg_${x}_${side}`, [x, 0.56, side * 0.22]);
    tube(
      leg,
      "Lower_leg",
      [
        [0, 0, 0],
        [0.03, -0.35, side * 0.025],
      ],
      0.09,
      teal,
    );
    oval(leg, "Paw", [0.1, -0.43, side * 0.025], [0.17, 0.1, 0.13], teal);
    for (let i = 0; i < 3; i++)
      oval(
        leg,
        "Claw",
        [0.23, -0.42, side * 0.025 + (i - 1) * 0.06],
        [0.052, 0.032, 0.02],
        ivory,
      );
    dogTracks.push(swing(leg, [0, 0, 1], 0.4, x * side > 0 ? 0 : Math.PI));
  }
}
const stick = joint(dog, "Carried_stick", [0.9, 0.8, 0]);
tube(
  stick,
  "Fetch_stick",
  [
    [0, 0, -0.56],
    [0.04, 0.025, -0.19],
    [-0.02, 0, 0.25],
    [0.02, 0.04, 0.58],
  ],
  0.042,
  bark,
);
tube(
  stick,
  "Twig_fork",
  [
    [-0.02, 0, 0.25],
    [-0.12, 0.14, 0.39],
    [-0.17, 0.23, 0.48],
  ],
  0.022,
  bark,
);
for (let i = 0; i < 9; i++)
  oval(
    stick,
    "Bark_knot",
    [0.02, 0.037, -0.48 + i * 0.12],
    [0.047, 0.023, 0.025],
    gold,
  );
const tail = joint(dog, "Wagging_tail", [-0.46, 0.68, 0]);
tube(
  tail,
  "Curled_tail",
  [
    [0, 0, 0],
    [-0.35, 0.3, 0],
    [-0.44, 0.64, 0],
    [-0.18, 0.81, 0],
    [-0.05, 0.59, 0],
  ],
  0.075,
  teal,
);
for (let i = 0; i < 6; i++)
  oval(
    tail,
    "Tail_plume",
    [-0.18 + Math.cos(i) * 0.12, 0.71, Math.sin(i) * 0.085],
    [0.12, 0.14, 0.095],
    ivory,
  );
dogTracks.push(swing(tail, [1, 0, 0], 0.4), swing(dogHead, [0, 1, 0], 0.06));
await save("dog", dog, dogTracks);
