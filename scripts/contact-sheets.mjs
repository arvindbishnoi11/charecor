import browserBin from '@sparticuz/chromium';
import {chromium} from 'playwright';
import {mkdir,writeFile} from 'node:fs/promises';
import assert from 'node:assert/strict';
const output=process.env.QA_DIR??'export/qa';await mkdir(`${output}/contact-sheets`,{recursive:true});
const browser=await chromium.launch({executablePath:process.env.CHROMIUM_PATH??await browserBin.executablePath(),args:browserBin.args});
try{
  const p=await browser.newPage({viewport:{width:960,height:768}});
  await p.goto(`${process.env.PREVIEW_URL??'http://127.0.0.1:5173/'}?qa=1`);await p.waitForFunction(()=>window.__motionQA);
  const entries=await p.evaluate(()=>window.__motionQA.rows.filter(r=>r.pack));
  const ground=[];
  for(let k=0;k<entries.length;k+=10){
    const result=await p.evaluate(async rows=>{
      const q=window.__motionQA;const {stage}=q;q.hold(true);q.play(false);stage.quality('low');
      const W=160,H=179,N=5,rowH=H+26,pad=12,header=45;
      stage.renderer.setSize(W,H,false);stage.renderer.setClearColor(0x222733,1);stage.camera.aspect=W/H;stage.camera.updateProjectionMatrix();stage.home();
      const canvas=document.createElement('canvas');canvas.width=W*N+pad*2+(N-1)*5;canvas.height=header+rowH*rows.length+pad;
      const c=canvas.getContext('2d');c.fillStyle='#181b22';c.fillRect(0,0,canvas.width,canvas.height);c.font='bold 17px monospace';c.fillStyle='#e6ed9c';c.fillText(`KINETIC / CONTACT SHEET  ${rows[0].id}–${rows.at(-1).id}`,pad,26);
      const frames=[0,.25,.50,.75,.99],result=[];
      const candidates=[];
      const v=q.root.position.clone();
      // Mesh-local positions of the soles are static; evaluate their skinned displacement in world meters.
      q.root.traverse(o=>{
        if(!o.isSkinnedMesh)return;
        const attr=o.geometry.attributes.position,ids=[];o.updateWorldMatrix(true,false);
        for(let i=0;i<attr.count;i++){
          v.fromBufferAttribute(attr,i).applyMatrix4(o.matrixWorld);
          if(v.y<.135)ids.push(i);
        }
        if(ids.length)candidates.push([o,ids]);
      });
      for(const [r,row] of rows.entries()){
        if(!await q.openClip(row.id))throw Error(`Clip ${row.id} unavailable`);
        const y=header+r*rowH;c.fillStyle='#d3d7e3';c.font='12px monospace';c.fillText(`${String(row.id).padStart(3,'0')}  ${row.name}   /   ${row.duration.toFixed(2)} s`,pad,y+13);
        const feet=[];
        for(const [i,f] of frames.entries()){
          q.seek(row.duration*f,true);if([10,69,70,83,95,108,109,117,120,121,122,123,124,125,126].includes(row.id))q.props.gripAssist(q.root,1);stage.renderer.render(stage.scene,stage.camera);
          const x=pad+i*(W+5);c.drawImage(stage.renderer.domElement,x,y+19,W,H);c.fillStyle='#e1e4eb';c.fillText(`${Math.round(f*100)}%`,x+6,y+34);
          let low=Infinity;
          for(const [mesh,ids] of candidates){for(const ix of ids){mesh.getVertexPosition(ix,v);v.applyMatrix4(mesh.matrixWorld);low=Math.min(low,v.y);}}
          feet.push(Number.isFinite(low)?Math.round(low*1000):null);
        }
        result.push({id:row.id,name:row.name,lowestBootSampleMm:feet});
      }
      return {png:canvas.toDataURL('image/jpeg',.89).split(',')[1],measurements:result};
    },entries.slice(k,k+10));
    ground.push(...result.measurements);
    await writeFile(`${output}/contact-sheets/sheet-${String(k/10+1).padStart(2,'0')}.jpg`,Buffer.from(result.png,'base64'));
    console.log(`Rendered ${Math.min(k+10,entries.length)}/${entries.length}`);
  }
  assert.ok(ground.every(r=>r.lowestBootSampleMm.every(Number.isFinite)), 'Ground sample invalid');
  await writeFile(`${output}/ground-samples.json`,JSON.stringify({poses:[0,.25,.5,.75,.99],notes:'Lowest sampled sole vertex in stage coordinates, in millimeters. Airborne clips and in-place pivots are not assumed to stay grounded.',ground},null,2)+'\n');
}finally{await browser.close();}
