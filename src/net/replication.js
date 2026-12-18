/**
 * replication.js — compact multiplayer animation replication.
 *
 * NEVER sends per-bone transforms. One snapshot per tick carries:
 *
 *   position   3×float32 quantised to 1/32 m  → 3×uint16  (6 B)
 *   yaw        uint16  (65536 / 360°)                       (2 B)
 *   stateId    uint8   (indexed table: locomotion state)    (1 B)
 *   actionId   uint8   (indexed table: action clip)         (1 B)
 *   phase      uint8   (normalized action/clip phase 0-255) (1 B)
 *   flags      uint8   (stance bits, direction bits, etc.)  (1 B)
 *                                   total packed snapshot  = 12 bytes
 *
 * The receiver decodes → drives the local AnimationStateMachine; bone
 * transforms are always derived locally from clips, so bandwidth stays
 * constant no matter how complex the pose.
 */

export const STATE_TABLE = [
  // locomotion state ids — keep stable across builds
  'idle', 'walk', 'run', 'sprint', 'crouchIdle', 'crouchWalk', 'crouchRun',
  'proneIdle', 'proneCrawl', 'airRise', 'airFall', 'land', 'swimIdle',
  'swimMove', 'death', 'knockdown', 'revived',
];

export const ACTION_TABLE = [
  // action ids (index = byte value); 0 = none
  '', 'fire', 'reloadTactical', 'reloadEmpty', 'meleeSwing', 'grenadeThrow',
  'glooPlace', 'healUse', 'bandageUse', 'reviveGive', 'reviveReceive',
  'damageFront', 'damageBack', 'damageLeft', 'damageRight', 'stagger',
  'emote', 'vault', 'pickup', 'doorOpen', 'ladderClimb', 'enterVehicle',
  'exitVehicle', 'jump', 'landHard',
];

const Q = 32;                 // quantisation: 1/32 m
const BUF = 12;

export function stateIdOf(label) {
  const i = STATE_TABLE.indexOf(label);
  return i < 0 ? 0 : i;
}
export function actionIdOf(label) {
  const i = ACTION_TABLE.indexOf(label);
  return i < 0 ? 0 : i;
}

/** @param {{x:number,y:number,z:number,yaw:number,state:string,action:string,phase:number,flags:number}} s */
export function encodeSnapshot(s, view = new DataView(new ArrayBuffer(BUF))) {
  view.setUint16(0, clampQ(s.x * Q, 0, 65535), true);
  view.setUint16(2, clampQ(s.y * Q, 0, 65535), true);
  view.setUint16(4, clampQ(s.z * Q, 0, 65535), true);
  view.setUint16(6, Math.round(((s.yaw % 360) + 360) % 360 / 360 * 65535) & 0xffff, true);
  view.setUint8(8, stateIdOf(s.state));
  view.setUint8(9, actionIdOf(s.action));
  view.setUint8(10, clampQ(Math.round((s.phase || 0) * 255), 0, 255));
  view.setUint8(11, s.flags & 0xff);
  return view;
}

export function decodeSnapshot(view) {
  return {
    x: view.getUint16(0, true) / Q,
    y: view.getUint16(2, true) / Q,
    z: view.getUint16(4, true) / Q,
    yaw: view.getUint16(6, true) / 65535 * 360,
    state: STATE_TABLE[view.getUint8(8)] || 'idle',
    action: ACTION_TABLE[view.getUint8(9)] || '',
    phase: view.getUint8(10) / 255,
    flags: view.getUint8(11),
  };
}

function clampQ(v, lo, hi) {
  v = Math.round(v);
  return v < lo ? lo : v > hi ? hi : v;
}

/**
 * Remote player interpolation: keeps a short ring of snapshots and writes
 * the interpolated result back into a snapshot-shaped object each frame.
 */
export class SnapshotBuffer {
  constructor(interpDelay = 0.12) {
    this.delay = interpDelay;
    this.buf = [];            // {t, snap}
    this.latest = null;
  }

  push(t, snap) {
    this.latest = snap;
    this.buf.push({ t, snap });
    if (this.buf.length > 32) this.buf.shift();
  }

  /** @returns {object|null} interpolated snapshot at render time `now` */
  sample(now) {
    const target = now - this.delay;
    const b = this.buf;
    if (!b.length) return null;
    if (b.length === 1 || target <= b[0].t) return b[0].snap;
    for (let i = 0; i < b.length - 1; i++) {
      const a = b[i], c = b[i + 1];
      if (target >= a.t && target <= c.t) {
        const u = (target - a.t) / Math.max(1e-4, c.t - a.t);
        return lerpSnap(a.snap, c.snap, u);
      }
    }
    return b[b.length - 1].snap;
  }
}

function lerpSnap(a, b, u) {
  return {
    x: a.x + (b.x - a.x) * u,
    y: a.y + (b.y - a.y) * u,
    z: a.z + (b.z - a.z) * u,
    yaw: a.yaw + shortAngle(a.yaw, b.yaw) * u,
    state: u < 0.5 ? a.state : b.state,
    action: u < 0.5 ? a.action : b.action,
    phase: a.phase + (b.phase - a.phase) * u,
    flags: b.flags,
  };
}

function shortAngle(a, b) {
  let d = (b - a) % 360;
  if (d > 180) d -= 360;
  if (d < -180) d += 360;
  return d;
}

export default { encodeSnapshot, decodeSnapshot, SnapshotBuffer };
