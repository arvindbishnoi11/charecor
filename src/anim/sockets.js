/**
 * sockets.js — attachment sockets bound to skeleton bones.
 *
 * Sockets are plain Object3D nodes parented to a bone with a local offset,
 * so props (weapon, muzzle flash anchor, grenade, medkit, revive beam…)
 * inherit the exact animated transform with zero per-frame script work.
 */

import * as THREE from '../../vendor/three.module.js';

/** socket name → { bone: bone-name suffix, offset:[x,y,z], rot:[deg x,y,z] } */
export const SOCKET_DEFS = {
  RightHandSocket:   { bone: 'RightHand',   offset: [0.0, 0.09, 0.02],  rot: [-90, 0, 0] },
  LeftHandSocket:    { bone: 'LeftHand',    offset: [0.0, 0.09, 0.02],  rot: [-90, 0, 0] },
  HeadSocket:        { bone: 'Head',        offset: [0.0, 0.14, 0.0],   rot: [0, 0, 0] },
  ChestSocket:       { bone: 'Spine2',      offset: [0.0, 0.14, 0.06],  rot: [0, 0, 0] },
  BackSocket:        { bone: 'Spine1',      offset: [0.0, 0.10, -0.10], rot: [0, 0, 0] },
  HipsSocket:        { bone: 'Hips',        offset: [0.0, 0.10, 0.0],   rot: [0, 0, 0] },
  RightFootSocket:   { bone: 'RightFoot',   offset: [0.0, 0.0, 0.08],   rot: [0, 0, 0] },
  LeftFootSocket:    { bone: 'LeftFoot',    offset: [0.0, 0.0, 0.08],   rot: [0, 0, 0] },
  MuzzleSocket:      { bone: 'RightHand',   offset: [0.0, 0.10, 0.46],  rot: [-90, 0, 0] },
  GrenadeTipSocket:  { bone: 'RightHand',   offset: [0.0, 0.10, 0.10],  rot: [-90, 0, 0] },
};

/**
 * @param {THREE.Object3D} root model root (army3_animated.glb scene)
 * @returns {Map<string, THREE.Object3D>}
 */
export function createSockets(root) {
  const sockets = new Map();
  const bones = new Map();
  root.traverse((o) => {
    if (o.isBone) {
      // strip Mixamo / character prefixes: 'mott_var01:Hips', 'mott_var01Hips', 'mixamorig:Hips' → 'Hips'
      const short = o.name.split(':').pop().replace(/^mott_var01/, '');
      bones.set(short, o);
      bones.set(o.name, o);
    }
  });

  for (const [name, def] of Object.entries(SOCKET_DEFS)) {
    const bone = bones.get(def.bone);
    if (!bone) { console.warn('[sockets] bone not found:', def.bone); continue; }
    const node = new THREE.Object3D();
    node.name = name;
    node.position.fromArray(def.offset);
    node.rotation.set(
      THREE.MathUtils.degToRad(def.rot[0]),
      THREE.MathUtils.degToRad(def.rot[1]),
      THREE.MathUtils.degToRad(def.rot[2]),
    );
    bone.add(node);
    sockets.set(name, node);
  }
  return sockets;
}

export default createSockets;
