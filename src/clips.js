import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
export const assets=(name)=>`${import.meta.env.BASE_URL}assets/${name}`;
export class ClipLibrary {
  #packs=new Map();
  constructor(rows,loader=new GLTFLoader()){this.rows=rows;this.loader=loader;this.byId=new Map(rows.map(r=>[r.id,r]));}
  load(id){
    const row=this.byId.get(id);if(!row?.pack)return Promise.reject(new Error('No published clip for this entry'));
    if(!this.#packs.has(row.pack)){
      const task=this.loader.loadAsync(assets(`${row.pack}.glb`)).then(g=>new Map(g.animations.map(a=>[a.name,a]))).catch(e=>{this.#packs.delete(row.pack);throw e});
      this.#packs.set(row.pack,task);
    }
    return this.#packs.get(row.pack).then(pack=>{const clip=pack.get(row.name);if(!clip)throw new Error(`Unbound clip ${row.name}`);return clip;});
  }
}
