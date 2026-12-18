/**
 * ik.js — runtime two-hand IK.
 *
 * `solveTwoBone` is the classic law-of-cosines limb solver used for the
 * support hand on forearms/grips: given shoulder world position, a target
 * and a pole direction it produces elbow/knee angles that the animation
 * layer can apply as additive offsets on top of the clip.
 *
 * The baked clips already carry authored IK results; this module exists so
 * gameplay can *retarget* the support hand live (e.g. grabbing a ledge,
 * holding a two-hand weapon at arbitrary aim points).
 */

import * as THREE from '../../vendor/three.module.js';

const _a = new THREE.Vector3();
const _b = new THREE.Vector3();
const _c = new THREE.Vector3();
const _ab = new THREE.Vector3();
const _cb = new THREE.Vector3();

/**
 * Two-bone IK: places `mid` so that |root-mid| = l1 and |mid-tip| = l2 and
 * mid lands on the plane defined by root, tip and pole.
 *
 * Writes world positions into `outMid` / `outTip`.
 * @returns {{bend:number, stretch:number}} bend angle (rad) + reach ratio
 */
export function solveTwoBone(root, target, pole, l1, l2, outMid, outTip) {
  _a.copy(root); _b.copy(target); _c.copy(pole);
  _ab.subVectors(_b, _a);
  const d = _ab.length() || 1e-6;
  const reach = (l1 + l2) * 0.999;
  const clamped = Math.min(d, reach);
  _ab.normalize();

  // pole plane: component of pole perpendicular to ab
  _cb.subVectors(_c, _a);
  const proj = _cb.dot(_ab);
  _cb.addScaledVector(_ab, -proj);
  if (_cb.lengthSq() < 1e-8) _cb.set(0, 0, 1).addScaledVector(_ab, -_ab.z);
  _cb.normalize();

  // law of cosines for the bend
  const cosA = Math.min(1, Math.max(-1,
    (l1 * l1 + clamped * clamped - l2 * l2) / (2 * l1 * clamped)));
  const sinA = Math.sqrt(1 - cosA * cosA);

  outMid.copy(_a)
    .addScaledVector(_ab, l1 * cosA)
    .addScaledVector(_cb, l1 * sinA);
  outTip.copy(_a).addScaledVector(_ab, clamped);

  return {
    bend: Math.acos(cosA),
    stretch: d / (l1 + l2),
  };
}

/**
 * Convenience: solve for a bone chain already in the scene, returning the
 * world-space mid joint so the caller can convert to local rotations.
 */
export function solveChain(upper, lower, targetWorld, poleWorld, l1, l2) {
  const root = new THREE.Vector3();
  const mid = new THREE.Vector3();
  const tip = new THREE.Vector3();
  upper.getWorldPosition(root);
  const r = solveTwoBone(root, targetWorld, poleWorld, l1, l2, mid, tip);
  return { mid, tip, ...r };
}

/** Length constants matching the army3 rig (meters). */
export const RIG = {
  upperArm: 0.2724, forearm: 0.2815,
  thigh: 0.4285, calf: 0.4534,
};

export default solveTwoBone;
