import * as T from 'three';
const aliases={Hips:['hips','pelvis','bip01pelvis'],Spine:['spine','spine01','spine1'],Spine1:['spine1','spine02','chest'],Spine2:['spine2','spine03','upperchest'],Neck:['neck','neck01'],Head:['head']};
const segments={Shoulder:['shoulder','clavicle','collar'],Arm:['arm','upperarm'],ForeArm:['forearm','lowerarm'],Hand:['hand','wrist'],UpLeg:['upleg','thigh'],Leg:['leg','calf','shin','lowerleg'],Foot:['foot','ankle'],ToeBase:['toebase','toe','ball']};
const key=n=>n.toLowerCase().replace(/[^a-z0-9]/g,'');
const leaf=n=>key(n.split(':').pop().replace(/^(mixamorig\d*|mott_var01|armature)[_:]?/i,''));
for(const [side,letter] of [['Left','l'],['Right','r']]){
  for(const [canonical,variants] of Object.entries(segments)) aliases[side+canonical]=variants.flatMap(v=>[side.toLowerCase()+v,v+letter,letter+v]);
  for(const finger of ['Thumb','Index','Middle','Ring','Pinky']) for(let i=1;i<=4;i++){
    const f=finger.toLowerCase(); aliases[side+'Hand'+finger+i]=[side.toLowerCase()+'hand'+f+i,`${f}0${i}${letter}`,`${f}${i}${letter}`,`${letter}${f}${i}`];
  }
}
export function boneMap(root,override={}){
  const all=[]; root.traverse(b=>{if(b.isBone)all.push(b)}); const used=new Set(),map={};
  for(const [name,v] of Object.entries(aliases)){
    const b=name in override?all.find(b=>b.name===override[name]):all.find(b=>leaf(b.name)===name.toLowerCase()&&!used.has(b)) || v.map(a=>all.find(b=>leaf(b.name)===a&&!used.has(b))).find(Boolean);
    if(b){map[name]=b;used.add(b)}
  }
  return map;
}
export const coreBones=['Hips','Spine','Head','LeftArm','RightArm','LeftForeArm','RightForeArm','LeftHand','RightHand','LeftUpLeg','RightUpLeg','LeftLeg','RightLeg','LeftFoot','RightFoot'];
export function captureRest(root,overrides){
  root.updateMatrixWorld(true); const bones=boneMap(root,overrides),rest={};
  for(const [name,b] of Object.entries(bones)) rest[name]={name:b.name,position:b.position.clone(),q:b.quaternion.clone(),parentQ:b.parent.getWorldQuaternion(new T.Quaternion()),parentScale:b.parent.getWorldScale(new T.Vector3()).x,world:b.getWorldPosition(new T.Vector3())};
  return rest;
}
export function retargetClip(clip,source,target){
  const missing=coreBones.filter(k=>!source[k]||!target[k]); if(missing.length)throw new Error(`Missing canonical bones: ${missing.join(', ')}`);
  const lookup=new Map(Object.entries(source).map(([k,v])=>[v.name,k]));
  const height=r=>(r.Head.world.distanceTo(r.LeftFoot.world)+r.Head.world.distanceTo(r.RightFoot.world))*.5;
  const ratio=height(target)/height(source);
  const tracks=[];
  for(const t of clip.tracks){
    const dot=t.name.lastIndexOf('.'); const k=lookup.get(t.name.slice(0,dot));const a=source[k],b=target[k];if(!a||!b)continue;
    const axis=b.parentQ.clone().invert().multiply(a.parentQ),inv=axis.clone().invert();
    const suffix=t.name.slice(dot);
    if(suffix==='.quaternion'){
      const values=[]; const q=new T.Quaternion();const restInv=a.q.clone().invert();let prev=null;
      for(let i=0;i<t.values.length;i+=4){q.fromArray(t.values,i).multiply(restInv).premultiply(axis).multiply(inv).multiply(b.q).normalize();if(prev&&q.dot(prev)<0)q.set(-q.x,-q.y,-q.z,-q.w);values.push(...q.toArray());prev=q.clone()}
      tracks.push(new T.QuaternionKeyframeTrack(b.name+suffix,t.times,values));
    }else if(k==='Hips'&&suffix==='.position'){
      const v=new T.Vector3(),values=[];let horizontalOrigin=null;
      for(let i=0;i<t.values.length;i+=3){
        v.fromArray(t.values,i).sub(a.position).multiplyScalar(a.parentScale).applyQuaternion(a.parentQ);
        horizontalOrigin??=new T.Vector3(v.x,0,v.z);v.sub(horizontalOrigin);v.x=0;v.z=0;
        v.multiplyScalar(ratio/b.parentScale).applyQuaternion(b.parentQ.clone().invert()).add(b.position);values.push(...v.toArray());
      }
      tracks.push(new T.VectorKeyframeTrack(b.name+suffix,t.times,values));
    }
  }
  if(!tracks.length)throw new Error('No compatible animation tracks');
  return new T.AnimationClip(clip.name,clip.duration,tracks);
}
const slots={RightHandSocket:'RightHand',LeftHandSocket:'LeftHand',BackWeaponSocket:'Spine2',SecondaryWeaponSocket:'Hips',HipSocket:'Hips',HelmetSocket:'Head',BackpackSocket:'Spine2',MedikitSocket:'LeftHand',ThrowableSocket:'RightHand',EmotePropSocket:'RightHand'};
export function attachSockets(root){
  const bones=boneMap(root),out={};root.updateMatrixWorld(true);
  for(const [slot,bone] of Object.entries(slots)){
    const b=bones[bone];if(!b)continue;const g=new T.Group();g.name=slot;
    g.scale.setScalar(1/b.getWorldScale(new T.Vector3()).x);
    g.quaternion.copy(b.getWorldQuaternion(new T.Quaternion()).invert());
    b.add(g);out[slot]=g;
  }
  return out;
}
