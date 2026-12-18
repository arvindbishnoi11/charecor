"""Validate GLB tracks and create lazy animation-only GLBs and a four-weight web rig."""
import argparse
import copy
import hashlib
import json
import math
from pathlib import Path
import struct

ROOT=Path(__file__).resolve().parents[1]
ASSETS=ROOT/'public/assets'
DOCS=ROOT/'docs'


def read_glb(path):
    data=path.read_bytes()
    magic, version, length, size, kind=struct.unpack_from('<4sIIII',data)
    assert (magic,version,length,kind)==(b'glTF',2,len(data),0x4e4f534a)
    return json.loads(data[20:20+size]),data[28+size:]


def write_glb(path,d,b):
    blob=json.dumps(d,separators=(',',':')).encode(); blob+=b' '*(-len(blob)%4)
    b=bytes(b)+bytes(-len(b)%4)
    path.write_bytes(struct.pack('<4sIIII',b'glTF',2,28+len(blob)+len(b),len(blob),0x4e4f534a)+blob+struct.pack('<II',len(b),0x004e4942)+b)


def decode(d,b,i):
    a=d['accessors'][i]; v=d['bufferViews'][a['bufferView']]
    fmt={5121:'B',5123:'H',5125:'I',5126:'f'}[a['componentType']]
    width={'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4,'MAT4':16}[a['type']]
    s=struct.Struct('<'+fmt*width)
    offset=v.get('byteOffset',0)+a.get('byteOffset',0)
    return [s.unpack_from(b,offset+k*v.get('byteStride',s.size)) for k in range(a['count'])]


def subset(d,b,base,ids):
    accessors=[]; views=[]; binary=bytearray(); cache={}
    for index in sorted(ids):
        a=copy.deepcopy(d['accessors'][index]); vid=a['bufferView']
        if vid not in cache:
            v=copy.deepcopy(d['bufferViews'][vid]); offset=v.get('byteOffset',0); length=v['byteLength']
            binary.extend(bytes(-len(binary)%4)); v['byteOffset']=len(binary); binary.extend(b[offset:offset+length]); cache[vid]=len(views); views.append(v)
        a['bufferView']=cache[vid]; accessors.append(a)
    base.update(accessors=accessors,bufferViews=views,buffers=[dict(byteLength=len(binary))])
    return binary,{v:i for i,v in enumerate(sorted(ids))}


def validate(d,b,rows):
    names={r['name']:r for r in rows if r.get('pack')}
    assets={}; hashes={}; problems=[]
    joints=set(d['skins'][0]['joints']); expected=set(names)
    assert len(joints)==65
    assert len(d['images'])==6 and all('bufferView' in x for x in d['images'])
    for a in d['animations']:
        n=a['name']; row=names[n]; expected.remove(n); changed=0; issues=[]; loop_delta=0; peak_time=0; sig=hashlib.sha256(); clean=[]
        for c in a['channels']:
            s=a['samplers'][c['sampler']]; k=c['target']['node']; kind=c['target']['path']; kname=d['nodes'][k]['name']
            assert k in joints, (n,kname)
            t=[p[0] for p in decode(d,b,s['input'])]; v=decode(d,b,s['output']); peak_time=max(peak_time,t[-1]);
            assert len(t)==len(v) and all(math.isfinite(x) for frame in v for x in frame) and all(math.isfinite(x) for x in t)
            assert t[0]>=0 and all(j>i for i,j in zip(t,t[1:])), n
            if kind=='rotation':
                assert max(abs(sum(x*x for x in f)-1) for f in v)<.002, (n,kname)
            def diff(a,z):
                return min(math.dist(a,z),math.dist(a,tuple(-x for x in z))) if kind=='rotation' else math.dist(a,z)
            varied=max(diff(f,v[0]) for f in v)>.00005
            if kind=='scale' and varied: issues.append('Animated joint scale: '+kname)
            if row['loop']: loop_delta=max(loop_delta,diff(v[0],v[-1]))
            if varied:
                changed+=1; sig.update(repr((kname,kind,v)).encode())
            default=d['nodes'][k].get(kind,{'rotation':[0,0,0,1],'scale':[1]*3,'translation':[0]*3}[kind])
            if varied or diff(default,v[0])>.00005: clean.append((c,s))
        if not changed: issues.append('No animated bone channels')
        if not math.isclose(peak_time,row['duration'],abs_tol=.001): issues.append('Duration mismatch')
        if loop_delta>.006: issues.append('Loop endpoints diverge')
        digest=sig.hexdigest()
        if digest in hashes: issues.append('Duplicate tracks: '+hashes[digest])
        hashes[digest]=n
        if issues: problems.append((n,issues))
        assets[n]=dict(changed=changed,duration=round(peak_time,4),loopEndpointDelta=round(loop_delta,6),channels=clean)
    assert not expected, expected
    if problems: raise SystemExit(problems)
    return assets


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--individual',type=Path,help='Also export single-clip GLBs to this directory');args=parser.parse_args()
    if args.individual: args.individual.mkdir(parents=True,exist_ok=True)
    rows=json.loads((ASSETS/'manifest.json').read_text()); d,b=read_glb(ASSETS/'army3-animated.glb'); assets=validate(d,b,rows)
    packs=[(ASSETS/f'{p}.glb',[r for r in rows if r.get('pack')==p]) for p in sorted({r['pack'] for r in rows if 'pack' in r})]
    if args.individual:
        packs.extend((args.individual/f"{r['id']:03d}_{r['name']}.glb",[r]) for r in rows if 'pack' in r)
    for path,entries in packs:
        animations=[]; keep=set()
        nodes=[{k:v for k,v in n.items() if k not in ('mesh','skin')} for n in d['nodes']]
        for r in entries:
            a=dict(name=r['name'],channels=[],samplers=[])
            for c,s in assets[r['name']]['channels']:
                a['channels'].append(dict(target=c['target'],sampler=len(a['samplers']))); a['samplers'].append(dict(s)); keep.update((s['input'],s['output']))
            animations.append(a)
        out=dict(asset=d['asset'],nodes=nodes,scenes=d['scenes'],scene=d['scene'],animations=animations)
        buffer,amap=subset(d,b,out,keep)
        for a in animations:
            for s in a['samplers']:
                s['input']=amap[s['input']]; s['output']=amap[s['output']]
        write_glb(path,out,buffer)
    web,raw=read_glb(ASSETS/'army3-rigged.glb'); raw=bytearray(raw); modified=set(); reduced=0
    for m in web['meshes']:
        for p in m['primitives']:
            attr=p['attributes']; w=attr['WEIGHTS_0']; w2=attr.pop('WEIGHTS_1',None); attr.pop('JOINTS_1',None)
            if w in modified: continue
            if w2 is not None: reduced+=sum(any(v>1e-7 for v in values) for values in decode(web,raw,w2))
            a=web['accessors'][w]; v=web['bufferViews'][a['bufferView']]; assert a['componentType']==5126
            for i,ws in enumerate(decode(web,raw,w)):
                z=sum(ws); assert z>0
                struct.pack_into('<ffff',raw,v.get('byteOffset',0)+a.get('byteOffset',0)+i*v.get('byteStride',16),*(f/z for f in ws))
            modified.add(w)
    # Compact the web rig as well; keep the packed images intact.
    keep={x for m in web['meshes'] for p in m['primitives'] for x in [p['indices'],*p['attributes'].values()]}
    keep.update(s['inverseBindMatrices'] for s in web['skins'])
    out=copy.deepcopy(web); buffer,amap=subset(web,raw,out,keep)
    for m in out['meshes']:
        for p in m['primitives']:
            p['indices']=amap[p['indices']]; p['attributes']={k:amap[i] for k,i in p['attributes'].items()}
    for s in out['skins']: s['inverseBindMatrices']=amap[s['inverseBindMatrices']]
    for im in out['images']:
        view=web['bufferViews'][im['bufferView']]; buffer.extend(bytes(-len(buffer)%4)); offset=view.get('byteOffset',0); ln=view['byteLength']; im['bufferView']=len(out['bufferViews']); out['bufferViews'].append(dict(buffer=0,byteOffset=len(buffer),byteLength=ln)); buffer.extend(raw[offset:offset+ln])
    out['buffers'][0]['byteLength']=len(buffer)
    write_glb(ASSETS/'army3-web.glb',out,buffer)
    status=[]
    for r in rows:
        v=assets.get(r['name'])
        status.append({**r,'status':'Needs_Polish' if v else 'Missing' if r['name'] else 'Blocked',
            'provenance':'Generated' if v else None,'structuralValidation':'Passed' if v else 'Not run',
            'note':'Baked draft; no production sign-off.' if v else 'No clip authored.' if r['name'] else 'Premium emote brief not provided.'})
    (ASSETS/'animation_status.json').write_text(json.dumps(status,indent=2)+'\n')
    (DOCS/'clip-validation.json').write_text(json.dumps({'clips':len(assets),'webVerticesWithReducedInfluences':reduced,'results':{k:{a:b for a,b in v.items() if a!='channels'} for k,v in assets.items()}},indent=2)+'\n')

if __name__=='__main__':main()
