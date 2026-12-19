/**
 * game_systems.js — healing, throwable, damage and revive systems.
 *
 * Each system is gameplay-light: it validates rules, then drives the
 * animation state machine + VFX. Nothing here mutates transforms directly —
 * motion always comes from clips, keeping visual animation separate from
 * authoritative movement (network requirement).
 */

import * as THREE from '../../vendor/three.module.js';

/* ------------------------------------------------------------------ heal */
export class HealSystem {
  /** @param {{sm:any, vfx:import('../vfx/vfx_engine.js').VfxEngine, sockets:Map<string,THREE.Object3D>}} ctx */
  constructor(ctx) {
    this.ctx = ctx;
    this.items = { medkit: { anim: 'Medikit_Use_Loop', dur: 4.0, charges: 3 },
                   bandage: { anim: 'Bandage_Use', dur: 2.6, charges: 5 } };
    this.active = null;
  }

  /** @returns {boolean} started? */
  use(kind = 'medkit') {
    const item = this.items[kind];
    if (!item || this.active) return false;
    const ok = this.ctx.sm.playAction(item.anim);
    if (!ok) return false;
    this.active = { kind, endsAt: this.ctx.sm.time + item.dur };
    const hand = this.ctx.sockets.get('RightHandSocket');
    if (hand) {
      const p = new THREE.Vector3();
      hand.getWorldPosition(p);
      this.ctx.vfx.burst('heal', p, { scale: 1 });
    }
    return true;
  }

  cancel() {
    if (!this.active) return;
    this.ctx.sm.stopAction();
    this.active = null;
  }

  update(dt) {
    if (this.active) {
      const p = new THREE.Vector3();
      const hand = this.ctx.sockets.get('RightHandSocket');
      if (hand) {
        hand.getWorldPosition(p);
        if (Math.random() < dt * 8) this.ctx.vfx.burst('heal', p, { scale: 0.4 });
      }
      if (this.ctx.sm.time >= this.active.endsAt) this.active = null;
    }
  }
}

/* ------------------------------------------------------------ throwable */
export class ThrowableSystem {
  constructor(ctx) {
    this.ctx = ctx;
    this.cooldown = 0;
    this.primeEnd = -1;
    this.meshes = [];           // thrown visuals (pooled by the game)
  }

  /** Prime a grenade (hold) — plays Grenade_Prepare + Aim. */
  prime(type = 'frag') {
    if (this.cooldown > this.ctx.sm.time) return false;
    if (!this.ctx.sm.playAction('Grenade_Prepare')) return false;
    this.primeEnd = this.ctx.sm.time + 1.6;
    this.type = type;
    return true;
  }

  /** Release: throw arc is gameplay-owned; animation + vfx only. */
  release(origin, dir) {
    if (this.primeEnd < 0) return null;
    this.primeEnd = -1;
    this.ctx.sm.playAction('Grenade_Throw', { force: true });
    this.cooldown = this.ctx.sm.time + 0.8;
    const tip = this.ctx.sockets.get('GrenadeTipSocket');
    const p = new THREE.Vector3();
    if (tip) tip.getWorldPosition(p); else p.copy(origin);
    this.ctx.vfx.burst('grenadeTrail', p, { dir });
    return { origin: p.clone(), dir: dir.clone(), type: this.type };
  }

  cancel() {
    if (this.primeEnd < 0) return;
    this.primeEnd = -1;
    this.ctx.sm.playAction('Grenade_Cancel', { force: true });
  }

  placeGloo(origin, normal) {
    if (!this.ctx.sm.playAction('GlooWall_Place')) return null;
    this.ctx.vfx.burst('glooPlace', origin, { dir: normal });
    return { origin: origin.clone(), normal: normal.clone() };
  }

  update() { /* cooldowns only */ }
}

/* ---------------------------------------------------------------- damage */
export const HIT_DIRS = ['Hit_Front', 'Hit_Back', 'Hit_Left', 'Hit_Right'];

export class DamageSystem {
  constructor(ctx) {
    this.ctx = ctx;
    this.hp = 100;
    this.maxHp = 100;
  }

  /**
   * @param {number} amount
   * @param {'front'|'back'|'left'|'right'|'head'} dir
   */
  apply(amount, dir = 'front') {
    this.hp = Math.max(0, this.hp - amount);
    const clip = dir === 'head' ? 'Hit_Head'
      : HIT_DIRS[{ front: 0, back: 1, left: 2, right: 3 }[dir] ?? 0];
    this.ctx.sm.playAction(clip, { force: true });
    const chest = this.ctx.sockets.get('ChestSocket');
    if (chest) {
      const p = new THREE.Vector3();
      chest.getWorldPosition(p);
      this.ctx.vfx.burst('damageHit', p, { scale: 0.8 });
    }
    if (this.hp <= 0) this.die(dir);
    return this.hp;
  }

  die(dir = 'front') {
    const clip = dir === 'left' ? 'Death_Left'
      : dir === 'right' ? 'Death_Right'
      : dir === 'back' ? 'Death_Back' : 'Death_Front';
    this.ctx.sm.playAction(clip, { force: true });
  }

  revive(amount = 100) { this.hp = Math.min(this.maxHp, amount); }
}

/* ---------------------------------------------------------------- revive */
export class ReviveSystem {
  constructor(ctx) {
    this.ctx = ctx;
    this.phase = null;          // null | 'giving' | 'receiving'
    this.endsAt = -1;
  }

  /** I revive a downed ally (I am standing). */
  startGiving() {
    if (this.phase) return false;
    if (!this.ctx.sm.playAction('Revive_Start')) return false;
    this.phase = 'giving';
    this.endsAt = this.ctx.sm.time + 1.2 + 3.0;   // start + loop
    const p = new THREE.Vector3();
    const hand = this.ctx.sockets.get('RightHandSocket');
    if (hand) hand.getWorldPosition(p);
    this.ctx.vfx.burst('reviveBeam', p, { scale: 1.2 });
    return true;
  }

  /** I am down and being revived. */
  startReceiving() {
    if (this.phase) return false;
    if (!this.ctx.sm.playAction('Being_Revived')) return false;
    this.phase = 'receiving';
    this.endsAt = this.ctx.sm.time + 3.0;
    return true;
  }

  /** Self-revive attempt (Knockdown → Self_Revive). */
  selfRevive() {
    if (this.phase) return false;
    if (!this.ctx.sm.playAction('Self_Revive')) return false;
    this.phase = 'receiving';
    this.endsAt = this.ctx.sm.time + 3.5;
    return true;
  }

  finish() {
    if (!this.phase) return;
    const wasGiving = this.phase === 'giving';
    this.phase = null;
    if (wasGiving) this.ctx.sm.playAction('Revive_Finish', { force: true });
  }

  update() {
    if (this.phase && this.ctx.sm.time >= this.endsAt) this.finish();
  }
}

export default { HealSystem, ThrowableSystem, DamageSystem, ReviveSystem };
