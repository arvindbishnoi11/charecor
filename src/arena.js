import * as T from 'three';
import {ActionState,blendDirection,crossedMarkers} from './state.js';
import {boneMap} from './rig.js';
const damp=(t,k)=>1-Math.exp(-t*k), clamp=T.MathUtils.clamp;
const walk=[11,12,13,14,15,16,17,18],run=[26,27,28,29,30,31,32,33],crouched=[59,60,61,62,63,64,65,66];
const groundIds=[1,58,...walk,...run,...crouched,34,35,36,42,43,51,53,54,56,57,69,70,121,108,109,167,168,169,170,171,179,262,263];
const handMask=(clip,bones)=>{const names=new Set(Object.entries(bones).filter(([k])=>/Spine|Head|Neck|Shoulder|Arm|Hand/.test(k)).map(([,v])=>v.name));return new T.AnimationClip(`${clip.name}:upper`,clip.duration,clip.tracks.filter(t=>names.has(t.name.slice(0,t.name.lastIndexOf('.')))));};

export class Arena {
  constructor(stage,root,mixer,library,events){
    Object.assign(this,{stage,root,mixer,library,events});this.sm=new ActionState();this.velocity=new T.Vector3();this.keys=new Set();this.yaw=0;this.pitch=.16;this.facing=0;this.vertical=0;this.grounded=true;this.crouch=false;this.aim=false;this.phase=0;this.base=new Map();this.clips=new Map();this.bones=boneMap(root);this.pointer=null;this.active=false;this.health=100;this.heal=null;this.speed=0;this.score=0;this.ray=new T.Raycaster();this.center=new T.Vector2();
  }
  async prepare(){await Promise.all(groundIds.map(async id=>{const clip=await this.library.load(id);
        const airborne=[42,43,51].includes(id);
        // Arena collision/height belongs to movement, not to the clip root.
        this.clips.set(id,airborne?new T.AnimationClip(clip.name+':air',clip.duration,clip.tracks.filter(t=>t.name!==`${this.bones.Hips?.name}.position`)):clip);}));}
  enter(){this.mixer.stopAllAction();this.active=true;this.sm.cancel(true);this.health=100;this.score=0;this.crouch=false;this.stance=0;this.aim=false;this.stage.studio.visible=false;this.stage.arena.visible=true;this.stage.orbit.enabled=false;this.root.position.set(0,0,0);this.root.rotation.y=0;this.velocity.set(0,0,0);this.vertical=0;this.grounded=true;this.yaw=0;this.pitch=.20;this.facing=0;this.stage.camera.position.set(.58,1.77,-3.4);}
  leave(){this.active=false;this.keys.clear();this.cancel();this.aim=false;this.pointer=null;this.base.clear();this.mixer.stopAllAction();this.stage.studio.visible=true;this.stage.arena.visible=false;this.stage.orbit.enabled=true;this.root.position.set(0,0,0);this.root.rotation.y=0;this.stage.home();}
  look(dx,dy){this.yaw-=dx*.004;this.pitch=clamp(this.pitch+dy*.003,-.28,.68);}
  cancel(){const a=this.sm.cancel(true);this.action?.stop();this.action=null;this.fading?.stop();this.fading=null;this.events('reset');this.heal=null;return a;}
  play(state,id){
    if(!this.clips.has(id))return false;
    const a=this.sm.trigger(state,id,performance.now());if(!a)return false;
    this.fading?.stop();if(this.action){this.fading=this.action;this.fading.fadeOut(a.fade);this.fadeLeft=a.fade;}
    const full=this.clips.get(id),clip=a.layer==='upper'?(this.clips.get(`upper${id}`)??handMask(full,this.bones)):full;if(a.layer==='upper')this.clips.set(`upper${id}`,clip);
    this.action=this.mixer.clipAction(clip).reset().setEffectiveWeight(a.layer==='upper'?8:1).setLoop(T.LoopOnce,1).fadeIn(a.fade).play();this.action.clampWhenFinished=true;
    this.mark=-.001;this.clock=0;this.events('state',state);return true;
  }
  command(key){
    if(!this.active)return;
    if(key==='jump'&&this.grounded){if(this.heal)this.healCancel();this.vertical=4.15;this.grounded=false;this.airAge=0;}
    if(key==='crouch'&&this.grounded){this.crouch=!this.crouch;this.stance=this.speed<.4?.58:0;}
    if(key==='fire'&&!this.heal&&this.play('Fire',this.crouch?70:this.aim?109:108)){
      this.stage.camera.updateMatrixWorld(true);this.ray.setFromCamera(this.center,this.stage.camera);
      const hit=this.ray.intersectObjects([...this.stage.targetObjects,...this.stage.occluders],false)[0];
      if(hit?.object.userData.flash!==undefined){this.score++;hit.object.userData.flash=.38;this.events('score',this.score);}
    }
    if(key==='damage'){this.cancel();this.health=Math.max(0,this.health-25);this.play('Damage',179);}
    if(key==='heal'&&this.health<100&&!this.heal){this.cancel();this.heal={stage:0,age:0};this.play('Heal',167);}
    if(key==='cancel'){if(this.heal)this.healCancel();else this.cancel();}
    if(key==='emote')this.play('Emote',263);
  }
  healCancel(){this.cancel();this.events('medikit:show');this.play('Heal',171);}
  setLayers(dt,v){
    let ids=[];const idle=this.crouch?58:1;
    if(!this.grounded)ids=[[this.vertical>.65?42:this.vertical>-.65?43:51,1]];
    else if(this.sm.active?.state==='Emote'||this.sm.active?.state==='Damage')ids=[];
    else if(this.landing>0)ids=[[53,1]];
    else if(this.stance>0&&this.speed<.4)ids=[[this.crouch?56:57,1]];
    else if(this.speed<.12)ids=[[this.aim?(this.crouch?69:121):idle,1]];
    else {
      const local=v.clone().applyAxisAngle(T.Object3D.DEFAULT_UP,-this.facing), d=blendDirection(local.x,local.z);
      const stride=clamp(this.speed/(this.crouch?.93:1.35),0,1), fast=this.crouch?0:clamp((this.speed-1.35)/1.65,0,1);
      const fastSprint=this.sprinting?clamp((this.speed-3.1)/1.2,0,1):0;
      ids.push([idle,1-stride]);
      for(const [i,w] of d){ids.push([(this.crouch?crouched:walk)[i],w*stride*(1-fast)],[run[i],w*stride*fast*(1-fastSprint)],[i===4?35:i===5?36:34,w*stride*fast*fastSprint]);}
    }
    const targets=new Map();for(const [id,w] of ids)if(w>.001)targets.set(id,(targets.get(id)??0)+w);
    if(this.aim&&this.speed>.12&&!this.heal&&!this.action&&this.grounded){const clip=this.clips.get('upper121')??handMask(this.clips.get(121),this.bones);this.clips.set('upper121',clip);targets.set('upper121',5);}
    const nominal=this.crouch?.93:Math.max(1.3, this.speed);const period=this.crouch?1.1:this.sprinting?.68:this.speed>2?.8:1.16;
    this.phase=(this.phase+dt*(this.speed/nominal)/period)%1;
    for(const [id] of targets){if(this.base.has(id))continue;const r=this.library.byId.get(id),a=this.mixer.clipAction(this.clips.get(id)).reset().play();a.setLoop(r&&!r.loop?T.LoopOnce:T.LoopRepeat,Infinity);a.clampWhenFinished=true;this.base.set(id,{a,w:0});}
    for(const [id,entry] of this.base){
      const {a}=entry;entry.w+=( (targets.get(id)??0)-entry.w)*damp(dt, id==='upper121'?19:17);a.setEffectiveWeight(entry.w);
      if(this.library.byId.get(id)?.nominalSpeed>0){a.time=this.phase*a.getClip().duration;a.setEffectiveTimeScale(0);}
      if(entry.w<.004&&!targets.has(id)){a.stop();this.base.delete(id);}
    }
  }
  update(dt){
    if(!this.active)return;
    const down=(...keys)=>keys.some(k=>this.keys.has(k));
    const x=+down('KeyD','ArrowRight')-down('KeyA','ArrowLeft'),z=+down('KeyW','ArrowUp')-down('KeyS','ArrowDown');
    const right=new T.Vector3(-Math.cos(this.yaw),0,Math.sin(this.yaw)),forward=new T.Vector3(Math.sin(this.yaw),0,Math.cos(this.yaw));
    const move=right.multiplyScalar(x).addScaledVector(forward,z);if(move.lengthSq()>1)move.normalize();
    if(move.lengthSq()>.1&&this.sm.active?.state==='Emote')this.cancel();
    if((this.sprinting||!this.grounded)&&this.heal)this.healCancel();
    this.sprinting=down('ShiftLeft','ShiftRight')&&!this.crouch&&!this.aim&&z>0;
    const pace=this.heal?.stage===1?.65:this.crouch?.93:this.sprinting?4.45:this.aim?1.6:down('AltLeft')?1.35:3.18;
    this.velocity.lerp(move.multiplyScalar(pace),damp(dt,move.lengthSq()>.001?10:14));
    this.speed=this.velocity.length();
    const f=this.aim?this.yaw:this.speed>.18?Math.atan2(this.velocity.x,this.velocity.z):this.facing;
    this.facing+=Math.atan2(Math.sin(f-this.facing),Math.cos(f-this.facing))*damp(dt,15);this.root.rotation.y=this.facing;
    const p=this.root.position;const y=p.y;const collide=(x,z)=>this.stage.colliders.some(c=>y<c.h&&Math.abs(x-c.x)<c.w+.24&&Math.abs(z-c.z)<c.d+.24);
    const nx=clamp(p.x+this.velocity.x*dt,-12.5,12.5),nz=clamp(p.z+this.velocity.z*dt,-12.5,12.5);
    if(!collide(nx,p.z))p.x=nx; if(!collide(p.x,nz))p.z=nz;
    this.landing=Math.max(0,(this.landing||0)-dt);this.stance=Math.max(0,(this.stance||0)-dt);
    if(!this.grounded){this.vertical-=10.8*dt;p.y+=this.vertical*dt;if(p.y<=0&&this.vertical<0){p.y=0;this.grounded=true;this.vertical=0;this.landing=.46;this.events('dust');}}
    this.sm.setMovement({speed:this.speed,crouch:this.crouch,sprint:this.sprinting,grounded:this.grounded,vertical:this.vertical});
    const a=this.sm.active;
    if(a&&this.action){
      const row=this.library.byId.get(a.id);this.clock+=dt;
      for(const e of crossedMarkers(row.events,this.mark,this.clock,row.duration,false))this.events(e.type);
      this.mark=this.clock;
      if(this.clock>=row.duration){
        const next=this.heal?++this.heal.stage:0;
        this.sm.cancel(true);
        if(next>0&&next<4){this.play('Heal',[167,168,169,170][next]);}
        else{if(this.heal){this.health=100;this.events('medikit:hide');this.heal=null;}this.fading?.stop();this.fading=this.action;this.fading.fadeOut(a.fade);this.fadeLeft=a.fade;this.action=null;}
      }
    }
    if(this.fading&&(this.fadeLeft-=dt)<=0){this.fading.stop();this.fading=null;}
    this.setLayers(dt,this.velocity);this.mixer.update(dt);
    for(const panel of this.stage.targetObjects){panel.userData.flash=Math.max(0,panel.userData.flash-dt);panel.material.emissiveIntensity=.25+panel.userData.flash*14;}

    const cam=this.stage.camera;const offset=forward.clone().multiplyScalar(this.aim?-2.60:-4.20).add(new T.Vector3(Math.cos(this.yaw)*(this.aim?.85:.87),1.65+this.pitch*1.9,Math.sin(this.yaw)*-(this.aim?.85:.87)));
    const look=new T.Vector3(p.x+forward.x*(this.aim?4:.85),p.y+1.04+this.pitch*.55,p.z+forward.z*(this.aim?4:.85));
    let goal=p.clone().add(offset);
    for(let s=.14;s<=1;s+=.09){const q=look.clone().lerp(goal,s);if(this.stage.colliders.some(c=>q.y<c.h+.13&&Math.abs(q.x-c.x)<c.w+.12&&Math.abs(q.z-c.z)<c.d+.12)){goal=look.clone().lerp(goal,Math.max(.19,s-.13));break;}}
    cam.position.lerp(goal,damp(dt,14));cam.lookAt(look);
  }
}
