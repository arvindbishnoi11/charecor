/**
 * vfx_engine.js — reusable pooled particle VFX for the animation system.
 *
 * Rules (product requirements):
 *  - purely visual: never writes to gameplay state, hitboxes or replication
 *  - pooled: zero allocations during play; emitters are pre-created
 *  - quality presets low / med / high scale pool size, particle counts and
 *    sprite resolution — for low-end Android and i3/8GB targets
 *  - inactive characters are skipped: `emitter.enabled = false` stops all
 *    updates for that owner (remote players outside relevance)
 *
 * Emitters: muzzle, impact, shell, heal, grenadeTrail, glooPlace,
 *           reviveBeam, damageHit, emoteBurst, landDust
 */

import * as THREE from '../../vendor/three.module.js';

export const QUALITY = {
  low:  { maxParticles: 256,  spriteSize: 0.06, burstScale: 0.5, trails: false },
  med:  { maxParticles: 1024, spriteSize: 0.08, burstScale: 1.0, trails: true  },
  high: { maxParticles: 4096, spriteSize: 0.10, burstScale: 1.6, trails: true  },
};

function makeSpriteTexture() {
  const c = document.createElement('canvas');
  c.width = c.height = 64;
  const g = c.getContext('2d');
  const grad = g.createRadialGradient(32, 32, 2, 32, 32, 30);
  grad.addColorStop(0, 'rgba(255,255,255,1)');
  grad.addColorStop(0.4, 'rgba(255,255,255,.55)');
  grad.addColorStop(1, 'rgba(255,255,255,0)');
  g.fillStyle = grad;
  g.fillRect(0, 0, 64, 64);
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

class Particle {
  constructor() {
    this.alive = false;
    this.pos = new THREE.Vector3();
    this.vel = new THREE.Vector3();
    this.life = 0; this.maxLife = 1;
    this.size0 = 1; this.size1 = 0;
    this.color = new THREE.Color(1, 1, 1);
    this.drag = 0.98; this.gravity = 0;
    this.idx = -1;
  }
}

/** One pooled Points cloud shared by every effect of one owner. */
class ParticlePool {
  constructor(scene, capacity, texture) {
    this.capacity = capacity;
    this.items = Array.from({ length: capacity }, () => new Particle());
    this.free = [];
    for (let i = capacity - 1; i >= 0; i--) this.free.push(i);

    const geo = new THREE.BufferGeometry();
    this.positions = new Float32Array(capacity * 3);
    this.colors = new Float32Array(capacity * 3);
    this.sizes = new Float32Array(capacity);
    geo.setAttribute('position', new THREE.BufferAttribute(this.positions, 3));
    geo.setAttribute('color', new THREE.BufferAttribute(this.colors, 3));
    geo.setAttribute('size', new THREE.BufferAttribute(this.sizes, 1));
    geo.setDrawRange(0, capacity);

    const mat = new THREE.PointsMaterial({
      size: 0.09, map: texture, vertexColors: true,
      transparent: true, depthWrite: false,
      blending: THREE.AdditiveBlending, sizeAttenuation: true,
    });
    this.points = new THREE.Points(geo, mat);
    this.points.frustumCulled = false;
    this.points.name = 'vfx-pool';
    scene.add(this.points);
    this.geo = geo;
  }

  spawn(opts) {
    const i = this.free.pop();
    if (i === undefined) return null;         // pool exhausted → drop (by design)
    const p = this.items[i];
    p.alive = true; p.idx = i;
    p.pos.copy(opts.pos);
    p.vel.copy(opts.vel || new THREE.Vector3());
    p.life = 0; p.maxLife = opts.life ?? 0.8;
    p.size0 = opts.size0 ?? 0.1; p.size1 = opts.size1 ?? 0.0;
    p.color.set(opts.color || 0xffffff);
    p.drag = opts.drag ?? 0.97;
    p.gravity = opts.gravity ?? 0;
    this.positions[i * 3] = p.pos.x;
    this.positions[i * 3 + 1] = p.pos.y;
    this.positions[i * 3 + 2] = p.pos.z;
    return p;
  }

  update(dt) {
    const { positions, colors, sizes, items } = this;
    for (let i = 0; i < this.capacity; i++) {
      const p = items[i];
      if (!p.alive) { sizes[i] = 0; continue; }
      p.life += dt;
      if (p.life >= p.maxLife) {
        p.alive = false; sizes[i] = 0; this.free.push(i); continue;
      }
      p.vel.y -= p.gravity * dt;
      p.vel.multiplyScalar(Math.pow(p.drag, dt * 60));
      p.pos.addScaledVector(p.vel, dt);
      positions[i * 3] = p.pos.x;
      positions[i * 3 + 1] = p.pos.y;
      positions[i * 3 + 2] = p.pos.z;
      const t = p.life / p.maxLife;
      const s = p.size0 + (p.size1 - p.size0) * t;
      sizes[i] = s;
      colors[i * 3] = p.color.r; colors[i * 3 + 1] = p.color.g; colors[i * 3 + 2] = p.color.b;
    }
    this.geo.attributes.position.needsUpdate = true;
    this.geo.attributes.color.needsUpdate = true;
    this.geo.attributes.size.needsUpdate = true;
  }
}

const PRESETS = {
  muzzle:       { n: 10, color: 0xffd27a, life: 0.16, speed: 3.5, size: 0.10 },
  impact:       { n: 8,  color: 0xffe9c0, life: 0.4,  speed: 2.4, size: 0.07, gravity: 9 },
  shell:        { n: 1,  color: 0xd9b45a, life: 0.9,  speed: 1.6, size: 0.05, gravity: 9.8 },
  heal:         { n: 14, color: 0x6dff9e, life: 1.1,  speed: 0.7, size: 0.09, gravity: -0.6 },
  grenadeTrail: { n: 3,  color: 0xff9a4d, life: 0.5,  speed: 0.3, size: 0.08 },
  glooPlace:    { n: 18, color: 0x9fd8ff, life: 0.7,  speed: 2.0, size: 0.10 },
  reviveBeam:   { n: 12, color: 0x7ff2ff, life: 1.0,  speed: 0.5, size: 0.10, gravity: -0.5 },
  damageHit:    { n: 12, color: 0xff5a5a, life: 0.45, speed: 2.8, size: 0.08, gravity: 7 },
  emoteBurst:   { n: 22, color: 0xffd166, life: 1.2,  speed: 1.8, size: 0.09, gravity: 2 },
  landDust:     { n: 10, color: 0xcbb99a, life: 0.55, speed: 1.4, size: 0.12, gravity: 3 },
};

export class VfxEngine {
  /** @param {THREE.Scene} scene */
  constructor(scene, quality = 'med') {
    this.scene = scene;
    this.tex = makeSpriteTexture();
    this.pool = new ParticlePool(scene, QUALITY[quality].maxParticles, this.tex);
    this.quality = quality;
    this.enabled = true;
    this._tmp = new THREE.Vector3();
  }

  setQuality(q) {
    if (!QUALITY[q] || q === this.quality) return;
    // rebuild pool at new capacity (rare operation — settings change)
    this.scene.remove(this.pool.points);
    this.pool.geo.dispose();
    this.pool.points.material.dispose();
    this.quality = q;
    this.pool = new ParticlePool(this.scene, QUALITY[q].maxParticles, this.tex);
  }

  /**
   * Fire a preset effect at a world position.
   * @param {keyof typeof PRESETS} kind
   * @param {THREE.Vector3|{x:number,y:number,z:number}} pos
   * @param {{dir?:THREE.Vector3, color?:number, scale?:number}} o
   */
  burst(kind, pos, { dir, color, scale = 1 } = {}) {
    if (!this.enabled) return;
    const pre = PRESETS[kind];
    if (!pre) return;
    const q = QUALITY[this.quality];
    const n = Math.max(1, Math.round(pre.n * q.burstScale * scale));
    for (let i = 0; i < n; i++) {
      const v = this._tmp.set(
        (Math.random() - 0.5) * 2,
        (Math.random() - 0.5) * 2,
        (Math.random() - 0.5) * 2,
      );
      if (dir) v.addScaledVector(dir, 1.4);
      v.normalize().multiplyScalar(pre.speed * (0.5 + Math.random() * 0.8) * scale);
      this.pool.spawn({
        pos, vel: v.clone(),
        life: pre.life * (0.7 + Math.random() * 0.6),
        size0: pre.size * q.spriteSize * 12 * (0.8 + Math.random() * 0.5),
        size1: 0,
        color: color ?? pre.color,
        gravity: pre.gravity ?? 0,
      });
    }
  }

  update(dt) { if (this.enabled) this.pool.update(dt); }
}

export default VfxEngine;
