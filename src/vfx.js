import * as T from 'three';
const tint={ring:0xece381,spark:0xf6f4bd,dust:0xd0b7a2,'heal:pulse':0x76e5b0,pulse:0xffd782};
export class VfxPool {
  constructor(scene,max=12){
    this.scene=scene;this.enabled=true;this.quality='high';this.audio=null;
    this.ring=new T.RingGeometry(.88,1,52);this.slots=Array.from({length:max},()=>{
      const group=new T.Group(),mesh=new T.Mesh(this.ring,new T.MeshBasicMaterial({side:T.DoubleSide,transparent:true,depthWrite:false,blending:T.AdditiveBlending}));
      mesh.rotation.x=-Math.PI/2;group.add(mesh);const geo=new T.BufferGeometry();
      geo.setAttribute('position',new T.BufferAttribute(new Float32Array(48*3),3));const cloud=new T.Points(geo,new T.PointsMaterial({size:.028,transparent:true,depthWrite:false,blending:T.AdditiveBlending}));
      cloud.frustumCulled=false;group.add(cloud);group.visible=false;scene.add(group);return {group,mesh,cloud,age:2,life:1,seed:0};
    });
  }
  spawn(type,at){
    if(!this.enabled||!(type in tint))return;
    const limit={low:3,medium:7,high:this.slots.length}[this.quality]??7;
    const s=this.slots.slice(0,limit).find(s=>!s.group.visible);if(!s)return;
    s.age=0;s.life=type==='pulse'?.22:type==='dust'?.45:.83;s.seed=(this.seed=(this.seed??0)+1)*2.39;s.type=type;
    s.count={low:10,medium:24,high:48}[this.quality]??24;s.cloud.geometry.setDrawRange(0,s.count);s.group.position.copy(at);s.group.visible=true;
    s.mesh.visible=['ring','heal:pulse','dust'].includes(type);s.mesh.material.color.setHex(tint[type]);s.cloud.material.color.setHex(tint[type]);s.mesh.scale.setScalar(.1);s.cloud.material.opacity=0;
    this.audio?.(type,at);
  }
  update(dt){
    for(const s of this.slots){if(!s.group.visible)continue;s.age+=dt;const t=s.age/s.life;if(t>=1||!this.enabled){s.group.visible=false;continue;}
      const grow=1-(1-t)**2, air=s.type!=='dust';s.mesh.scale.setScalar(.12+grow*(air?.96:.54));s.mesh.material.opacity=.65*(1-t)**2;s.cloud.material.opacity=.83*(1-t);
      const p=s.cloud.geometry.attributes.position;
      for(let i=0;i<s.count;i++){const a=i*2.39996+s.seed,toss=(i*17%29)/29, radius=grow*(.17+toss*(air?.82:.46));p.setXYZ(i,Math.cos(a)*radius,Math.max(.01,grow*(.04+toss*(air?.86:.16))-t*t*.31),Math.sin(a)*radius)}
      p.needsUpdate=true;
    }
  }
  clear(){for(const s of this.slots)s.group.visible=false;}
  dispose(){this.clear();this.ring.dispose();for(const s of this.slots){s.group.removeFromParent();s.mesh.material.dispose();s.cloud.geometry.dispose();s.cloud.material.dispose();}}
}
