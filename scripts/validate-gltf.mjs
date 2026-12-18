import gltf from 'gltf-validator';
import { readdir,readFile,writeFile } from 'node:fs/promises';
const files=(await readdir('public/assets')).filter(n=>n.endsWith('.glb'));
const results=[];
for(const uri of files){
  const {issues,validatorVersion,info}=await gltf.validateBytes(await readFile(`public/assets/${uri}`),{uri});
  const {numErrors,numWarnings}=issues;const messages=issues.messages.filter(m=>m.severity<=1);
  results.push({uri,validatorVersion,numErrors,numWarnings,messages,info});
}
await writeFile('docs/gltf-validation.json',JSON.stringify(results,null,2)+'\n');
const errors=results.reduce((n,r)=>n+r.numErrors,0);console.log(`${results.length} GLBs, ${errors} validator errors`);if(errors)process.exitCode=1;
