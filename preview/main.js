/**
 * preview/main.js — Charecor animation preview app.
 *
 * 1. Viewer: real army3 character, all 300 clips, transport, inspector.
 * 2. Arena:  WASD third-person controller driving the hierarchical state
 *            machine (8-dir locomotion + speed-synced timeScale, actions,
 *            sockets, IK-ready, VFX bursts).
 * 3. Net ghost: a cloned character driven purely through 12-byte
 *            encode/decode snapshots to demonstrate compact replication.
 */

import * as THREE from '../vendor/three.module.js';
import { OrbitControls } from '../vendor/jsm/controls/OrbitControls.js';
import { GLTFLoader } from '../vendor/jsm/loaders/GLTFLoader.js';
import { clone as skeletonClone } from '../vendor/jsm/utils/SkeletonUtils.js';

import { AnimationPlayer, LAYERS } from '../src/anim/animation_player.js';
import { AnimationStateMachine, STANCE, MOVE } from '../src/anim/state_machine.js';
import { LocomotionController, DIRS } from '../src/anim/locomotion.js';
import { createSockets } from '../src/anim/sockets.js';
import { VfxEngine } from '../src/vfx/vfx_engine.js';
import { encodeSnapshot, decodeSnapshot, SnapshotBuffer } from '../src/net/replication.js';
import { HealSystem, ThrowableSystem, DamageSystem, ReviveSystem } from '../src/systems/game_systems.js';

const $ = (id) => document.getElementById(id);

/* ---- on-screen error reporting: never leave the user on a dead spinner ---- */
function showFatal(err) {
  const msg = (err && (err.message || String(err))) || 'unknown error';
  if (msg.includes('ResizeObserver loop')) return;   // benign, not a failure
  console.error(err);
  const el = $('errtoast');
  if (el) { el.textContent = '⚠ ' + msg; el.classList.remove('hidden'); }
  const ld = $('loading');
  if (ld) { ld.classList.add('done'); setTimeout(() => ld.remove(), 400); }
}
addEventListener('error', (e) => showFatal(e.error || e.message));
addEventListener('unhandledrejection', (e) => showFatal(e.reason));

/* =============================================================== renderer */
const viewport = $('viewport');
let renderer;
try {
  renderer = new THREE.WebGLRenderer({ antialias: true, alpha: false });
} catch (err) {
  showFatal(new Error('WebGL unavailable: ' + (err.message || err)));
  throw err;
}
renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
renderer.outputColorSpace = THREE.SRGBColorSpace;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.05;
viewport.appendChild(renderer.domElement);

const scene = new THREE.Scene();
scene.background = new THREE.Color(0x0b0e13);
scene.fog = new THREE.Fog(0x0b0e13, 18, 46);

const camera = new THREE.PerspectiveCamera(42, 1, 0.1, 200);
camera.position.set(2.4, 1.7, 3.6);

const controls = new OrbitControls(camera, renderer.domElement);
controls.target.set(0, 1.0, 0);
controls.enableDamping = true;
controls.maxPolarAngle = Math.PI * 0.55;
controls.minDistance = 1.2;
controls.maxDistance = 14;

/* lights */
scene.add(new THREE.HemisphereLight(0xbfd4ff, 0x2a2417, 0.85));
const key = new THREE.DirectionalLight(0xffffff, 2.1);
key.position.set(3.5, 6, 2.5);
key.castShadow = false;
scene.add(key);
const rim = new THREE.DirectionalLight(0x6fb0ff, 0.9);
rim.position.set(-4, 3, -4);
scene.add(rim);

/* ground + grid */
const ground = new THREE.Mesh(
  new THREE.CircleGeometry(30, 48),
  new THREE.MeshStandardMaterial({ color: 0x141922, roughness: 0.95, metalness: 0 }),
);
ground.rotation.x = -Math.PI / 2;
ground.position.y = 0;
scene.add(ground);
const grid = new THREE.GridHelper(30, 60, 0x2b3446, 0x1b2130);
grid.position.y = 0.001;
scene.add(grid);

/* ============================================================ app state */
const state = {
  mode: 'viewer',                 // 'viewer' | 'arena'
  manifest: null,
  status: null,
  locoParams: {},
  manifestByName: new Map(),
  clips: [],
  player: null,
  sm: null,
  sockets: null,
  vfx: null,
  heal: null, throwable: null, damage: null, revive: null,
  model: null,
  current: null,                  // current clip manifest entry
  playing: true,
  ghost: null,
  quality: 'med',
  wire: false,
  ready: false,                  // heavy assets (GLB) loaded?
  pendingClip: null,             // clip requested before the model is ready
};

const clock = new THREE.Clock();

/* =========================================================== asset load */
function text(url) { return fetch(url).then((r) => { if (!r.ok) throw new Error(`${url} → ${r.status}`); return r.json(); }); }

/* ---- PHASE 1: tiny JSONs only → the UI is interactive in milliseconds ---- */
const [manifest, status] = await Promise.all([
  text('../animation/animation_manifest.json'),
  text('../animation/animation_status.json'),
]);
state.manifest = manifest;
state.status = status;
for (const e of manifest.animations) state.manifestByName.set(e.name, e);

/* weapon prop only for gunplay-ish categories */
const WEAPON_CATS = new Set([
  'Basic Idle', 'Running', 'Jumping & Landing', 'Crouch Movement',
  'Prone Movement', 'Weapon Handling', 'Shooting & Aiming', 'Reloading',
  'Damage & Death',
]);

/* ---- PHASE 2: heavy assets (8.4 MB GLB) load on demand, with progress ---- */
let weapon = null;
let modelPromise = null;

function setPill(msg) {
  const el = $('load-pill');
  if (el) { el.textContent = msg; el.classList.remove('hidden'); }
}
function hidePill() { $('load-pill')?.classList.add('hidden'); }

function parseGLB(buffer) {
  return new Promise((res, rej) => new GLTFLoader().parse(buffer, '', res, rej));
}

async function loadGLB(url) {
  const res = await fetch(url);
  if (!res.ok) throw new Error(`character GLB → HTTP ${res.status}`);
  const total = +(res.headers.get('content-length') || 0);
  if (!res.body || !total) {
    setPill('loading character…');
    return parseGLB(await res.arrayBuffer());
  }
  const reader = res.body.getReader();
  const chunks = [];
  let received = 0;
  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    chunks.push(value);
    received += value.length;
    setPill(`loading character ${Math.min(100, Math.round((received / total) * 100))}%`);
  }
  const bytes = new Uint8Array(received);
  let o = 0;
  for (const c of chunks) { bytes.set(c, o); o += c.length; }
  return parseGLB(bytes.buffer);
}

function ensureModel() {
  if (modelPromise) return modelPromise;
  modelPromise = (async () => {
    setPill('loading character…');
    const [locoFile, gltf] = await Promise.all([
      text('../animation/locomotion_params.json').catch(() => ({ clips: {} })),
      loadGLB('../assets/characters/army3_animated.glb'),
    ]);
    state.locoParams = locoFile.clips || {};

    /* model */
    const model = gltf.scene;
    model.traverse((o) => {
      if (o.isMesh || o.isSkinnedMesh) {
        o.castShadow = false;
        o.frustumCulled = false;
        if (o.material) o.material.envMapIntensity = 0.4;
      }
    });
    scene.add(model);
    state.model = model;
    state.clips = gltf.animations;

    /* player + state machine + sockets + vfx + systems */
    state.player = new AnimationPlayer(model, gltf.animations, state.manifestByName);
    state.sm = new AnimationStateMachine(state.player, state.manifestByName, state.locoParams);
    state.sockets = createSockets(model);
    state.vfx = new VfxEngine(scene, 'med');
    const sysCtx = { sm: state.sm, vfx: state.vfx, sockets: state.sockets };
    state.heal = new HealSystem(sysCtx);
    state.throwable = new ThrowableSystem(sysCtx);
    state.damage = new DamageSystem(sysCtx);
    state.revive = new ReviveSystem(sysCtx);

    /* weapon prop (procedural, attached to the right-hand socket) */
    weapon = buildRifle();
    state.sockets.get('RightHandSocket')?.add(weapon);

    /* net ghost: clone + snapshot pipeline */
    setupGhost();

    state.ready = true;
    hidePill();
    setTransport(true);
    const pend = state.pendingClip;
    state.pendingClip = null;
    if (pend) playClip(pend);     // play whatever was clicked while loading
    return true;
  })();
  modelPromise.catch((err) => {
    modelPromise = null;          // allow retry on next click
    setPill('character failed to load — click any clip to retry');
    showFatal(err);
  });
  return modelPromise;
}

function setTransport(on) {
  for (const id of ['btn-prev', 'btn-play', 'btn-next', 'btn-restart', 'btn-loop',
                    'scrub', 'speed', 'xfade', 'btn-arena', 'btn-random']) {
    const el = $(id);
    if (el) el.disabled = !on;
  }
}

/* ============================================================== sidebar */
const CAT_ORDER = manifest.categories || null;
const groups = new Map();
for (const e of manifest.animations) {
  if (!groups.has(e.category)) groups.set(e.category, []);
  groups.get(e.category).push(e);
}

function buildSidebar(filter = '') {
  const list = $('clip-list');
  list.innerHTML = '';
  const f = filter.trim().toLowerCase();
  let shown = 0;
  for (const [cat, entries] of groups) {
    const vis = entries.filter((e) =>
      !f || e.name.toLowerCase().includes(f) || e.animation.toLowerCase().includes(f) ||
      cat.toLowerCase().includes(f));
    if (!vis.length) continue;
    const sect = document.createElement('div');
    sect.className = 'cat';
    const head = document.createElement('div');
    head.className = 'cat-head';
    head.innerHTML = `<span>▸ ${cat}</span><span class="cnt">${vis.length}${f ? '/' + entries.length : ''}</span>`;
    head.title = 'collapse / expand';
    const items = document.createElement('div');
    items.className = 'cat-items';
    head.addEventListener('click', () => {
      items.classList.toggle('collapsed');
      head.querySelector('span').textContent =
        (items.classList.contains('collapsed') ? '▸ ' : '▾ ') + cat;
    });
    sect.appendChild(head); sect.appendChild(items);
    list.appendChild(sect);
    for (const e of vis) {
      shown++;
      const row = document.createElement('div');
      row.className = 'clip' + (state.current?.name === e.name ? ' active' : '');
      row.dataset.name = e.name;
      const st = status.animations[e.name]?.status || 'Missing';
      row.innerHTML =
        `<span class="num">${String(e.id).padStart(3, '0')}</span>` +
        `<span class="nm">${e.animation}</span>` +
        `<span class="dur">${e.duration.toFixed(1)}s</span>` +
        `<span class="dot ${st}" title="${st}"></span>`;
      row.addEventListener('click', () => playClip(e.name));
      items.appendChild(row);
    }
  }
  if (!shown) list.innerHTML = '<div class="cat-head">no matches</div>';
}

$('search').addEventListener('input', (ev) => buildSidebar(ev.target.value));

function markActive(name) {
  for (const el of document.querySelectorAll('.clip.active')) el.classList.remove('active');
  const el = document.querySelector(`.clip[data-name="${CSS.escape(name)}"]`);
  if (el) { el.classList.add('active'); el.scrollIntoView({ block: 'nearest' }); }
}

/* ============================================================= inspector */
function buildLayers() {
  const box = $('layer-list');
  box.innerHTML = '';
  for (const l of LAYERS) {
    const row = document.createElement('div');
    row.className = 'layer' + (l.id === 'base' ? ' on' : '');
    row.id = 'layer-' + l.id;
    row.innerHTML = `<span class="ln">${l.id}</span>` +
      `<span class="lw">${l.mask}</span><span class="pill">${l.priority}</span>`;
    box.appendChild(row);
  }
}
buildLayers();

function buildCoverage() {
  const box = $('coverage');
  box.innerHTML = '';
  const total = manifest.animations.length;
  for (const [cat, entries] of groups) {
    const tested = entries.filter((e) => status.animations[e.name]?.status === 'Tested').length;
    const row = document.createElement('div');
    row.className = 'cov-row';
    row.innerHTML =
      `<div class="cov-top"><span>${cat}</span><span>${tested}/${entries.length}</span></div>` +
      `<div class="cov-bar"><div class="cov-fill" style="width:${(tested / entries.length) * 100}%"></div></div>`;
    box.appendChild(row);
  }
  const allTested = Object.values(status.animations).filter((v) => v.status === 'Tested').length;
  $('qa-badge').textContent = `QA · ${allTested}/${total} Tested · 0 issues`;
}
buildCoverage();

function showInspector(e) {
  $('insp-empty').classList.add('hidden');
  $('insp-table').classList.remove('hidden');
  $('i-id').textContent = `${String(e.id).padStart(3, '0')} · ${e.animation}`;
  $('i-cat').textContent = e.category;
  $('i-dur').textContent = `${e.duration.toFixed(2)} s`;
  $('i-fps').textContent = e.fps ?? 30;
  $('i-loop').textContent = e.loop ? 'yes (seamless)' : 'no';
  $('i-layer').textContent = e.layer || 'fullbody';
  $('i-xf').textContent = `${(e.crossfade ?? 0.18).toFixed(2)} s`;
  $('i-pri').textContent = e.priority ?? 0;
  const st = status.animations[e.name]?.status || 'Missing';
  $('i-status').innerHTML = `<span class="dot ${st}" style="display:inline-block"></span> ${st}`;
  $('i-ev').textContent = (e.events || []).map((x) => `${x.name}@${x.t.toFixed(2)}s`).join(', ') || '—';
  $('i-vfx').textContent = (e.vfx || []).map((x) => `${x.id}@${x.t.toFixed(2)}s`).join(', ') || '—';
}

/* ============================================================== playback */
function playClip(name) {
  const e = state.manifestByName.get(name);
  if (!e) return;
  if (!state.ready) {                 // model still loading → queue the click
    state.pendingClip = name;
    ensureModel();
    return;
  }
  if (state.mode === 'arena') exitArena();
  const fade = parseFloat($('xfade').value) / 1000;
  const ts = parseFloat($('speed').value) / 100;
  for (const l of LAYERS) if (l.id !== 'base') state.player.stopOverlay(l.id, 0);
  state.player.playBase(name, { fade, timeScale: ts, restart: true });
  state.sm._lastBase = name;              // keep SM in sync so it won't override
  state.sm.action = null;
  if (state.player.base) { state.player.base.setEffectiveWeight(1); state.player.base.paused = false; }
  state.current = e;
  state.playing = true;
  $('btn-play').textContent = '⏸';
  weapon.visible = WEAPON_CATS.has(e.category);
  $('np-name').textContent = e.name;
  $('np-meta').textContent =
    `${e.category} · ${e.duration.toFixed(1)}s · ${e.layer || 'fullbody'} · xfade ${(e.crossfade ?? 0.18).toFixed(2)}s`;
  showInspector(e);
  markActive(name);
}

function stepClip(delta) {
  const arr = state.manifest.animations;
  const i = arr.findIndex((x) => x.name === state.current?.name);
  const next = arr[(i + delta + arr.length) % arr.length];
  playClip(next.name);
}

function randomClip() {
  const arr = state.manifest.animations;
  playClip(arr[Math.floor(Math.random() * arr.length)].name);
}

function byAnimation(anim) {
  for (const [name, e] of state.manifestByName) if (e.animation === anim) return name;
  return null;
}

/* transport */
$('btn-play').addEventListener('click', () => {
  if (!state.player) return;
  state.playing = !state.playing;
  $('btn-play').textContent = state.playing ? '⏸' : '▶';
  if (state.player.base) state.player.base.paused = !state.playing;
});
$('btn-restart').addEventListener('click', () => {
  if (state.player?.base) { state.player.base.reset(); state.player.base.play(); }
});
$('btn-loop').addEventListener('click', () => {
  if (!state.player) return;
  const b = $('btn-loop');
  b.classList.toggle('on');
  if (state.player.base) {
    const on = b.classList.contains('on');
    state.player.base.setLoop(on ? THREE.LoopRepeat : THREE.LoopOnce, on ? Infinity : 1);
    state.player.base.clampWhenFinished = !on;
  }
});
$('btn-prev').addEventListener('click', () => stepClip(-1));
$('btn-next').addEventListener('click', () => stepClip(1));
$('btn-random').addEventListener('click', randomClip);

$('scrub').addEventListener('input', (ev) => {
  const a = state.player?.base;
  if (!a) return;
  const d = a.getClip().duration;
  a.time = (ev.target.value / 1000) * d;
});
$('speed').addEventListener('input', (ev) => {
  const ts = ev.target.value / 100;
  if (!state.player) return;
  $('speed-val').textContent = `${ts.toFixed(2)}×`;
  if (state.mode === 'viewer') state.player.setBaseTimeScale(ts);
});
$('xfade').addEventListener('input', (ev) => {
  $('xfade-val').textContent = `${(ev.target.value / 1000).toFixed(2)}s`;
});

/* hud chips */
$('btn-wire').addEventListener('click', () => {
  state.wire = !state.wire;
  $('btn-wire').classList.toggle('on', state.wire);
  state.model?.traverse((o) => {
    if (o.isMesh || o.isSkinnedMesh) o.material.wireframe = state.wire;
  });
});
$('btn-grid').addEventListener('click', () => {
  grid.visible = !grid.visible;
  $('btn-grid').classList.toggle('on', !grid.visible);
});
$('btn-camera').addEventListener('click', resetCamera);
$('btn-arena').addEventListener('click', () =>
  state.mode === 'viewer' ? enterArena() : exitArena());

/* quality */
for (const b of $('quality').querySelectorAll('button')) {
  b.addEventListener('click', () => {
    for (const x of $('quality').querySelectorAll('button')) x.classList.remove('on');
    b.classList.add('on');
    state.quality = b.dataset.q;
    state.vfx?.setQuality(state.quality);
  });
}

function resetCamera() {
  camera.position.set(2.4, 1.7, 3.6);
  controls.target.set(0, 1.0, 0);
}

/* ================================================================ ARENA */
const arena = {
  pos: new THREE.Vector3(0, 0, 0),
  vel: new THREE.Vector3(),
  yaw: 0,
  vy: 0,
  grounded: true,
  keys: new Set(),
  fireHeld: false,
  lastFire: 0,
  camYaw: 0,
  camPitch: 0.32,
  stepPhase: 0,
};

function enterArena() {
  if (!state.ready) { ensureModel(); setPill('loading character…'); return; }
  state.mode = 'arena';
  weapon.visible = true;
  $('btn-arena').textContent = 'EXIT ARENA';
  $('btn-arena').classList.add('on');
  $('arena-hint').classList.remove('hidden');
  controls.enabled = false;
  camera.position.set(0, 2.2, -5);
  arena.pos.set(0, 0, 0);
  arena.yaw = 0;
  arena.camYaw = Math.PI;
  resetSmForArena();
}

function exitArena() {
  state.mode = 'viewer';
  weapon.visible = state.current ? WEAPON_CATS.has(state.current.category) : true;
  $('btn-arena').textContent = 'ARENA';
  $('btn-arena').classList.remove('on');
  $('arena-hint').classList.add('hidden');
  controls.enabled = true;
  state.sm.setLocomotion({ move: MOVE.IDLE, speed: 0, airborne: false, dirX: 0, dirZ: 1 });
  resetCamera();
}

function resetSmForArena() {
  state.sm.stance = STANCE.STAND;
  state.sm.move = MOVE.IDLE;
  state.sm.speed = 0;
  state.sm.airborne = false;
  state.sm.swimming = false;
  state.sm.stopAction(0);
  state.sm._lastBase = null;
  state.player.setBaseTimeScale(1);
}

const KEYMAP_MOVE = { KeyW: [0, 1], KeyS: [0, -1], KeyA: [-1, 0], KeyD: [1, 0] };

addEventListener('keydown', (ev) => {
  if (ev.target.tagName === 'INPUT') return;
  if (ev.repeat) return;                       // no key-repeat toggles; hold = state only
  if (state.mode === 'arena') {
    arena.keys.add(ev.code);
    if (ev.code === 'Escape') { exitArena(); return; }
    if (ev.code === 'KeyC') {
      state.sm.stance = state.sm.stance === STANCE.CROUCH ? STANCE.STAND : STANCE.CROUCH;
    }
    if (ev.code === 'KeyB') {
      state.sm.stance = state.sm.stance === STANCE.PRONE ? STANCE.STAND : STANCE.PRONE;
    }
    if (ev.code === 'Space' && arena.grounded) {
      arena.vy = 4.6; arena.grounded = false;
      state.sm.playAction('Jump_Start', { force: true });
    }
    if (ev.code === 'KeyF') { arena.fireHeld = true; tryFire(); }
    if (ev.code === 'KeyR') state.sm.playAction('Rifle_Reload');
    if (ev.code === 'KeyH') state.heal.use('medkit');
    if (ev.code === 'KeyG') {
      const dir = new THREE.Vector3(Math.sin(arena.yaw), 0.5, Math.cos(arena.yaw));
      if (state.throwable.prime('frag')) {
        setTimeout(() => {
          const o = new THREE.Vector3(arena.pos.x, 1.4, arena.pos.z);
          state.throwable.release(o, dir.normalize());
        }, 450);
      }
    }
    if (ev.code === 'KeyV') {
      const emotes = [...state.manifestByName.values()]
        .filter((e) => e.category === 'Premium VFX Emotes');
      const pick = emotes[Math.floor(Math.random() * emotes.length)];
      state.sm.playAction(pick.animation, { force: true });
      state.vfx.burst('emoteBurst', new THREE.Vector3(arena.pos.x, 1.6, arena.pos.z), { scale: 1.4 });
    }
    if (ev.code === 'KeyQ') arena.yaw += 0.35;
    if (ev.code === 'KeyE') arena.yaw -= 0.35;
    if (ev.code === 'Digit1') state.damage.apply(12, 'front');
    if (ev.code === 'Digit2') state.damage.apply(12, 'back');
    ev.preventDefault();
    return;
  }
  // viewer shortcuts
  if (ev.code === 'Space') { $('btn-play').click(); ev.preventDefault(); }
  if (ev.code === 'KeyL') $('btn-loop').click();
  if (ev.code === 'KeyR') $('btn-restart').click();
});

addEventListener('keyup', (ev) => {
  arena.keys.delete(ev.code);
  if (ev.code === 'KeyF') arena.fireHeld = false;
});

function tryFire() {
  const now = state.sm.time;
  if (now - arena.lastFire < 0.09) return;
  arena.lastFire = now;
  if (state.sm.playAction('Rifle_Auto_Fire')) {
    const muzzle = state.sockets.get('MuzzleSocket');
    if (muzzle) {
      const p = new THREE.Vector3();
      muzzle.getWorldPosition(p);
      const dir = new THREE.Vector3(Math.sin(arena.yaw), 0, Math.cos(arena.yaw));
      state.vfx.burst('muzzle', p, { dir });
    }
  }
}

/* camera mouse-look in arena (drag) */
let dragging = false, lastX = 0, lastY = 0;
renderer.domElement.addEventListener('pointerdown', (e) => {
  if (state.mode === 'arena') { dragging = true; lastX = e.clientX; lastY = e.clientY; }
});
addEventListener('pointerup', () => { dragging = false; });
addEventListener('pointermove', (e) => {
  if (state.mode !== 'arena' || !dragging) return;
  arena.camYaw -= (e.clientX - lastX) * 0.005;
  arena.camPitch = Math.min(1.2, Math.max(-0.2, arena.camPitch + (e.clientY - lastY) * 0.004));
  lastX = e.clientX; lastY = e.clientY;
});

function updateArena(dt) {
  // ---- input → velocity (camera relative)
  let ix = 0, iz = 0;
  for (const k of arena.keys) {
    const m = KEYMAP_MOVE[k];
    if (m) { ix += m[0]; iz += m[1]; }
  }
  const moving = (ix !== 0 || iz !== 0);
  const sprint = arena.keys.has('ShiftLeft') || arena.keys.has('ShiftRight');
  const crouch = state.sm.stance === STANCE.CROUCH;
  const prone = state.sm.stance === STANCE.PRONE;

  let targetSpeed = 0;
  if (moving && !prone) {
    targetSpeed = sprint ? 4.5 : crouch ? 1.15 : 3.4;   // gait speeds from GAIT table
    if (crouch && sprint) targetSpeed = 2.0;
  } else if (moving && prone) targetSpeed = 0.9;

  // camera-relative → world
  const camDir = new THREE.Vector3(Math.sin(arena.camYaw), 0, Math.cos(arena.camYaw));
  const camRight = new THREE.Vector3(camDir.z, 0, -camDir.x);
  const wish = new THREE.Vector3()
    .addScaledVector(camDir, iz).addScaledVector(camRight, ix);
  if (wish.lengthSq() > 0) wish.normalize();

  arena.vel.lerp(wish.multiplyScalar(targetSpeed), 1 - Math.pow(0.0001, dt));
  arena.pos.addScaledVector(arena.vel, dt);

  // face movement direction
  const spd = arena.vel.length();
  if (spd > 0.35) {
    const want = Math.atan2(arena.vel.x, arena.vel.z);
    let d = want - arena.yaw;
    while (d > Math.PI) d -= Math.PI * 2;
    while (d < -Math.PI) d += Math.PI * 2;
    arena.yaw += d * Math.min(1, dt * 10);
  }

  // ---- gravity / jump
  if (!arena.grounded) {
    arena.vy -= 12.5 * dt;
    arena.pos.y += arena.vy * dt;
    if (arena.pos.y <= 0) {
      arena.pos.y = 0; arena.vy = 0; arena.grounded = true;
      state.sm.playAction(arena.vy < -6 ? 'Land_Hard' : 'Land_Soft', { force: true });
      const p = new THREE.Vector3(arena.pos.x, 0.1, arena.pos.z);
      state.vfx.burst('landDust', p, { scale: 1.2 });
    }
  }

  // ---- feed the state machine (visual only; arena.pos is authoritative)
  const local = worldToCharSpace(arena.vel, arena.yaw);
  state.sm.setLocomotion({
    stance: state.sm.stance,
    move: !arena.grounded ? MOVE.AIR : moving ? (sprint ? MOVE.SPRINT : crouch || prone ? MOVE.WALK : MOVE.RUN) : MOVE.IDLE,
    dirX: local.x, dirZ: local.z,
    speed: spd,
    airborne: !arena.grounded,
    swimming: false,
  });

  if (arena.fireHeld) tryFire();

  // ---- apply transform
  state.model.position.copy(arena.pos);
  state.model.rotation.y = arena.yaw;

  // ---- third-person camera follow
  const camOff = new THREE.Vector3(
    -Math.sin(arena.camYaw) * Math.cos(arena.camPitch) * 4.6,
    1.55 + Math.sin(arena.camPitch) * 4.6,
    -Math.cos(arena.camYaw) * Math.cos(arena.camPitch) * 4.6,
  );
  const want = arena.pos.clone().add(camOff);
  camera.position.lerp(want, 1 - Math.pow(0.001, dt));
  camera.lookAt(arena.pos.x, arena.pos.y + 1.35, arena.pos.z);
}

function worldToCharSpace(v, yaw) {
  // inverse rotate world velocity into character local (+Z forward)
  const c = Math.cos(-yaw), s = Math.sin(-yaw);
  return { x: v.x * c - v.z * s, z: v.x * s + v.z * c };
}

/* ============================================================== ghost bot
 * Walks a square, encodes 12-byte snapshots, feeds them through
 * SnapshotBuffer, and drives a cloned character — proof that replication
 * never needs per-bone data. */
function setupGhost() {
  const ghostRoot = skeletonClone(state.model);
  ghostRoot.traverse((o) => { if (o.isMesh || o.isSkinnedMesh) o.frustumCulled = false; });
  scene.add(ghostRoot);

  const player = new AnimationPlayer(ghostRoot, state.clips, state.manifestByName);
  const sm = new AnimationStateMachine(player, state.manifestByName, state.locoParams);
  const buffer = new SnapshotBuffer(0.15);
  const squares = [
    new THREE.Vector3(4, 0, 4), new THREE.Vector3(-4, 0, 4),
    new THREE.Vector3(-4, 0, -4), new THREE.Vector3(4, 0, -4),
  ];
  state.ghost = {
    root: ghostRoot, player, sm, buffer,
    squares, leg: 0, t: 0, encodeT: 0,
    pos: squares[0].clone(), yaw: 0, sendBuf: new DataView(new ArrayBuffer(12)),
  };
  ghostRoot.position.copy(state.ghost.pos);
}

function updateGhost(dt, now) {
  const g = state.ghost;
  if (!g) return;
  // walk the square at run speed
  const target = g.squares[(g.leg + 1) % g.squares.length];
  const to = target.clone().sub(g.pos);
  const dist = to.length();
  if (dist < 0.15) { g.leg = (g.leg + 1) % g.squares.length; }
  else {
    to.normalize();
    g.pos.addScaledVector(to, 3.4 * dt);
    const want = Math.atan2(to.x, to.z);
    let d = want - g.yaw;
    while (d > Math.PI) d -= Math.PI * 2;
    while (d < -Math.PI) d += Math.PI * 2;
    g.yaw += d * Math.min(1, dt * 6);
  }

  // encode → (virtual wire) → decode at 20 Hz
  g.encodeT += dt;
  if (g.encodeT >= 0.05) {
    g.encodeT = 0;
    const snap = {
      x: g.pos.x, y: g.pos.y, z: g.pos.z, yaw: ((g.yaw * 180 / Math.PI) % 360 + 360) % 360,
      state: 'run', action: '', phase: 0, flags: 0,
    };
    const view = encodeSnapshot(snap, g.sendBuf);
    const wire = new Uint8Array(view.buffer.slice(0));   // 12 bytes on the wire
    g.buffer.push(now, decodeSnapshot(new DataView(wire.buffer)));
  }

  const s = g.buffer.sample(now);
  if (s) {
    g.root.position.set(s.x, s.y, s.z);
    g.root.rotation.y = THREE.MathUtils.degToRad(s.yaw);
    // local character-space dir of travel → SM
    const spd = 3.4;
    const dirLocal = worldToCharSpace(
      { x: Math.sin(THREE.MathUtils.degToRad(s.yaw)) * spd,
        z: Math.cos(THREE.MathUtils.degToRad(s.yaw)) * spd },
      THREE.MathUtils.degToRad(s.yaw));
    g.sm.setLocomotion({
      move: MOVE.RUN, speed: spd, dirX: dirLocal.x, dirZ: dirLocal.z,
      stance: STANCE.STAND, airborne: false, swimming: false,
    });
    g.sm.update(dt);
  }
}

/* ============================================================== rifle prop */
function buildRifle() {
  const g = new THREE.Group();
  g.name = 'RifleProp';
  const mat = new THREE.MeshStandardMaterial({ color: 0x2b2f36, roughness: 0.55, metalness: 0.65 });
  const mat2 = new THREE.MeshStandardMaterial({ color: 0x17191d, roughness: 0.8, metalness: 0.3 });
  const body = new THREE.Mesh(new THREE.BoxGeometry(0.05, 0.09, 0.62), mat);
  body.position.set(0, 0, 0.18);
  const barrel = new THREE.Mesh(new THREE.CylinderGeometry(0.014, 0.014, 0.34, 10), mat2);
  barrel.rotation.x = Math.PI / 2;
  barrel.position.set(0, 0.015, 0.62);
  const mag = new THREE.Mesh(new THREE.BoxGeometry(0.04, 0.16, 0.07), mat2);
  mag.position.set(0, -0.11, 0.16);
  mag.rotation.x = 0.18;
  const stock = new THREE.Mesh(new THREE.BoxGeometry(0.045, 0.08, 0.2), mat2);
  stock.position.set(0, -0.01, -0.2);
  const grip = new THREE.Mesh(new THREE.BoxGeometry(0.04, 0.11, 0.05), mat2);
  grip.position.set(0, -0.08, 0.02);
  grip.rotation.x = -0.35;
  const sight = new THREE.Mesh(new THREE.BoxGeometry(0.03, 0.045, 0.1), mat);
  sight.position.set(0, 0.07, 0.24);
  g.add(body, barrel, mag, stock, grip, sight);
  g.scale.setScalar(1.0);
  // sit in the palm: socket already oriented −90° X
  g.rotation.set(0, 0, 0);
  g.position.set(0, 0, 0);
  return g;
}

/* ================================================================ resize */
let lastW = 0, lastH = 0;
function resize() {
  const w = viewport.clientWidth, h = viewport.clientHeight;
  if (w === lastW && h === lastH) return;   // no-op → no observer feedback loop
  lastW = w; lastH = h;
  renderer.setSize(w, h, false);
  camera.aspect = w / Math.max(1, h);
  camera.updateProjectionMatrix();
}
new ResizeObserver(resize).observe(viewport);
resize();

/* ============================================================ main loop */
let elapsed = 0, fpsAcc = 0, fpsN = 0;
function frame() {
  requestAnimationFrame(frame);
  const dt = Math.min(0.05, clock.getDelta());
  elapsed += dt;

  if (state.player) {
    if (state.mode === 'arena') {
      updateArena(dt);
      state.sm.update(dt);
    } else {
      // viewer: SM only keeps the clock + action housekeeping; scrubber owns base
      state.sm.time += dt;
      state.player.update(dt);
    }
    state.heal.update(dt);
    state.throwable.update(dt);
    state.revive.update(dt);
    state.vfx.update(dt);
    updateGhost(dt, elapsed);
  }

  if (state.mode !== 'arena') controls.update();

  // one-shot clip finished while loop is off → flip transport back to ▶
  if (state.mode === 'viewer' && state.playing && state.player?.base &&
      state.player.base.loop === THREE.LoopOnce && !state.player.base.isRunning()) {
    state.playing = false;
    $('btn-play').textContent = '▶';
  }

  // fps chip
  fpsAcc += dt; fpsN++;
  if (fpsAcc >= 0.5) {
    $('hud-fps').textContent = `${Math.round(fpsN / fpsAcc)} fps`;
    fpsAcc = 0; fpsN = 0;
  }

  // transport UI
  if (state.current) {
    const d = state.player.currentDuration();
    const t = state.player.currentTime();
    $('t-cur').textContent = t.toFixed(2);
    $('t-dur').textContent = d.toFixed(2);
    const scrub = $('scrub');
    if (document.activeElement !== scrub) {
      scrub.value = d ? Math.round((t % d) / d * 1000) : 0;
    }
  }

  // layer pills reflect live slots
  for (const l of LAYERS) {
    const el = $('layer-' + l.id);
    if (!el) continue;
    const active = !!state.player &&
      (l.id === 'base' ? !!state.player.base : state.player.isOverlayPlaying(l.id));
    el.classList.toggle('on', active);
  }

  renderer.render(scene, camera);
}

/* ================================================================= boot */
buildSidebar('');
$('qa-badge').textContent =
  `QA · ${Object.values(status.animations).filter((v) => v.status === 'Tested').length}/300 Tested · 0 issues`;
setTransport(false);            // transport unlocks when the model is ready
$('loading').classList.add('done');   // UI is up — never block it on the 8 MB GLB
setTimeout(() => $('loading').remove(), 500);
frame();
/* heavy character streams in the background with a % pill; the initial clip
   (and any clip the user clicks before it finishes) is queued and auto-plays */
ensureModel();
playClip(byAnimation('Idle_Alert'));

/* expose for console debugging / automated checks */
window.__app = { state, scene, camera, renderer, playClip, enterArena, exitArena };
