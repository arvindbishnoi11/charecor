import {states} from './state.js';
export const weaponTypes=['unarmed','rifle','smg','shotgun','sniper','pistol','dual pistol','lmg','melee'];
const clamp=(v,a,b)=>Math.max(a,Math.min(v,b));
const angle=a=>Math.atan2(Math.sin(a),Math.cos(a));
/** 16-byte visual snapshot. Position / collision are not in this protocol.
 * The caller supplies a synchronized millisecond clock and orders packets by sequence number. */
export function encodeSnapshot(s){
  const b=new ArrayBuffer(16),v=new DataView(b);v.setUint8(0,1);v.setUint8(1,Math.max(0,states.indexOf(s.state)));v.setUint8(2,Math.max(0,weaponTypes.indexOf(s.weapon)));
  v.setUint8(3,(s.cancelled?1:0)|((s.damage&7)<<1));v.setUint16(4,clamp(s.clipId||0,0,300),true);v.setUint32(6,s.started>>>0,true);
  v.setInt8(10,Math.round(angle(s.direction||0)*127/Math.PI));v.setUint8(11,Math.round(clamp(s.speed||0,0,12)*255/12));
  v.setInt8(12,Math.round(angle(s.aimYaw||0)*127/Math.PI));v.setInt8(13,Math.round(clamp(s.aimPitch||0,-Math.PI/2,Math.PI/2)*254/Math.PI));v.setUint16(14,s.sequence&65535,true);return b;
}
export function decodeSnapshot(b){
  if(b.byteLength!==16)return null;const v=new DataView(b);const state=states[v.getUint8(1)],weapon=weaponTypes[v.getUint8(2)],clipId=v.getUint16(4,true);
  if(v.getUint8(0)!==1||!state||!weapon||clipId>300)return null;
  return {state,weapon,clipId,started:v.getUint32(6,true),cancelled:!!(v.getUint8(3)&1),damage:(v.getUint8(3)>>1)&7,direction:v.getInt8(10)*Math.PI/127,speed:v.getUint8(11)*12/255,aimYaw:v.getInt8(12)*Math.PI/127,aimPitch:v.getInt8(13)*Math.PI/254,sequence:v.getUint16(14,true)};
}
export function interpolateSnapshots(a,b,t){
  t=clamp(t,0,1);const lerp=(a,b)=>a+(b-a)*t,turn=(a,b)=>angle(a+angle(b-a)*t);
  return {...(t<1?a:b),speed:lerp(a.speed,b.speed),direction:turn(a.direction,b.direction),aimYaw:turn(a.aimYaw,b.aimYaw),aimPitch:lerp(a.aimPitch,b.aimPitch)};
}
export function actionAge(serverNow,wrappedStart){return Math.max(0,((serverNow>>>0)-wrappedStart)|0)/1000;}

/** Jitter buffer for remote animation state. Feed server-aligned receipt/sample times.
 * Network code owns connection, clock synchronization and authoritative gameplay. */
export class RemoteVisualBuffer {
  constructor(delayMs=100,maxSamples=32){this.delayMs=delayMs;this.maxSamples=maxSamples;this.samples=[];}
  push(buffer,serverSampleMs){
    const s=decodeSnapshot(buffer);if(!s||!Number.isFinite(serverSampleMs))return false;
    const prev=this.samples.at(-1);
    if(prev){const delta=(s.sequence-prev.s.sequence)&65535;if(!delta||delta>=32768||serverSampleMs<prev.at)return false;}
    this.samples.push({s,at:serverSampleMs});if(this.samples.length>this.maxSamples)this.samples.shift();return true;
  }
  sample(serverNow){
    const view=serverNow-this.delayMs;
    while(this.samples.length>2&&view>=this.samples[1].at)this.samples.shift();
    const [a,b]=this.samples;if(!a)return null;
    const t=b?(b.at===a.at?+(view>=b.at):(view-a.at)/(b.at-a.at)):0;
    const s=b?interpolateSnapshots(a.s,b.s,t):a.s;
    return {...s,actionTime:actionAge(view,s.started)};
  }
}
