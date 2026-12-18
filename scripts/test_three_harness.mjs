// test_three_harness.mjs — headless three.js QA for baked animation GLBs.
//
// Loads army3_animated.glb + every pack through three's GLTFLoader, then for
// each of the 300 manifest entries: plays it on a real AnimationMixer, steps
// the full clip at 30 fps, and asserts
//   - the clip exists (name match)
//   - no NaN/Inf in any bone world matrix at any frame
//   - pelvis stays in a sane band (except sanctioned categories)
//   - loop clips wrap: bone positions at t=0 and t=duration match
// Exit code 0 = all pass; prints a JSON summary.
import { readFileSync, readdirSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';

// minimal browser globals for three's loaders under Node
if (typeof globalThis.self === 'undefined') globalThis.self = globalThis;
if (typeof globalThis.URL.createObjectURL !== 'function') {
  globalThis.URL.createObjectURL = () => 'blob:node';
  globalThis.URL.revokeObjectURL = () => {};
}

const root = join(dirname(fileURLToPath(import.meta.url)), '..');
const { GLTFLoader } = await import(join(root, 'node_modules/three/examples/jsm/loaders/GLTFLoader.js'));
const THREE = await import(join(root, 'node_modules/three/build/three.module.js'));

function parseGLB(path) {
  return new Promise((resolve, reject) => {
    const buf = readFileSync(path);
    const ab = buf.buffer.slice(buf.byteOffset, buf.byteOffset + buf.byteLength);
    new GLTFLoader().parse(ab, '', resolve, (e) => reject(new Error(`${path}: ${e?.message || e}`)));
  });
}

const manifest = JSON.parse(readFileSync(join(root, 'animation/animation_manifest.json'), 'utf8'));
const locoFile = JSON.parse(readFileSync(join(root, 'animation/locomotion_params.json'), 'utf8'));
const locoParams = locoFile.clips || locoFile;

const issues = [];
const t0 = Date.now();

// ---------- 1. animated GLB ----------
const gltf = await parseGLB(join(root, 'assets/characters/army3_animated.glb'));
const scene = gltf.scene;
let skinned = null;
scene.traverse((o) => { if (!skinned && o.isSkinnedMesh) skinned = o; });
if (!skinned) issues.push({ part: 'model', msg: 'no SkinnedMesh in animated GLB' });

const bones = [];
if (skinned) skinned.skeleton.bones.forEach((b) => bones.push(b));
if (bones.length < 50) issues.push({ part: 'model', msg: `only ${bones.length} bones (expected 52)` });

const clips = gltf.animations || [];
const clipByName = new Map(clips.map((c) => [c.name, c]));
const missingClips = manifest.animations.filter((a) => !clipByName.has(a.name)).map((a) => a.name);
if (missingClips.length) issues.push({ part: 'clips', msg: `missing ${missingClips.length}: ${missingClips.slice(0, 5).join(', ')}` });

const extraClips = clips.filter((c) => !manifest.animations.some((a) => a.name === c.name)).map((c) => c.name);
if (extraClips.length) issues.push({ part: 'clips', msg: `unexpected extras: ${extraClips.slice(0, 5).join(', ')}` });

// ---------- 2. mixer playback sweep ----------
const HIPS_OK_CATS = new Set([
  'Swimming', 'Knockdown & Revive', 'Damage & Death', 'Parachute & Skydiving',
  'Environmental Interaction', 'Prone Movement', 'Vehicle Interaction',
  'Premium VFX Emotes',
]);
const mixer = new THREE.AnimationMixer(scene);
const v = new THREE.Vector3();
let framesStepped = 0;

for (const entry of manifest.animations) {
  const clip = clipByName.get(entry.name);
  if (!clip) continue;
  const action = mixer.clipAction(clip);
  action.reset().setLoop(THREE.LoopOnce, 1);
  action.clampWhenFinished = true;
  action.play();

  const dur = clip.duration;
  const n = Math.max(4, Math.round(dur * 30));
  let nanFrame = -1;
  let hipsMin = Infinity, hipsMax = -Infinity;
  const hipBone = bones.find((b) => /Hips$/.test(b.name)) || bones[0];

  for (let i = 0; i <= n; i++) {
    const t = (i / n) * dur;
    mixer.setTime(t);
    scene.updateMatrixWorld(true);
    let bad = false;
    for (const b of bones) {
      const e = b.matrixWorld.elements;
      for (let k = 0; k < 16; k++) {
        if (!Number.isFinite(e[k])) { bad = true; break; }
      }
      if (bad) break;
    }
    if (bad && nanFrame < 0) nanFrame = i;
    hipBone.getWorldPosition(v);
    if (Number.isFinite(v.y)) { hipsMin = Math.min(hipsMin, v.y); hipsMax = Math.max(hipsMax, v.y); }
    framesStepped++;
  }
  if (nanFrame >= 0) issues.push({ part: entry.name, msg: `NaN bone matrix at frame ${nanFrame}` });

  if (!HIPS_OK_CATS.has(entry.category) && (hipsMax > 2.2 || hipsMin < 0.02)) {
    issues.push({ part: entry.name, msg: `hips out of band [${hipsMin.toFixed(2)}, ${hipsMax.toFixed(2)}]` });
  }

  // loop wrap: bone world positions at t=0 vs t=dur
  if (entry.loop) {
    mixer.setTime(0); scene.updateMatrixWorld(true);
    const first = bones.map((b) => b.getWorldPosition(new THREE.Vector3()).toArray());
    mixer.setTime(dur); scene.updateMatrixWorld(true);
    let worst = 0, worstBone = '';
    bones.forEach((b, i) => {
      const p = b.getWorldPosition(new THREE.Vector3()).toArray();
      const d = Math.hypot(p[0] - first[i][0], p[1] - first[i][1], p[2] - first[i][2]);
      if (d > worst) { worst = d; worstBone = b.name; }
    });
    if (worst > 0.02) issues.push({ part: entry.name, msg: `loop wrap gap ${worst.toFixed(3)} m on ${worstBone}` });
  }
  action.stop();
}

// ---------- 3. locomotion params sanity ----------
const locoClips = Object.keys(locoParams);
for (const [name, p] of Object.entries(locoParams)) {
  if (!(p.speed > 0 && p.speed < 20)) issues.push({ part: name, msg: `bad clip_speed ${p.speed}` });
  if (!clipByName.has(name)) issues.push({ part: name, msg: 'loco param for unknown clip' });
}

// ---------- 4. packs ----------
const packs = manifest.packs ? manifest.packs.length : 19;
let packCount = 0, packClips = 0;
const packDir = join(root, 'animation/packs');
for (const f of readdirSync(packDir).filter((x) => x.endsWith('.glb'))) {
  const p = await parseGLB(join(packDir, f));
  const names = (p.animations || []).map((a) => a.name);
  if (!names.length) issues.push({ part: f, msg: 'pack has no animations' });
  for (const nm of names) {
    if (!manifest.animations.some((a) => a.name === nm)) {
      issues.push({ part: f, msg: `pack clip not in manifest: ${nm}` });
    }
  }
  packCount++; packClips += names.length;
}

const summary = {
  ms: Date.now() - t0,
  bones: bones.length,
  clipsInGLB: clips.length,
  manifestEntries: manifest.animations.length,
  framesStepped,
  locoParams: locoClips.length,
  packs: packCount,
  packClips,
  issues: issues.length,
  detail: issues.slice(0, 40),
};
console.log(JSON.stringify(summary, null, 2));
process.exit(issues.length ? 1 : 0);
