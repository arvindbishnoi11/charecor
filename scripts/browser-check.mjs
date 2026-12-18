import browserBin from '@sparticuz/chromium';
import { chromium } from 'playwright';
import assert from 'node:assert/strict';
import { mkdir,writeFile } from 'node:fs/promises';
const URL=process.env.PREVIEW_URL??'http://127.0.0.1:5173/';
const browser=await chromium.launch({executablePath:process.env.CHROMIUM_PATH??await browserBin.executablePath(),args:browserBin.args});
const dir=process.env.QA_DIR??'export/qa';await mkdir(dir,{recursive:true});
const errors=[];
const makePage=async(options)=>{const p=await browser.newPage(options);p.on('pageerror',e=>errors.push(e.message));p.on('console',m=>{if(m.type()==='error'||/No target node found/.test(m.text()))errors.push(m.text());});p.on('response',r=>{if(r.status()>=400)errors.push(`${r.status()} ${r.url()}`);});return p;};
try{
  const p=await makePage({viewport:{width:1440,height:900}});await p.goto(`${URL}?qa=1`);await p.waitForFunction(()=>window.__motionQA,{},{timeout:30_000});
  const metrics=await p.evaluate(()=>{const {renderer}=window.__motionQA.stage;return {browser:navigator.userAgent,driver:renderer.getContext().getParameter(renderer.getContext().getExtension('WEBGL_debug_renderer_info')?.UNMASKED_RENDERER_WEBGL??renderer.getContext().RENDERER),triangles:renderer.info.render.triangles,drawCalls:renderer.info.render.calls};});
  const visibleModel=await p.evaluate(()=>{const {stage,root}=window.__motionQA;let meshes=0,skinned=0;root.traverse(o=>{if(o.isMesh)meshes++;if(o.isSkinnedMesh)skinned++;});return {meshes,skinned, canvas:[stage.renderer.domElement.width,stage.renderer.domElement.height]};});assert.equal(visibleModel.skinned,7);
  await p.screenshot({path:`${dir}/studio.png`});
  const clips=await p.evaluate(async()=>{
    const q=window.__motionQA; q.play(false);
    const names=new Set();q.root.traverse(o=>names.add(o.name));
    const results=[];
    for(const r of q.rows.filter(r=>r.pack)){
      const c=await q.library.load(r.id);
      const invalid=c.tracks.filter(t=>!names.has(t.name.slice(0,t.name.lastIndexOf('.')))).map(t=>t.name);
      if(invalid.length)throw Error(`${r.name}: unbound tracks: ${invalid.join(', ')}`);
      if(!(await q.openClip(r.id)))throw Error(`${r.name}: playback failed`);
      for(const f of [0,.25,.5,.75,.99]){q.seek(c.duration*f,false);q.root.updateMatrixWorld(true);q.root.traverse(o=>{if(o.isBone&&!o.matrixWorld.elements.every(Number.isFinite))throw Error(`${r.name}: nonfinite bone matrix`);});}
      results.push({id:r.id,name:r.name,tracks:c.tracks.length});
    }return results;
  });
  await p.getByRole('searchbox').fill('Land Roll');await p.getByRole('button',{name:'055 Land Roll'}).click();await p.getByText('No animation has been authored').waitFor();
  await p.getByRole('searchbox').fill('Walking on the moon');await p.getByText('No matching entries').waitFor();
  await p.getByRole('searchbox').clear();await p.getByLabel('Animation category').selectOption('Premium VFX Emotes');assert.equal(await p.locator('.clip-row').count(),35);
  await p.getByRole('button',{name:/266 Premium slot/}).click();await p.getByText('Premium emote brief has not been supplied.').waitFor();
  await p.getByLabel('Animation category').selectOption('');await p.getByRole('button',{name:'011 Walk Forward'}).click();await p.waitForFunction(()=>window.__motionQA.action?.getClip().name==='Walk_Forward');
  await p.getByRole('button',{name:'Pause',exact:true}).click();const scrub=p.getByRole('slider',{name:'Timeline scrubber'});await scrub.fill('0.5');
  await p.locator('label').filter({hasText:'Show skeleton'}).click();assert.equal(await p.evaluate(()=>window.__motionQA.skeleton.visible),true);
  await p.locator('label').filter({hasText:'Show skeleton'}).click();
  await p.getByLabel('Weapon prop').selectOption('rifle');await p.getByLabel('Background').selectOption('void');await p.getByLabel('Background').selectOption('hangar');
  await p.getByRole('button',{name:'Emote wheel'}).click();await p.getByRole('button',{name:'03 · Victory Celebration'}).click();await p.waitForFunction(()=>window.__motionQA.action?.getClip().name==='Victory_Celebration');
  await p.evaluate(()=>{const q=window.__motionQA;q.pool.spawn('ring',q.root.position);q.pool.update(.15);if(q.pool.slots.every(s=>!s.group.visible))throw Error('VFX not visible');q.pool.update(1);if(q.pool.slots.some(s=>s.group.visible))throw Error('VFX leak');});
  await p.getByRole('button',{name:'Test arena',exact:true}).click();await p.waitForFunction(()=>window.__motionQA.arena.active);await p.locator('body').click({position:{x:4,y:74}});
  await p.keyboard.down('w');await p.waitForFunction(()=>window.__motionQA.root.position.z>.4);await p.keyboard.up('w');
  await p.keyboard.press('Space');await p.waitForFunction(()=>window.__motionQA.root.position.y>.15);await p.waitForFunction(()=>window.__motionQA.arena.grounded);
  await p.keyboard.press('j');await p.waitForFunction(()=>window.__motionQA.arena.health===75);
  await p.keyboard.press('h');await p.waitForFunction(()=>window.__motionQA.arena.health===100,{}, {timeout:12000});
  await p.screenshot({path:`${dir}/arena.png`});
  const fps=await p.locator('#fps').textContent();
  const mobile=await makePage({viewport:{width:390,height:844},isMobile:true,hasTouch:true,deviceScaleFactor:1});
  await mobile.goto(`${URL}?qa=1`);await mobile.waitForFunction(()=>window.__motionQA);
  await mobile.screenshot({path:`${dir}/mobile.png`,fullPage:true});
  await mobile.getByRole('button',{name:'Test arena',exact:true}).tap();await mobile.getByRole('button',{name:'Move forward'}).waitFor();
  await mobile.getByRole('button',{name:'JUMP',exact:true}).tap();await mobile.waitForFunction(()=>window.__motionQA.root.position.y>.05);
  assert.deepEqual(errors,[]);
  await writeFile(`${dir}/browser-validation.json`,JSON.stringify({metrics,visibleModel,softwareRendererFpsObservation:fps,errors,clips},null,2)+'\n');
  console.log(`Browser QA passed: ${clips.length} clips sampled, studio/arena/mobile checked. Software FPS observation: ${fps}.`);
}finally{await browser.close();}
