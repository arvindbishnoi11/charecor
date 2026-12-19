// test_runtime.mjs — headless smoke tests for src/ runtime modules.
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';

if (typeof globalThis.self === 'undefined') globalThis.self = globalThis;

const root = join(dirname(fileURLToPath(import.meta.url)), '..');
const { GLTFLoader } = await import(join(root, 'node_modules/three/examples/jsm/loaders/GLTFLoader.js'));
const THREE = await import('three');

const { AnimationPlayer, LAYERS } = await import(join(root, 'src/anim/animation_player.js'));
const { AnimationStateMachine, STANCE, MOVE } = await import(join(root, 'src/anim/state_machine.js'));
const { LocomotionController, DIRS } = await import(join(root, 'src/anim/locomotion.js'));
const { createSockets } = await import(join(root, 'src/anim/sockets.js'));
const { solveTwoBone, RIG } = await import(join(root, 'src/anim/ik.js'));
const { encodeSnapshot, decodeSnapshot, SnapshotBuffer, STATE_TABLE } =
  await import(join(root, 'src/net/replication.js'));
const { HealSystem, ThrowableSystem, DamageSystem, ReviveSystem } =
  await import(join(root, 'src/systems/game_systems.js'));

const issues = [];
const ok = (cond, msg) => { if (!cond) issues.push(msg); };

// ---------- manifest fixtures ----------
const manifest = JSON.parse(readFileSync(join(root, 'animation/animation_manifest.json'), 'utf8'));
const locoFile = JSON.parse(readFileSync(join(root, 'animation/locomotion_params.json'), 'utf8'));
const byName = new Map(manifest.animations.map((e) => [e.name, e]));

// ---------- locomotion ----------
const loco = new LocomotionController(byName, locoFile.clips);
ok(loco.clipFor('run', 'Forward_Right')?.includes('Run_Forward_Right'), 'run diagonal clip');
ok(loco.clipFor('sprint', 'Forward_Left')?.includes('Sprint_Forward_Left'), 'sprint fwd diagonal clip');
ok(loco.clipFor('sprint', 'Backward_Left')?.includes('Run_Backward_Left'), 'sprint back falls back to run');
ok(loco.clipFor('crouch', 'Left')?.includes('Crouch_Left'), 'crouch strafe clip');
ok(loco.clipFor('prone', 'Backward')?.includes('Prone_Backward'), 'prone clip');
ok(loco.idleClip('crouch')?.includes('Crouch_Idle'), 'crouch idle');
ok(Math.abs(loco.timeScaleFor('026_Run_Forward', 3.4) - 1.0) < 0.05, 'run timeScale @3.4 m/s ≈ 1');
ok(loco.timeScaleFor('026_Run_Forward', 1.7) < 1, 'half speed → timeScale < 1');
ok(LocomotionController.nearestDir(0.9, 0.1) === 'Right', 'nearestDir right');
ok(LocomotionController.nearestDir(-0.6, 0.8) === 'Forward_Left', 'nearestDir fwd-left');
ok(DIRS.length === 8, '8 directions');

// ---------- replication ----------
const snap = { x: 12.34, y: 0.5, z: -7.6, yaw: 271.5, state: 'run', action: 'fire', phase: 0.42, flags: 3 };
const view = encodeSnapshot(snap);
ok(view.byteLength === 12, `snapshot is 12 bytes (got ${view.byteLength})`);
const back = decodeSnapshot(view);
ok(Math.abs(back.x - snap.x) < 1 / 16, `quantised x ${back.x}≈${snap.x}`);
ok(Math.abs(back.yaw - snap.yaw) < 0.01, `yaw ${back.yaw}≈${snap.yaw}`);
ok(back.state === 'run' && back.action === 'fire', 'state/action ids roundtrip');
ok(STATE_TABLE.length <= 256, 'state table fits uint8');

const buf = new SnapshotBuffer(0.1);
buf.push(1.0, { x: 0, y: 0, z: 0, yaw: 0, state: 'idle', action: '', phase: 0, flags: 0 });
buf.push(1.2, { x: 2, y: 0, z: 0, yaw: 0, state: 'run', action: '', phase: 0, flags: 0 });
const mid = buf.sample(1.15);
ok(mid && Math.abs(mid.x - 0.5) < 0.01, `interpolated x=${mid?.x} ≈ 0.5 (delay 0.1)`);

// ---------- two-bone IK ----------
const rootV = new THREE.Vector3(0, 1, 0);
const target = new THREE.Vector3(0.5, 0.5, 0.5);
const pole = new THREE.Vector3(-1, 0.5, 0);
const midV = new THREE.Vector3(), tipV = new THREE.Vector3();
const r = solveTwoBone(rootV, target, pole, RIG.upperArm, RIG.forearm, midV, tipV);
ok(Math.abs(midV.distanceTo(rootV) - RIG.upperArm) < 1e-6, 'IK segment 1 length');
ok(Math.abs(tipV.distanceTo(midV) - RIG.forearm) < 1e-3, 'IK segment 2 length');
ok(r.bend > 0 && r.bend < Math.PI, 'IK bend angle sane');

// ---------- player + state machine on the real model ----------
function parseGLB(path) {
  return new Promise((res, rej) => {
    const buf = readFileSync(path);
    new GLTFLoader().parse(
      buf.buffer.slice(buf.byteOffset, buf.byteOffset + buf.byteLength), '', res, rej);
  });
}
const gltf = await parseGLB(join(root, 'assets/characters/army3_animated.glb'));
ok((gltf.animations || []).length === 300, `GLB has 300 clips (got ${(gltf.animations || []).length})`);

const player = new AnimationPlayer(gltf.scene, gltf.animations, byName);
ok(LAYERS.length === 10, '10 animation layers defined');

// find the real idle name
const idleName = [...byName.keys()].find((n) => byName.get(n).animation === 'Idle_Alert');
ok(player.playBase(idleName, { fade: 0 }), 'playBase(idle)');

const sm = new AnimationStateMachine(player, byName, locoFile.clips);
sm.setLocomotion({ stance: STANCE.STAND, move: MOVE.RUN, dirX: 0.9, dirZ: 0.1, speed: 3.4 });
sm.update(1 / 60); sm.update(1 / 60);
ok(sm.dirKey === 'Right', `SM dir resolved to ${sm.dirKey}`);
const baseName = player.baseName;
ok(baseName && baseName.includes('Run_Right'), `base clip ${baseName} is Run_Right`);

// speed sync
const ts = player.base.getEffectiveTimeScale();
const expectTs = 3.4 / locoFile.clips['029_Run_Right'].speed;  // strafe clip natural speed
ok(Math.abs(ts - expectTs) < 0.05, `timeScale ${ts.toFixed(2)} ≈ ${expectTs.toFixed(2)} (3.4 m/s over Run_Right)`);

// action + priority + overlay
ok(sm.playAction('Rifle_Auto_Fire'), 'play fire');
ok(sm.action === [...byName.keys()].find((n) => byName.get(n).animation === 'Rifle_Auto_Fire'), 'action set');
ok(player.isOverlayPlaying('upperBody'), 'fire on upperBody layer');
ok(!sm.playAction('Emote_Flame_Dancer') || sm.priorityOf(sm.actionEntry) >= 40,
   'low-pri emote yields to active fire lock');

// run several frames; base should stay stable
for (let i = 0; i < 30; i++) sm.update(1 / 60);
ok(player.baseName === baseName, `base stays ${player.baseName}`);

// stance changes resolve clips
sm.setLocomotion({ stance: STANCE.CROUCH, move: MOVE.IDLE, speed: 0 });
sm.update(1 / 60);
ok(player.baseName?.includes('Crouch_Idle'), `crouch idle → ${player.baseName}`);

// ---------- systems ----------
const sockets = createSockets(gltf.scene);
ok(sockets.size >= 8, `sockets created: ${sockets.size}`);
ok(sockets.has('RightHandSocket') && sockets.has('MuzzleSocket'), 'key sockets exist');
ok(sockets.get('RightHandSocket').parent?.isBone, 'RightHandSocket parented to a bone');

const vfxStub = { bursts: [], burst(k, p, o) { this.bursts.push(k); }, setQuality() {}, update() {} };
const ctx = { sm, vfx: vfxStub, sockets };
const heal = new HealSystem(ctx);
sm.action = null; sm.actionLockUntil = 0;
ok(heal.use('medkit'), 'heal starts');
const dmg = new DamageSystem(ctx);
sm.actionLockUntil = 0;
dmg.apply(30, 'front');
ok(vfxStub.bursts.includes('damageHit'), 'damage vfx fired');
sm.stopAction(0); sm.actionLockUntil = 0;
const rev = new ReviveSystem(ctx);
ok(rev.startGiving(), 'revive start');
sm.stopAction(0); sm.actionLockUntil = 0;
const thr = new ThrowableSystem(ctx);
ok(thr.prime('frag'), 'grenade prime');

console.log(JSON.stringify({
  layers: LAYERS.length, sockets: sockets.size,
  clips: gltf.animations.length, issues: issues.length, detail: issues,
}, null, 2));
process.exit(issues.length ? 1 : 0);
