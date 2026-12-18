import bin from '@sparticuz/chromium';
import {chromium} from 'playwright';
import {writeFile} from 'node:fs/promises';
const browser=await chromium.launch({executablePath:process.env.CHROMIUM_PATH??await bin.executablePath(),args:bin.args});
try{
  const p=await browser.newPage({viewport:{width:1440,height:900},deviceScaleFactor:1});
  await p.goto(`${process.env.PREVIEW_URL??'http://127.0.0.1:5173/'}?qa=1`);await p.waitForFunction(()=>window.__motionQA);
  const driver=await p.evaluate(()=>{const gl=window.__motionQA.stage.renderer.getContext();return gl.getParameter(gl.getExtension('WEBGL_debug_renderer_info').UNMASKED_RENDERER_WEBGL)});
  const results=[];
  for(const mode of ['studio','arena']){
    if(mode==='arena')await p.evaluate(()=>window.__motionQA.workspace(true));
    for(const preset of ['low','medium','high']){
      await p.locator(`[data-quality=${preset}]`).click();
      const r=await p.evaluate(async()=>{
        const measure=ms=>new Promise(resolve=>{const points=[];let first=0,last=0;const raf=t=>{if(!first){first=t;last=t;}else{points.push(t-last);last=t;}if(t-first<ms)requestAnimationFrame(raf);else resolve(points);};requestAnimationFrame(raf);});
        await measure(650);const points=await measure(2600);const sorted=points.slice().sort((a,b)=>a-b);
        const r=window.__motionQA.stage.renderer;return {sampleFrames:points.length,meanFps:Number((points.length*1000/points.reduce((a,b)=>a+b,0)).toFixed(1)),p95FrameMs:+sorted[Math.ceil(points.length*.95)-1].toFixed(1),drawCalls:r.info.render.calls,triangles:r.info.render.triangles,canvas:[r.domElement.width,r.domElement.height]};
      });results.push({mode,preset,...r});
    }
  }
  await writeFile('docs/performance-sample.json',JSON.stringify({driver,headless:true,deviceScaleFactor:1,actorCount:1,note:'Sandbox software rasterizer, not a physical-device performance test. Idle pose, one actor, no burst VFX.',results},null,2)+'\n');console.log(results);
}finally{await browser.close();}
