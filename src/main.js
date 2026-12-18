import '@fontsource-variable/inter';
import '@fontsource-variable/space-grotesk';
import './style.css';
import * as T from 'three';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import {icon,iconsIn} from './icons.js';
import {ClipLibrary,assets} from './clips.js';
import {attachSockets,boneMap} from './rig.js';
import {makeStage} from './stage.js';
import {VfxPool} from './vfx.js';
import {addProps} from './props.js';
import {Arena} from './arena.js';
import {crossedMarkers} from './state.js';
const $=id=>document.getElementById(id);
const label=r=>r?.name?.replaceAll('_',' ')??'Premium slot — brief pending';
const num=n=>String(n).padStart(3,'0');
const timecode=t=>`${String(Math.floor(t/60)).padStart(2,'0')}:${(t%60).toFixed(2).padStart(5,'0')}`;
const json=async(name)=>{const r=await fetch(assets(name));if(!r.ok)throw new Error(`${name}: HTTP ${r.status}`);return r.json();};
const alert=(text)=>{$('view-alert').textContent=text;$('view-alert').hidden=!text;};
const arenaHud=state=>{$('arena-state').innerHTML=`<i></i> ${state.toUpperCase()}`;};
iconsIn(document);
let rows=[], library,stage,root,skeleton,mixer,pool,props,sockets,arena,row,action,loaded=false,arenaMode=false,busy=false;
let selected=1,token=0,elapsed=0,mark=-.001,playing=!matchMedia('(prefers-reduced-motion: reduce)').matches,loop=true,speed=1;
const pos=new T.Vector3();
let weapon='unarmed', lastPreview=1;
const aimClip=id=>[10,69,70,83,95,108,109,117,120,121,122,123,124,125,126].includes(id);
const previewWeapon=()=>!arenaMode&&weapon==='unarmed'&&aimClip(row?.id)&&row.id!==10?([95,117].includes(row.id)?'pistol':'rifle'):weapon;
function onMarker(type,detail){
  if(!root)return;
  if(type==='score'){$('arena-message').textContent=`Target hit · Score ${detail}`;return;}
  if(type==='state'){arenaHud(detail);$('arena-message').textContent=detail==='Heal'?'Healing · Q to cancel':detail==='Damage'?'Damage simulated · H to heal':detail==='Emote'?'Move or press Q to cancel':`WASD to move · Drag to look · Score ${arena?.score??0}`;return;}
  if(type==='reset'){pool.clear();props.medikit(false);props.select(previewWeapon());return;}
  if(type==='medikit:show'){props.select('unarmed');props.medikit(true);}
  if(type==='medikit:hide'){props.medikit(false);props.select(weapon);}
  if(type==='prop:show'&&weapon==='unarmed')props.select('rifle');
  if(type==='prop:hide')props.select(weapon);
  if(type==='heal:start'||type==='heal:finish')type='heal:pulse';
  if(type==='pulse')sockets.RightHandSocket?.getWorldPosition(pos);else root.getWorldPosition(pos);
  if(type==='pulse')pos.z+=.22;
  pool.spawn(type,pos);
}
function list(){
  const q=$('search').value.trim().toLowerCase().replaceAll('_',' '),cat=$('category').value;
  const matching=rows.filter(r=>(!cat||r.category===cat)&&(!q||`${num(r.id)} ${label(r)} ${r.category}`.toLowerCase().includes(q)));
  const frag=document.createDocumentFragment();
  for(const r of matching){
    const row=document.createElement('button');row.className=`clip-row ${r.id===selected?'selected ':''}${r.pack?'':r.name?'missing':'blocked'}`;row.dataset.clip=r.id;row.setAttribute('aria-pressed',r.id===selected);row.title=`${num(r.id)} · ${label(r)} · ${r.pack?'Baked draft':r.name?'Missing':'Blocked'}`;
    row.innerHTML=`<span class="id">${num(r.id)}</span><span class="row-name"></span><i class="row-status" aria-hidden="true"></i>`;row.children[1].textContent=label(r);frag.append(row);
  }
  if(!matching.length){const p=document.createElement('p');p.className='empty';p.textContent='No matching entries. Try another search or category.';frag.append(p);}
  $('clip-list').replaceChildren(frag);$('result-count').textContent=`${matching.length} ${matching.length===1?'ENTRY':'ENTRIES'}`;
}
function showSelection(){
  for(const r of $('clip-list').querySelectorAll('button[data-clip]')){const active=+r.dataset.clip===selected;r.classList.toggle('selected',active);r.setAttribute('aria-pressed',active);}
  $('clip-caption').textContent=`CLIP ${num(selected)} / 300`;
  $('clip-title').textContent=label(row);$('clip-state').innerHTML=`<i></i> ${row.pack?'BAKED DRAFT':row.name?'MISSING CLIP':'BLOCKED'}`;
  $('clip-state').classList.toggle('unavailable',!row.pack);
  for(const id of ['play','restart','loop','scrub','speed'])$(id).disabled=!row.pack;
}
function showPlayback(){
  $('play').setAttribute('aria-label',playing?'Pause':'Play');$('play').title=playing?'Pause':'Play';$('play').innerHTML=icon(playing?'pause':'play');
  $('loop').setAttribute('aria-pressed',loop);$('loop').classList.toggle('active',loop);
}
function timeline(){
  const end=action?row.duration:0;
  $('scrub').value=end?elapsed/end:0;$('scrub').style.background=`linear-gradient(90deg,var(--lime) ${end?elapsed/end*100:0}%,#343740 0)`;
  $('time-now').textContent=timecode(elapsed);$('time-end').textContent=timecode(end);
  $('scrub').setAttribute('aria-valuetext',`${elapsed.toFixed(2)} seconds`);
}
function seek(t,reconstruct=true){
  if(!action)return;
  elapsed=T.MathUtils.clamp(t,0,row.duration);mark=elapsed;
  action.enabled=true;action.paused=true;action.time=elapsed;mixer.update(0);
  if(reconstruct){
    onMarker('reset');
    if([168,169,170,171].includes(row.id))onMarker('medikit:show');
    for(const e of row.events)if(e.time<=elapsed&&/:(show|hide)$/.test(e.type))onMarker(e.type);
  }
  timeline();
}
async function openClip(id){
  if(arenaMode)await workspace(false,false);
  if(!library||!loaded)return false;
  const current=++token;
  selected=id;lastPreview=id;row=library.byId.get(id);mixer.stopAllAction();action=null;onMarker('reset');elapsed=0;mark=-.001;showSelection();timeline();
  if(!row.pack){alert(row.name?'No animation has been authored for this entry.':'Premium emote brief has not been supplied.');return false;}
  alert('Loading animation…');
  try{
    const clip=await library.load(id);if(current!==token)return false;
    action=mixer.clipAction(clip).reset().setLoop(T.LoopOnce,1).play();action.clampWhenFinished=true;
    loop=row.loop;showPlayback();seek(0);alert('');return true;
  }catch(e){if(current===token)alert(`Animation could not load: ${e.message}`);return false;}
}
async function workspace(next,reopen=true){
  if(!loaded||busy||arenaMode===next)return false;
  if(next){busy=true;alert('Loading the test range…');try{await arena.prepare();}catch(e){alert(`Arena animation load failed: ${e.message}`);return false;}finally{busy=false;}
    ++token;action=null;onMarker('reset');arena.enter();canvas.focus({preventScroll:true});if(weapon==='unarmed')$('weapon').value=weapon='rifle';props.select(weapon);
  }else{arena.leave();if(document.pointerLockElement===stage.renderer.domElement)document.exitPointerLock();}
  arenaMode=next;$('viewport').classList.toggle('is-arena',next);$('arena-hud').hidden=!next;$('touch').hidden=!next;
  $('transport').hidden=next;$('arena-controls').hidden=!next;$('workspace-title').innerHTML=next?'Test arena<span>.</span>':'Animation studio<span>.</span>';
  $('section-tag').textContent=next?'02 / FIELD SIMULATION':'01 / MOTION WORKBENCH';$('view-mode').textContent=next?'THIRD PERSON':'PERSPECTIVE';
  for(const [id,m] of [['studioTab',!next],['arenaTab',next]]){$(id).classList.toggle('active',m);$(id).setAttribute('aria-pressed',m);}
  alert('');if(!next&&reopen)await openClip(lastPreview);return true;
}
function togglePlay(){if(!action||arenaMode)return;if(elapsed>=row.duration&&!playing)seek(0);playing=!playing;showPlayback();}
function frame(now){
  if(!stage)return;
  const real=(now-(frame.last??now))/1000;const dt=Math.min(.16,Math.max(0,real));frame.last=now;
  requestAnimationFrame(frame);
  if(document.hidden||frame.hold)return;
  if(loaded&&arenaMode){
    for(let rest=dt;rest>1e-5;){const step=Math.min(rest,1/45);arena.update(step);rest-=step;}$('health').textContent=arena.health;$('health-bar').value=arena.health;
    const state=arena.sm.active?.state??(arena.aim?'Aim':arena.sm.mode);
    if(frame.arenaState!==state){frame.arenaState=state;arenaHud(state);}
  }else{
    stage.orbit.update();
    if(action&&playing){
      const next=elapsed+dt*speed;for(const e of crossedMarkers(row.events,mark,next,row.duration,loop))onMarker(e.type);
      if(loop){elapsed=next%row.duration;}else{elapsed=Math.min(row.duration,next);if(elapsed>=row.duration){playing=false;showPlayback();}}
      mark=elapsed;action.time=elapsed;mixer.update(0);timeline();
    }
  }
  if(loaded)props.gripAssist(root,arenaMode?(arena.aim||arena.sm.active?.state==='Fire'?1:0):(action&&aimClip(row.id)?row.id===10?.55:1:0));
  pool.update(dt);stage.renderer.render(stage.scene,stage.camera);
  frame.samples??=[]; if(real>0&&real<.5)frame.samples.push(real);if(frame.samples.length>=30){const sum=frame.samples.reduce((a,b)=>a+b,0);$('fps').textContent=(frame.samples.length/sum).toFixed(0);frame.samples=[];}
}
function zoom(factor){if(!stage||arenaMode)return;stage.camera.position.sub(stage.orbit.target).multiplyScalar(factor).add(stage.orbit.target);stage.orbit.update();}
$('search').addEventListener('input',list);$('category').addEventListener('change',list);
$('clip-list').addEventListener('click',e=>{const b=e.target.closest('[data-clip]');if(b){playing=true;void openClip(+b.dataset.clip);}});
$('studioTab').onclick=()=>void workspace(false);$('arenaTab').onclick=()=>void workspace(true);
$('play').onclick=togglePlay;$('restart').onclick=()=>seek(0);$('loop').onclick=()=>{loop=!loop;showPlayback();};
$('speed').onchange=e=>speed=+e.target.value;$('scrub').oninput=e=>{if(action){playing=false;showPlayback();seek(+e.target.value*row.duration);}};
$('zoom-in').onclick=()=>zoom(.84);$('zoom-out').onclick=()=>zoom(1.19);$('reset-view').onclick=()=>stage?.home();
$('fullscreen').onclick=async()=>{try{if(document.fullscreenElement)await document.exitFullscreen();else if($('viewport').requestFullscreen)await $('viewport').requestFullscreen();else alert('Fullscreen is not supported by this browser.');}catch{alert('Fullscreen was denied by this browser.');}};
document.addEventListener('fullscreenchange',()=>{$('fullscreen').innerHTML=icon(document.fullscreenElement?'minimize':'maximize');});
$('weapon').onchange=e=>{weapon=e.target.value;props?.select(weapon);};
$('skeleton').onchange=e=>{if(skeleton)skeleton.visible=e.target.checked;};$('vfx').onchange=e=>{if(pool){pool.enabled=e.target.checked;if(!pool.enabled)pool.clear();}};
$('theme').onchange=e=>{$('viewport').dataset.theme=e.target.value;stage?.theme(e.target.value);if(stage)stage.key.intensity=3.05*(+$('light').value)/100;};
$('grid').onchange=e=>{const grid=stage?.studio.getObjectByName('grid');if(grid)grid.visible=e.target.checked;};
$('light').oninput=e=>{$('light-label').textContent=`${e.target.value}%`;if(stage)stage.key.intensity=3.05*e.target.value/100;};
function quality(name){if(stage){stage.quality(name);pool.quality=name;}for(const b of document.querySelectorAll('[data-quality]')){b.classList.toggle('active',b.dataset.quality===name);b.setAttribute('aria-pressed',b.dataset.quality===name);}}
for(const b of document.querySelectorAll('[data-quality]'))b.onclick=()=>quality(b.dataset.quality);
$('emote').onclick=()=>$('wheel').showModal();$('close-wheel').onclick=()=>$('wheel').close();
for(const b of document.querySelectorAll('[data-emote]'))b.onclick=()=>{if(!loaded)return;$('wheel').close();if(arenaMode&&(b.dataset.emote==='262'||b.dataset.emote==='263')){arena.play('Emote',+b.dataset.emote);return;}playing=true;void openClip(+b.dataset.emote);};
const commandKeys={Space:'jump',KeyC:'crouch',KeyH:'heal',KeyJ:'damage',KeyE:'emote',KeyQ:'cancel'};
document.addEventListener('keydown',e=>{
  if(e.target.matches('input,select,textarea')||$('wheel').open)return;
  if(e.code==='Slash'&&!arenaMode){e.preventDefault();$('search').focus();return;}
  if(arenaMode){if(['Space','ArrowUp','ArrowDown','ArrowLeft','ArrowRight'].includes(e.code))e.preventDefault();arena.keys.add(e.code);if(!e.repeat&&commandKeys[e.code])arena.command(commandKeys[e.code]);}
  else if(e.code==='Space'&&!e.target.closest('button')){e.preventDefault();togglePlay();}
});
document.addEventListener('keyup',e=>arena?.keys.delete(e.code));window.addEventListener('blur',()=>{if(arena){arena.keys.clear();arena.aim=false;arena.pointer=null;}});
const canvas=$('view');canvas.addEventListener('contextmenu',e=>{if(arenaMode)e.preventDefault();});
canvas.addEventListener('pointerdown',e=>{if(!arenaMode)return;canvas.setPointerCapture(e.pointerId);arena.pointer={id:e.pointerId,x:e.clientX,y:e.clientY};if(e.button===2)arena.aim=true;if(e.button===0&&e.pointerType==='mouse')arena.command('fire');});
canvas.addEventListener('pointermove',e=>{if(!arenaMode||arena.pointer?.id!==e.pointerId)return;arena.look(e.clientX-arena.pointer.x,e.clientY-arena.pointer.y);arena.pointer={id:e.pointerId,x:e.clientX,y:e.clientY};});
for(const type of ['pointerup','pointercancel','lostpointercapture'])canvas.addEventListener(type,()=>{if(arena){arena.pointer=null;arena.aim=false;}});
for(const b of document.querySelectorAll('.touch button')){
  b.addEventListener('pointerdown',e=>{b.setPointerCapture(e.pointerId);if(b.dataset.key)arena?.keys.add(b.dataset.key);else arena?.command(b.dataset.action);});
  for(const type of ['pointerup','pointercancel','lostpointercapture'])b.addEventListener(type,()=>arena?.keys.delete(b.dataset.key));
}
async function boot(){
  try{
    stage=makeStage(canvas);pool=new VfxPool(stage.scene);quality(matchMedia('(pointer: coarse)').matches?'low':'medium');requestAnimationFrame(frame);
    const loader=new GLTFLoader();const [manifest,configs,gltf]=await Promise.all([json('manifest.json'),json('attachments.json'),loader.loadAsync(assets('army3-web.glb'))]);
    rows=manifest;library=new ClipLibrary(rows,loader);root=gltf.scene;root.name='Army 03';root.traverse(o=>{if(o.isMesh){o.castShadow=true;o.receiveShadow=true;if(o.isSkinnedMesh){o.computeBoundingSphere();o.boundingSphere.radius*=1.45;}}});stage.scene.add(root);
    mixer=new T.AnimationMixer(root);sockets=attachSockets(root);props=addProps(sockets,configs,boneMap(root));
    skeleton=new T.SkeletonHelper(root);skeleton.visible=$('skeleton').checked;skeleton.material.depthTest=false;skeleton.renderOrder=15;stage.scene.add(skeleton);
    arena=new Arena(stage,root,mixer,library,onMarker);
    const packs=rows.filter(r=>r.pack).length;$('available').textContent=packs;$('unavailable').textContent=rows.length-packs;
    for(const c of new Set(rows.map(r=>r.category)))$('category').add(new Option(c,c));
    for(const w of Object.keys(configs))if(w!=='unarmed')$('weapon').add(new Option(w.toUpperCase().replace('DUAL PISTOL','Dual pistol').replace('RIFLE','Rifle').replace('SHOTGUN','Shotgun').replace('SNIPER','Sniper').replace('PISTOL','Pistol').replace('MELEE','Melee'),w));
    list();loaded=true;$('online').lastElementChild.textContent='Renderer live';await openClip(1);
    if(new URLSearchParams(location.search).has('qa'))window.__motionQA={rows,stage,root,mixer,library,skeleton,arena,pool,props,sockets,get action(){return action;},openClip,seek,workspace,hold:value=>{frame.hold=value;},play:value=>{playing=value;showPlayback();}};
  }catch(e){$('online').lastElementChild.textContent='Unavailable';$('online').classList.add('error');alert(`Preview unavailable: ${e.message}`);console.error(e);}
}
window.addEventListener('pagehide',e=>{if(!e.persisted){mixer?.stopAllAction();mixer?.uncacheRoot(root);pool?.dispose();props?.dispose();stage?.dispose();}});
void boot();
