/**
 * state_machine.js — hierarchical animation state machine.
 *
 * Hierarchy
 *   root
 *   ├─ locomotion   (idle / walk / run / sprint ×8dir, crouch, prone, air, swim)
 *   │   └─ speed solved per-frame → clip timeScale (foot speed == game speed)
 *   └─ action       (fire, reload, melee, heal, throw, emote, damage, revive…)
 *       ├─ priority from the manifest (damage 90 > reload/shoot 70 > …)
 *       └─ crossfade from the manifest per category (damage 0.08s, weapon 0.22s …)
 *
 * Visual-only: the machine never moves the root — position/velocity come
 * from the gameplay controller or the replication snapshot.
 */

import { LocomotionController } from './locomotion.js';

export const STANCE = { STAND: 'stand', CROUCH: 'crouch', PRONE: 'prone' };
export const MOVE = { IDLE: 'idle', WALK: 'walk', RUN: 'run', SPRINT: 'sprint', AIR: 'air', SWIM: 'swim' };

const CAT_XFADE = { // fallback crossfades (seconds) when manifest lacks one
  'Damage & Death': 0.08, 'Knockdown & Revive': 0.12,
  'Shooting & Aiming': 0.10, 'Melee Combat': 0.12,
  'Jumping & Landing': 0.12, 'Weapon Handling': 0.22,
  'Reloading': 0.15, 'Medikit & Healing': 0.22,
  'Grenade & Gloo Wall': 0.22, 'Premium VFX Emotes': 0.25,
  'Lobby & Victory': 0.25, 'Swimming': 0.25,
  'Parachute & Skydiving': 0.30,
};

export class AnimationStateMachine {
  /**
   * @param {import('./animation_player.js').AnimationPlayer} player
   * @param {Map<string,object>} manifestByName
   * @param {Record<string,object>} locoParams
   */
  constructor(player, manifestByName, locoParams) {
    this.player = player;
    this.manifestByName = manifestByName;
    this.loco = new LocomotionController(manifestByName, locoParams);

    // locomotion state
    this.stance = STANCE.STAND;
    this.move = MOVE.IDLE;
    this.dirKey = 'Forward';
    this.speed = 0;              // desired ground speed (m/s)
    this.airborne = false;
    this.swimming = false;

    // action state
    this.action = null;          // current action clip name
    this.actionEntry = null;
    this.actionUntil = -1;       // game-time when a one-shot action ends
    this.actionLockUntil = -1;   // no new action before this time

    this.time = 0;               // internal clock (s)
    this.onEvent = null;         // (clipName, eventName) => void
    this._lastBase = null;
    this._lastDir = null;
    this._lastMove = null;
  }

  // ---------------------------------------------------------------- helpers
  _entry(name) { return this.manifestByName.get(name) || null; }

  _byAnimation(anim) {
    for (const [name, e] of this.manifestByName) if (e.animation === anim) return name;
    return null;
  }

  crossfadeFor(entry) {
    if (!entry) return 0.18;
    return entry.crossfade ?? CAT_XFADE[entry.category] ?? 0.18;
  }

  priorityOf(entry) { return entry?.priority ?? 0; }

  // ------------------------------------------------------------ locomotion
  /**
   * @param {{stance:string, move:string, dirX:number, dirZ:number,
   *          speed:number, airborne?:boolean, swimming?:boolean}} s
   */
  setLocomotion(s) {
    if (s.stance !== undefined) this.stance = s.stance;
    if (s.move !== undefined) this.move = s.move;
    if (s.speed !== undefined) this.speed = s.speed;
    this.airborne = !!s.airborne;
    this.swimming = !!s.swimming;
    if (s.dirX !== undefined || s.dirZ !== undefined) {
      this.dirKey = LocomotionController.nearestDir(s.dirX || 0, s.dirZ || 0);
    }
  }

  _resolveBaseClip() {
    if (this.swimming) {
      if (this.move === MOVE.IDLE) return this.loco.idleClip('stand') && this.loco.clipFor('swim', 'Forward');
      return this.loco.clipFor('swim', this.dirKey === 'Forward' ? 'Forward' : this.dirKey);
    }
    if (this.airborne) {
      return this._byAnimation('Jump_Up') || this._byAnimation('Jump_Start');
    }
    const stanceGait = this.stance === STANCE.CROUCH ? 'crouch'
      : this.stance === STANCE.PRONE ? 'prone' : null;

    if (this.move === MOVE.IDLE || this.speed < 0.05) {
      if (stanceGait === 'crouch') return this.loco.idleClip('crouch');
      if (stanceGait === 'prone') return this.loco.idleClip('prone');
      return this.loco.idleClip('stand');
    }
    if (stanceGait === 'prone') return this.loco.clipFor('prone', this.dirKey);
    if (stanceGait === 'crouch') return this.loco.clipFor('crouch', this.dirKey);

    let gait = 'walk';
    if (this.move === MOVE.SPRINT || this.speed >= 4.0) gait = 'sprint';
    else if (this.move === MOVE.RUN || this.speed >= 2.0) gait = 'run';
    const clip = this.loco.clipFor(gait, this.dirKey);
    return clip || this.loco.clipFor('walk', 'Forward');
  }

  _updateBase() {
    const name = this._resolveBaseClip();
    if (!name) return;
    if (name !== this._lastBase) {
      const entry = this._entry(name);
      const fade = this.airborne ? 0.10 : this.crossfadeFor(entry);
      const ts = this._timeScaleFor(name);
      this.player.playBase(name, { fade, timeScale: ts, restart: false });
      this._lastBase = name;
      this._lastMove = this.move;
      this._lastDir = this.dirKey;
    } else {
      // keep foot speed locked to gameplay speed even as speed changes
      this.player.setBaseTimeScale(this._timeScaleFor(name));
    }
  }

  _timeScaleFor(name) {
    if (this.airborne) return 1;
    if (this.move === MOVE.IDLE || this.speed < 0.05) return 1;
    return this.loco.timeScaleFor(name, this.speed);
  }

  // --------------------------------------------------------------- actions
  /**
   * Try to start a manifest action clip on its layer.
   * @param {string} animName manifest `animation` field, e.g. 'Rifle_Fire'
   * @param {{force?:boolean, hold?:boolean}} o
   * @returns {boolean} accepted?
   */
  playAction(animName, { force = false, hold = false } = {}) {
    const name = this._byAnimation(animName);
    if (!name) return false;
    const entry = this._entry(name);
    if (!force && this.time < this.actionLockUntil) return false;
    if (this.action && !force &&
        this.priorityOf(entry) < this.priorityOf(this.actionEntry)) {
      return false; // a higher-priority action owns the body
    }

    const layer = entry.layer === 'additive' ? 'additive'
      : entry.layer === 'upperbody' ? 'upperBody'
      : entry.category === 'Premium VFX Emotes' ||
        entry.category === 'Lobby & Victory' ? 'emote'
      : 'damage';

    // full-body actions pause the base clip visually by fading it out
    const fullBody = layer === 'emote' || layer === 'damage';
    const fade = this.crossfadeFor(entry);

    const ok = this.player.playOverlay(layer, name, {
      fade, weight: 1, loop: !!entry.loop,
    });
    if (!ok) return false;

    this.action = name;
    this.actionEntry = entry;
    if (fullBody) {
      // dim the locomotion base while a full-body override plays
      if (this.player.base) this.player.base.setEffectiveWeight(0.0);
    }

    if (!entry.loop) {
      const dur = entry.duration ?? 1;
      this.actionUntil = this.time + dur;
      this.actionLockUntil = this.time + Math.max(0, dur * 0.55, fade);
    } else {
      this.actionUntil = -1;
      this.actionLockUntil = this.time + 0.25;
    }

    // gameplay events (footsteps, shell eject, vfx triggers…) from manifest
    if (this.onEvent && entry.events?.length) {
      for (const ev of entry.events) this.onEvent(name, ev);
    }
    return true;
  }

  /** Stop the current action (e.g. reload cancel, emote stop). */
  stopAction(fade = 0.15) {
    if (!this.action) return;
    const entry = this.actionEntry;
    const layer = entry?.layer === 'additive' ? 'additive'
      : entry?.layer === 'upperbody' ? 'upperBody'
      : entry?.category === 'Premium VFX Emotes' ||
        entry?.category === 'Lobby & Victory' ? 'emote' : 'damage';
    this.player.stopOverlay(layer, fade);
    if (this.player.base) this.player.base.setEffectiveWeight(1);
    this.action = null;
    this.actionEntry = null;
    this.actionUntil = -1;
  }

  _tickAction() {
    if (this.action && this.actionUntil > 0 && this.time >= this.actionUntil) {
      this.stopAction(0.18);
    }
  }

  // ---------------------------------------------------------------- update
  /** @param {number} dt seconds */
  update(dt) {
    this.time += dt;
    this._tickAction();
    this._updateBase();
    this.player.update(dt);
  }

  /** true while a full-body action currently overrides locomotion */
  get busy() { return !!this.action; }
  get stateLabel() {
    if (this.action) return this.action;
    const g = this.move === MOVE.IDLE ? 'idle' : this.move;
    return `${this.stance}/${g}/${this.dirKey}`;
  }
}

export default AnimationStateMachine;
