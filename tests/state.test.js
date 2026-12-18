import test from 'node:test';
import assert from 'node:assert/strict';
import {ActionState,blendDirection,crossedMarkers} from '../src/state.js';
import {encodeSnapshot,decodeSnapshot,interpolateSnapshots,actionAge} from '../src/replication.js';
import {boneMap,captureRest,retargetClip,coreBones} from '../src/rig.js';
import * as T from 'three';

test('locomotion sector weights sum to one and match anatomical directions',()=>{
  assert.deepEqual(blendDirection(0,1)[0],[0,1]);assert.deepEqual(blendDirection(1,0)[0],[2,1]);assert.deepEqual(blendDirection(-1,0)[0],[3,1]);assert.deepEqual(blendDirection(1,-1)[0],[6,1]);
  const weights=blendDirection(1,2);assert.ok(weights.every(([,w])=>w>=0&&w<=1));assert.equal(weights[0][1]+weights[1][1],1);
});
test('actions reject lower priorities, moving emotes and death interruption',()=>{
  const s=new ActionState();s.setMovement({speed:2});assert.equal(s.trigger('Emote',263,0),null);
  assert.ok(s.trigger('Heal',167,0));assert.equal(s.trigger('Fire',108,0),null);assert.ok(s.trigger('Damage',179,1));
  assert.ok(s.trigger('Death',193,2));assert.equal(s.cancel(),null);assert.equal(s.trigger('Death',193,2),null);assert.ok(s.cancel(true));
});
test('markers fire once per crossing and are ordered across a wrap',()=>{
  const e=[{time:.15,type:'A'},{time:.85,type:'B'}];
  assert.deepEqual(crossedMarkers(e,.80,1.2,1,true).map(e=>e.type),['B','A']);assert.deepEqual(crossedMarkers(e,.15,.27,1,true),[]);assert.deepEqual(crossedMarkers(e,-.001,.15,1,false).map(e=>e.type),['A']);
  assert.deepEqual(crossedMarkers(e,.15,1.77,1,false).map(e=>e.type),['B']);
});
test('packed snapshot preserves flags and interpolates angles across wrap',()=>{
  const v={state:'Emote',weapon:'rifle',clipId:263,damage:3,cancelled:true,started:0xfffffff0,sequence:65535,speed:3.16,direction:3.12,aimYaw:-3.1,aimPitch:.42};
  const payload=encodeSnapshot(v);assert.equal(payload.byteLength,16);const got=decodeSnapshot(payload);
  assert.equal(got.state,v.state);assert.equal(got.clipId,v.clipId);assert.equal(got.weapon,v.weapon);assert.equal(got.cancelled,true);assert.equal(got.damage,3);assert.ok(Math.abs(got.speed-v.speed)<.03);
  assert.equal(actionAge(20,got.started),.036);assert.ok(Math.abs(interpolateSnapshots(v,{...v,direction:-3.12},.5).direction)>3.13);
  assert.equal(decodeSnapshot(new ArrayBuffer(8)),null);
});
function rig(prefix,axes=new T.Quaternion(),scale=1){const g=new T.Group();g.quaternion.copy(axes);g.scale.setScalar(scale);for(const k of coreBones){const b=new T.Bone();b.name=prefix+k;b.position.y=k==='Head'?1.65:k==='Hips'?1:.15;g.add(b);}return g;}
test('suffix mapping and rest-orientation retargeting normalize rotations and scale translation',()=>{
  const s=rig('mixamorig:'),t=rig('mott_var01:',new T.Quaternion().setFromAxisAngle(new T.Vector3(0,1,0),Math.PI/2),.01);
  assert.equal(Object.keys(boneMap(s)).length,coreBones.length);
  const q=new T.Quaternion().setFromAxisAngle(new T.Vector3(0,0,1),.28);
  const c=new T.AnimationClip('Demo',1,[new T.QuaternionKeyframeTrack('mixamorig:Head.quaternion',[0,1],[0,0,0,1,...q.toArray()]),new T.VectorKeyframeTrack('mixamorig:Hips.position',[0,1],[0,1,0,1,1.1,1])]);
  const out=retargetClip(c,captureRest(s),captureRest(t));assert.equal(out.tracks.length,2);assert.equal(out.tracks[0].name,'mott_var01:Head.quaternion');
  const q2=new T.Quaternion().fromArray(out.tracks[0].values,4);assert.ok(Math.abs(q2.length()-1)<1e-6);assert.ok(Math.abs(q2.x)>.1);
  const [x,y,z]=out.tracks[1].values.slice(3);assert.ok(Math.abs(x)<1e-6&&Math.abs(z)<1e-6&&Math.abs(y-1.1)<1e-5);
});

test('remote jitter buffer accepts sequence wrap, orders visual samples and reports action age',async()=>{
  const {RemoteVisualBuffer}=await import('../src/replication.js');
  const b=new RemoteVisualBuffer(100);const base={state:'Emote',weapon:'unarmed',clipId:263,started:1000};
  assert.ok(b.push(encodeSnapshot({...base,sequence:65535,speed:1}),1100));
  assert.ok(b.push(encodeSnapshot({...base,sequence:0,speed:3}),1200));
  assert.equal(b.push(encodeSnapshot({...base,sequence:65535,speed:5}),1250),false);
  const t=b.sample(1250);assert.equal(t.clipId,263);assert.ok(Math.abs(t.speed-2)<.03);assert.equal(t.actionTime,.15);
});
