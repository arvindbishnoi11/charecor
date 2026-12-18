import * as T from 'three';
const box=new T.BoxGeometry();
const mat=(color)=>new T.MeshStandardMaterial({color,roughness:.48,metalness:.24});
const black=mat(0x1e2228),accent=mat(0xd8d581),ice=mat(0xc7f9db),green=mat(0x2d9270);
function part(g,material,x,y,z,sx,sy,sz){const o=new T.Mesh(box,material);o.position.set(x,y,z);o.scale.set(sx,sy,sz);g.add(o);return o;}
export function addProps(sockets,configs,bones){
  const up=new T.Vector3(0,1,0),dir=new T.Vector3(),m=new T.Matrix4(),fwd=new T.Vector3(),right=new T.Vector3(),vertical=new T.Vector3();
  const goal=new T.Vector3(),anchor=new T.Vector3(),elbow=new T.Vector3(),wrist=new T.Vector3(),axis=new T.Vector3(),pole=new T.Vector3();
  const current=new T.Quaternion(),target=new T.Quaternion(),par=new T.Quaternion(),guide=new T.Quaternion();
  const tmp=new T.Vector3(),tmp2=new T.Vector3();let selected=null;
  const setWorld=(b,q)=>b.quaternion.copy(b.parent.getWorldQuaternion(par).invert().multiply(q)).normalize();
  function alignBone(b,child,desired){
    b.getWorldPosition(tmp);child.getWorldPosition(tmp2);tmp2.sub(tmp).normalize();tmp.subVectors(desired,tmp).normalize();
    b.getWorldQuaternion(current);target.setFromUnitVectors(tmp2,tmp).multiply(current);setWorld(b,target);b.updateWorldMatrix(false,true);
  }
  function gripAssist(root,amount){
    if(!held.length||!selected)return;
    for(const g of held)if(amount<=0){g.quaternion.identity();}
    if(amount<=0)return;
    const g=held[0];g.getWorldPosition(anchor);
    fwd.set(0,0,1).applyQuaternion(root.getWorldQuaternion(guide));
    const left=bones.LeftHand;const two=selected.length>.39&&!selected.offhand&&left;
    dir.copy(fwd);
    if(two){left.getWorldPosition(goal);goal.sub(anchor);if(goal.lengthSq()>.005)dir.lerp(goal.normalize(),.44);}
    dir.y=Math.max(-.48,Math.min(.48,dir.y));dir.normalize();right.crossVectors(up,dir).normalize();vertical.crossVectors(dir,right).normalize();m.makeBasis(right,vertical,dir);
    target.setFromRotationMatrix(m);par.copy(g.parent.getWorldQuaternion(guide)).invert();g.quaternion.identity().slerp(par.multiply(target),amount);g.updateWorldMatrix(false,true);
    if(!two||amount<.5)return;
    const upper=bones.LeftArm,lower=bones.LeftForeArm;if(!upper||!lower)return;
    upper.getWorldPosition(anchor);lower.getWorldPosition(elbow);left.getWorldPosition(wrist);
    // Local grip hint is a visual affordance; keep enough of the authored bend to avoid snapping.
    goal.set(0,selected.height*.4,Math.min(.25,selected.length*.37));g.localToWorld(goal);goal.lerp(wrist,.36);
    const a=anchor.distanceTo(elbow),b=elbow.distanceTo(wrist);
    axis.subVectors(goal,anchor);const d=Math.min(Math.max(.035,Math.abs(a-b)+.015,axis.length()), a+b-.02);axis.normalize();
    pole.subVectors(elbow,anchor).addScaledVector(axis,-pole.dot(axis));if(pole.lengthSq()<.00001)return;pole.normalize();
    const reach=(a*a+d*d-b*b)/(2*d);
    goal.copy(anchor).addScaledVector(axis,d);elbow.copy(anchor).addScaledVector(axis,reach).addScaledVector(pole,Math.sqrt(Math.max(.00001,a*a-reach*reach)));
    left.getWorldQuaternion(guide);alignBone(upper,lower,elbow);alignBone(lower,left,goal);setWorld(left,guide);
  }
  const held=[];const grab=new T.Group();sockets.MedikitSocket?.add(grab);
  part(grab,green,0,-.06,.08,.16,.08,.22);part(grab,ice,0,-.017,.08,.034,.006,.094);part(grab,ice,0,-.016,.08,.092,.006,.03);grab.visible=false;
  const select=(name)=>{
    for(const o of held.splice(0)){o.userData.material.dispose();o.removeFromParent();}
    const c=selected=configs[name];if(!c)return;
    for(const slot of [c.socket,c.offhand].filter(Boolean)){
      if(!sockets[slot])continue;
      const m=mat(c.color),g=new T.Group();held.push(g);g.userData.material=m;const l=c.length,h=c.height;
      part(g,m,0,h*.8,l*.20,.056,h,l*.62);part(g,black,0,h*.81,l*.50,.034,h*.46,l*.35);
      part(g,black,0,.003,0,.049,h*1.35,.057).rotation.x=-.26;
      if(l>.4){part(g,m,0,h*.8,-l*.25,.052,h*.8,l*.38);part(g,black,0,h*.98,-l*.43,.059,h*.96,.026);part(g,black,0,-h*.11,l*.22,.045,h*1.1,.074);}
      part(g,accent,0,h*1.34,l*.23,.05,.009,l*.09);g.position.set(...c.grip);sockets[slot].add(g);
    }
  };
  return {select,held,gripAssist,medikit:flag=>{grab.visible=flag;},dispose:()=>{select('unarmed');grab.removeFromParent();}};
}
