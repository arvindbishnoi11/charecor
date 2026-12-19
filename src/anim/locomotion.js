/**
 * locomotion.js — 8-direction gait selection + playback-time sync.
 *
 * The baked locomotion clips carry `animation/locomotion_params.json`
 * metadata (clip_speed = m/s at timeScale 1). Given a desired ground speed
 * we solve   timeScale = desiredSpeed / clipSpeed   so foot-contact travel
 * matches the authoritative movement speed exactly (in-place animation,
 * networked root motion stays visual-only).
 */

/** Direction table: [strafe, forward] in character space, +X = left, +Z = fwd. */
export const DIRS = [
  { key: 'Forward',       v: [0, 1] },
  { key: 'Forward_Left',  v: [-0.7071, 0.7071] },
  { key: 'Forward_Right', v: [0.7071, 0.7071] },
  { key: 'Backward',      v: [0, -1] },
  { key: 'Backward_Left', v: [-0.7071, -0.7071] },
  { key: 'Backward_Right', v: [0.7071, -0.7071] },
  { key: 'Left',          v: [-1, 0] },
  { key: 'Right',         v: [1, 0] },
];

const GAIT_PREFIX = { walk: 'Walk', run: 'Run', sprint: 'Sprint', crouch: 'Crouch', prone: 'Prone', swim: 'Swim' };

export class LocomotionController {
  /**
   * @param {Map<string,object>} manifestByName name → entry (with numeric id)
   * @param {Record<string, {gait:string, speed:number}>} locoParams
   */
  constructor(manifestByName, locoParams) {
    this.manifestByName = manifestByName;
    this.locoParams = locoParams || {};
    this.num = new Map();              // '011_Walk_Forward' → 11
    for (const e of manifestByName.values()) this.num.set(e.name, e.id);
  }

  /** Nearest of the 8 direction keys for a character-space move vector. */
  static nearestDir(dx, dz) {
    const len = Math.hypot(dx, dz);
    if (len < 1e-4) return 'Forward';
    const ux = dx / len, uz = dz / len;
    let best = DIRS[0], bestDot = -2;
    for (const d of DIRS) {
      const dot = ux * d.v[0] + uz * d.v[1];
      if (dot > bestDot) { bestDot = dot; best = d; }
    }
    return best.key;
  }

  /**
   * Resolve a clip name for a gait + direction. Falls back gracefully when
   * a diagonal or crouch/prone variant does not exist.
   * @param {'walk'|'run'|'sprint'|'crouch'|'prone'|'swim'} gait
   * @param {string} dirKey one of DIRS[].key
   */
  clipFor(gait, dirKey) {
    const prefix = GAIT_PREFIX[gait] || 'Walk';
    // fallback chain: sprint clips only cover forward+diagonals+start/stop,
    // so a missing sprint direction degrades to run, then walk.
    const chain = prefix === 'Sprint' ? ['Sprint', 'Run', 'Walk']
      : prefix === 'Run' ? ['Run', 'Walk'] : [prefix];
    for (const p of chain) {
      for (const [name, e] of this.manifestByName) {
        if (e.animation === `${p}_${dirKey}`) return name;
      }
    }
    // last resort: forward variant of the first chain member
    for (const p of chain) {
      for (const [name, e] of this.manifestByName) {
        if (e.animation === `${p}_Forward`) return name;
      }
    }
    return null;
  }

  idleClip(stance = 'stand') {
    const want = stance === 'crouch' ? 'Crouch_Idle'
      : stance === 'prone' ? 'Prone_Idle'
      : 'Idle_Alert';
    for (const [name, e] of this.manifestByName) {
      if (e.animation === want) return name;
    }
    return null;
  }

  /** speed (m/s) for a clip at timeScale 1 — from baked params, else guesses. */
  clipSpeed(name) {
    const p = this.locoParams[name];
    if (p && p.speed) return p.speed;
    const e = this.manifestByName.get(name);
    const g = e?.animation?.split('_')[0]?.toLowerCase();
    return { walk: 1.15, run: 3.4, sprint: 4.5, crouch: 1.0 }[g] || 1.2;
  }

  /**
   * timeScale needed so the clip's foot travel matches `desiredSpeed`.
   * Clamped to [0.55, 2.4] to keep gait readable.
   */
  timeScaleFor(name, desiredSpeed) {
    const cs = this.clipSpeed(name);
    const ts = desiredSpeed / cs;
    return Math.min(2.4, Math.max(0.55, ts));
  }
}

export default LocomotionController;
