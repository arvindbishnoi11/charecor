/**
 * animation_player.js — layered playback on a single three.js mixer.
 *
 * Design notes
 * - One AnimationMixer per model. Layering is achieved through *clip track
 *   sets*: a clip baked with MASK_UPPER only carries upper-body tracks, so
 *   playing it at weight w blends (1-w)·base + w·overlay on the bones it
 *   owns while bones it does not own stay100 % on the base clip (three's
 *   PropertyMixer normalises per binding). No bone bookkeeping needed.
 * - Additive clips (baked rest-relative, blendMode Additive) stack on top
 *   without touching the base weights — used by the breathing/low-HP layer.
 * - Every transition reports its crossfade so the state machine can respect
 *   the manifest's per-category timings.
 */

import * as THREE from '../../vendor/three.module.js';

/** The ten runtime animation layers (name → role). */
export const LAYERS = [
  { id: 'base',        role: 'full-body locomotion / idle',        priority: 0,  mask: 'full' },
  { id: 'locomotion',  role: '8-direction gait overlays',          priority: 10, mask: 'full' },
  { id: 'upperBody',   role: 'weapon / aim / reload / heal',       priority: 20, mask: 'spine2+' },
  { id: 'lowerBody',   role: 'crouch / prone stance overlays',     priority: 15, mask: 'hips+legs' },
  { id: 'additive',    role: 'breathing, low-HP heave',            priority: 30, mask: 'full-additive' },
  { id: 'head',        role: 'look-at / attention',                priority: 40, mask: 'neck+head' },
  { id: 'leftArmIK',   role: 'two-hand support grip',              priority: 50, mask: 'left arm' },
  { id: 'rightArmIK',  role: 'weapon hand IK',                     priority: 50, mask: 'right arm' },
  { id: 'damage',      role: 'flinch / stagger overlay',           priority: 70, mask: 'full' },
  { id: 'emote',       role: 'full-body emote override',           priority: 80, mask: 'full' },
];

const LOOP_ONESHOT = { clampWhenFinished: true, loop: THREE.LoopOnce };

export class AnimationPlayer {
  /**
   * @param {THREE.Object3D} root   model root containing the SkinnedMesh
   * @param {THREE.AnimationClip[]} clips  clips from army3_animated.glb
   * @param {Map<string, object>} manifestByName  name → manifest entry
   */
  constructor(root, clips, manifestByName) {
    this.root = root;
    this.mixer = new THREE.AnimationMixer(root);
    this.manifestByName = manifestByName;
    this.clips = new Map(clips.map((c) => [c.name, c]));
    this.actions = new Map();          // name → AnimationAction
    this.base = null;                  // current base action
    this.baseName = null;
    this.slots = new Map();            // layerId → {action, name, weight}
    this.timeScale = 1;
    this._pendingStop = new Set();
  }

  has(name) { return this.clips.has(name); }

  _action(name) {
    let a = this.actions.get(name);
    if (!a) {
      const clip = this.clips.get(name);
      if (!clip) return null;
      a = this.mixer.clipAction(clip);
      this.actions.set(name, a);
    }
    return a;
  }

  _entry(name) { return this.manifestByName.get(name) || {}; }

  /**
   * Switch the base (full-body) clip.
   * @param {string} name
   * @param {{fade?:number, timeScale?:number, loop?:boolean, restart?:boolean}} o
   */
  playBase(name, { fade = 0.18, timeScale = 1, loop, restart = false } = {}) {
    const a = this._action(name);
    if (!a) return false;
    if (this.baseName === name && !restart) {
      a.timeScale = timeScale;
      return true;
    }
    const entry = this._entry(name);
    const doLoop = loop ?? (entry.loop !== false);
    a.reset();
    a.enabled = true;
    a.setEffectiveTimeScale(timeScale);
    a.setEffectiveWeight(1);
    if (doLoop) { a.setLoop(THREE.LoopRepeat, Infinity); a.clampWhenFinished = false; }
    else { a.setLoop(THREE.LoopOnce, 1); a.clampWhenFinished = true; }
    a.play();

    const prev = this.base;
    if (prev && prev !== a && fade > 0) {
      prev.crossFadeTo(a, fade, false);
      // safety: ensure the old action actually fades even on odd timings
      a.fadeIn(fade);
      prev.fadeOut(fade);
    } else if (prev && prev !== a) {
      prev.stop();
    }
    this.base = a;
    this.baseName = name;
    return true;
  }

  setBaseTimeScale(ts) {
    this.timeScale = ts;
    if (this.base) this.base.setEffectiveTimeScale(ts);
  }

  /**
   * Play an overlay on one of the layered slots.
   * @param {'upperBody'|'lowerBody'|'additive'|'head'|'damage'|'emote'} layerId
   * @param {string} name
   * @param {{fade?:number, weight?:number, loop?:boolean, timeScale?:number}} o
   */
  playOverlay(layerId, name, { fade = 0.15, weight = 1, loop, timeScale = 1 } = {}) {
    const a = this._action(name);
    if (!a) return false;
    const entry = this._entry(name);
    const doLoop = loop ?? !!entry.loop;

    const cur = this.slots.get(layerId);
    if (cur && cur.name === name) {
      a.setEffectiveWeight(weight);
      a.setEffectiveTimeScale(timeScale);
      return true;
    }
    a.reset();
    a.enabled = true;
    a.setEffectiveWeight(weight);
    a.setEffectiveTimeScale(timeScale);
    if (doLoop) { a.setLoop(THREE.LoopRepeat, Infinity); a.clampWhenFinished = false; }
    else { a.setLoop(THREE.LoopOnce, 1); a.clampWhenFinished = true; }
    // additive clips must blend additively
    a.blendMode = entry.layer === 'additive'
      ? THREE.AdditiveAnimationBlendMode
      : THREE.NormalAnimationBlendMode;
    a.play();

    if (cur && cur.action && cur.action !== a) {
      if (fade > 0) { cur.action.fadeOut(fade); a.fadeIn(fade); }
      else cur.action.stop();
    } else if (fade > 0) {
      a.fadeIn(fade);
    }
    this.slots.set(layerId, { action: a, name, weight });
    return true;
  }

  /** Stop whatever is playing on a layer slot. */
  stopOverlay(layerId, fade = 0.15) {
    const cur = this.slots.get(layerId);
    if (!cur) return;
    if (fade > 0) cur.action.fadeOut(fade);
    else cur.action.stop();
    this.slots.delete(layerId);
  }

  isOverlayPlaying(layerId) { return this.slots.has(layerId); }
  overlayName(layerId) { return this.slots.get(layerId)?.name ?? null; }

  /** Base clip progress 0..1 (for the scrubber). */
  progress() {
    if (!this.base) return 0;
    const d = this.base.getClip().duration || 1;
    return (this.base.time % d) / d;
  }

  currentTime() { return this.base ? this.base.time : 0; }
  currentDuration() { return this.base ? this.base.getClip().duration : 0; }

  update(dt) { this.mixer.update(dt); }
}

export default AnimationPlayer;
