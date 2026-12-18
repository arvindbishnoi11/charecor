import * as T from 'three';
import {OrbitControls} from 'three/addons/controls/OrbitControls.js';
const themes={hangar:{floor:0x171a20,grid:0x9298a4,ambient:0xa3b9d7,key:0xfff3d4,rim:0xbcccfa,fog:0x151820},day:{floor:0x35404b,grid:0xaac3d7,ambient:0xc4e4ff,key:0xffefd6,rim:0xc6edff,fog:0x344250},void:{floor:0x13121c,grid:0x9185b4,ambient:0xa293c5,key:0xffdec9,rim:0xb49cff,fog:0x13101b}};
const box=new T.BoxGeometry(1,1,1);
function block(g,x,y,z,w,h,d,color){const m=new T.Mesh(box,new T.MeshStandardMaterial({color,roughness:.8}));m.position.set(x,y,z);m.scale.set(w,h,d);m.castShadow=m.receiveShadow=true;g.add(m);return m;}
function ring(r,w,color,alpha){const m=new T.Mesh(new T.RingGeometry(r-w,r,112),new T.MeshBasicMaterial({color,transparent:true,opacity:alpha,side:T.DoubleSide,depthWrite:false}));m.rotation.x=-Math.PI/2;m.position.y=.014;return m;}
export function makeStage(canvas){
  const renderer=new T.WebGLRenderer({canvas,antialias:true,alpha:true,powerPreference:'high-performance'});
  renderer.setClearColor(0,0);renderer.outputColorSpace=T.SRGBColorSpace;renderer.toneMapping=T.ACESFilmicToneMapping;renderer.toneMappingExposure=1.33;
  renderer.shadowMap.type=T.PCFShadowMap;
  const scene=new T.Scene(),camera=new T.PerspectiveCamera(37,1,.025,90);
  scene.fog=new T.FogExp2(themes.hangar.fog,.036);
  const hemi=new T.HemisphereLight(0xa3b9d7,0x46454d,1.73);scene.add(hemi);
  const key=new T.DirectionalLight(0xfff3d4,3.05);key.position.set(-3.4,5.8,4.4);key.castShadow=true;key.shadow.mapSize.set(1024,1024);
  Object.assign(key.shadow.camera,{left:-6,right:6,top:6,bottom:-6,near:.1,far:24});key.shadow.bias=-.00023;key.shadow.normalBias=.019;scene.add(key,key.target);
  const rim=new T.DirectionalLight(0xbcccfa,2.35);rim.position.set(4,3,-5);scene.add(rim);
  const studio=new T.Group(),arena=new T.Group();scene.add(studio,arena);arena.visible=false;
  const floor=new T.Mesh(new T.CircleGeometry(29,72),new T.MeshStandardMaterial({color:themes.hangar.floor,transparent:true,opacity:.83,roughness:.76}));
  floor.rotation.x=-Math.PI/2;floor.position.y=-.008;floor.receiveShadow=true;studio.add(floor);
  const pad=new T.Mesh(new T.CylinderGeometry(1.52,1.58,.08,112),new T.MeshStandardMaterial({color:0x282b32,roughness:.56,metalness:.27}));pad.position.y=-.044;pad.receiveShadow=true;studio.add(pad);
  const grid=new T.GridHelper(52,104,0x5e6573,0x5e6573);grid.name="grid";grid.material.transparent=true;grid.material.opacity=.22;grid.position.y=-.005;studio.add(grid);
  studio.add(ring(1.54,.011,0xa0a6b2,.60),ring(1.66,.006,0x9298a4,.36),ring(.93,.005,0x9197a5,.24));
  for(let i=0;i<64;i++){const a=i/64*Math.PI*2;const tick=new T.Mesh(new T.PlaneGeometry(i%8===0?.017:.007,i%8===0?.1:.038),new T.MeshBasicMaterial({color:i%16===0?0xe6e890:0x808795,transparent:true,opacity:i%8===0?.76:.35}));tick.rotation.set(-Math.PI/2,0,-a);tick.position.set(Math.sin(a)*1.74,.014,Math.cos(a)*1.74);studio.add(tick);}
  const ground=block(arena,0,-.11,0,27,.2,27,0x232932);
  const ag=new T.GridHelper(26,52,0x7b847b,0x424b54);ag.position.y=.004;arena.add(ag);
  // Original range dressing: wall segments, structural ribs and lane markers.
  const hazard=0xb6b274, concrete=0x343e4b;
  for(let i=-10;i<=10;i+=4){
    block(arena,i,.96,-12.54,.17,1.92,.23,0x66727d);
    block(arena,i,.96,12.54,.17,1.92,.23,0x66727d);
  }
  for(const [x,z] of [[-10.9,10.7],[10.9,10.7],[-11,-10.6],[11,-10.6]]){
    block(arena,x,2,z,1.15,4,1.05,concrete);
    block(arena,x,3.42,z,1.19,.12,1.09,hazard);
    block(arena,x,4.07,z,1.38,.2,1.25,0x586677);
  }
  for(let k=-10;k<=10;k+=2){
    for(const x of [-2.25,2.25]){
      const stripe=new T.Mesh(new T.PlaneGeometry(.036,.9),new T.MeshBasicMaterial({color:hazard,transparent:true,opacity:.55}));
      stripe.rotation.x=-Math.PI/2;stripe.position.set(x,.012,k);arena.add(stripe);
    }
  }
  const spawn=ring(1.22,.022,0xdce79a,.45);spawn.position.set(0,.018,0);arena.add(spawn);
  const targetObjects=[];
  const disk=new T.CircleGeometry(.26,40),outer=new T.RingGeometry(.31,.37,40);
  for(const [x,z] of [[-1.2,8.1],[3.2,8.8],[-5.1,9.4],[8,-2.4],[-1.7,-5.8]]){
    const stand=block(arena,x,.7,z,.12,1.4,.14,0x64717e);
    const plate=new T.Mesh(disk,new T.MeshStandardMaterial({color:0x6c726b,emissive:0x554923,emissiveIntensity:.25,side:T.DoubleSide}));
    plate.position.set(x,1.36,z);arena.add(plate);plate.userData.flash=0;targetObjects.push(plate);
    const edge=new T.Mesh(outer,new T.MeshBasicMaterial({color:0xe1dc91,side:T.DoubleSide}));edge.position.copy(plate.position);edge.position.z-=.003;arena.add(edge);
  }
  const colliders=[],occluders=[];
  for(const [x,z,w,h,d] of [[0,12.9,25,1.7,.4],[0,-12.9,25,1.7,.4],[-12.9,0,.4,1.7,25],[12.9,0,.4,1.7,25],[-4,2,2.6,1.25,1.4],[4.2,-3,2,1.85,1.4],[0,5,1.7,1.12,1],[-6,-5,3,1.15,2],[5,5,2,1.45,1.9],[0,-7,4,1,1.1]]){
    occluders.push(block(arena,x,h/2,z,w,h,d,0x47535f));block(arena,x,h-.045,z,w+.02,.035,d+.02,0x9b9f73);
    colliders.push({x,z,w:w/2,d:d/2,h});
  }
  const orbit=new OrbitControls(camera,canvas);orbit.enableDamping=true;orbit.dampingFactor=.082;orbit.minDistance=1.6;orbit.maxDistance=8;orbit.maxPolarAngle=Math.PI*.49;orbit.minPolarAngle=.24;orbit.enablePan=true;
  const home=()=>{orbit.target.set(0,.94,0);camera.position.set(1.57,1.48,3.62);orbit.update();};home();
  const resize=()=>{const w=canvas.clientWidth,h=canvas.clientHeight;if(!w||!h)return;renderer.setSize(w,h,false);camera.aspect=w/h;camera.updateProjectionMatrix();};
  const observer=new ResizeObserver(resize);observer.observe(canvas);resize();
  return {renderer,scene,camera,orbit,studio,arena,colliders,occluders,targetObjects,key,rim,home,resize,
    quality(t){renderer.setPixelRatio(Math.min(devicePixelRatio||1,{low:1,medium:1.35,high:1.8}[t]));renderer.shadowMap.enabled=t!=='low';resize();},
    theme(t){const p=themes[t];scene.fog.color.setHex(p.fog);floor.material.color.setHex(p.floor);hemi.color.setHex(p.ambient);key.color.setHex(p.key);rim.color.setHex(p.rim);grid.material.color.setHex(p.grid);},
    dispose(){observer.disconnect();orbit.dispose();scene.traverse(o=>{if(o.geometry!==box)o.geometry?.dispose();o.material?.dispose?.();});renderer.dispose();}
  };
}
