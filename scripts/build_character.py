"""Blender 4.5 LTS: blender -b -t 4 --python scripts/build_character.py -- --batch 2
Or run using the matching bpy wheel. Omit --batch to resume/build all batches.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import sys

import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from motion import Rig, motion, spec

ASSETS = ROOT/'public/assets'
PROJECT = ROOT/'source/army3-animation.blend'
DOCS = ROOT/'docs'
BATCHES = [(1,25,'basic'),(26,40,'running'),(41,55,'mobility'),(56,70,'mobility'),(83,126,'aim'),(167,182,'utility'),(256,265,'lobby')]
EVENTS = {
    10:[(.36,'prop:show'),(.89,'prop:hide')],
    70:[(.24,'pulse')],108:[(.24,'pulse')],109:[(.24,'pulse')],117:[(.24,'pulse')],
    167:[(.47,'medikit:show')],168:[(.86,'heal:start')],169:[(.5,'heal:pulse')],
    170:[(.52,'heal:finish'),(.75,'medikit:hide')],171:[(.29,'heal:cancel'),(.58,'medikit:hide')],
    53:[(.24,'dust')],54:[(.24,'dust')],260:[(.37,'spark')],262:[(.34,'ring')],263:[(.40,'ring'),(.53,'spark')],
}

def write_json(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(data,indent=2,ensure_ascii=False)+'\n')

def read_manifest():
    rows=[]
    for line in (ROOT/'scripts/manifest.txt').read_text().splitlines():
        if line.startswith('# '):
            category=line[2:]; continue
        for name in line.split():
            rows.append(dict(id=len(rows)+1,name=name,category=category))
    assert len(rows)==265
    for i in range(266,301): rows.append(dict(id=i,name=None,category='Premium VFX Emotes'))
    return rows

def diagnose(arm,rig):
    bpy.context.view_layer.update()
    mesh = next(o for o in bpy.context.scene.objects if o.type=='MESH')
    coords=[mesh.matrix_world @ v.co for v in mesh.data.vertices]
    weights=[sum(g.weight for g in v.groups) for v in mesh.data.vertices]
    def vec(v): return [round(x,7) for x in v]
    data={
        'source':'army3.fbx','sha256':hashlib.sha256((ROOT/'army3.fbx').read_bytes()).hexdigest(),
        'coordinateSystem':{'fbx':'Y up, centimeters','blender':'Z up, -Y forward, meters in world','gltf':'Y up, +Z forward, meters'},
        'rig':arm.name,'mesh':mesh.name,'heightMeters':round(max(v.z for v in coords)-min(v.z for v in coords),6),
        'boundsMeters':[[round(f(v[k] for v in coords),6) for k in range(3)] for f in [min,max]],
        'vertices':len(coords),'polygons':len(mesh.data.polygons),'uvLayers':[uv.name for uv in mesh.data.uv_layers],
        'materials':[m.name for m in mesh.data.materials], 'weightSumRange':[min(weights),max(weights)],
        'unweightedVertices':sum(w==0 for w in weights),'maxInfluences':max(len(v.groups) for v in mesh.data.vertices),
        'images':[dict(name=i.name,embedded=bool(i.packed_file),size=list(i.size),source=Path(i.filepath).name) for i in bpy.data.images],
        'bones':[dict(key=n, name=p.name,parent=p.parent and p.parent.name,head=vec(rig.rest[n]),tail=vec(arm.matrix_world@p.bone.tail_local),
                    restArmature=[vec(row) for row in p.bone.matrix_local],inverseBindWorld=[vec(row) for row in (arm.matrix_world@p.bone.matrix_local).inverted()]) for n,p in rig.b.items()]
    }
    write_json(DOCS/'rig-report.json',data)

def glb(path, animated):
    bpy.ops.export_scene.gltf(filepath=str(path),export_format='GLB',export_animations=animated,export_animation_mode='NLA_TRACKS',
        export_frame_range=False,export_force_sampling=False,export_anim_slide_to_zero=True,export_all_influences=True,
        export_image_format='AUTO',export_yup=True,export_optimize_animation_size=True,export_lights=False,export_cameras=False)

def bake(arm,rig,row):
    i,n=row['id'],row['name']; duration,loop,speed=spec(i,n)
    end=round(duration*30); duration=end/30
    # Each action occupies its own slot, is authored at zero, and is kept outside the active stack.
    act=bpy.data.actions.new(n); act.use_fake_user=True
    arm.animation_data.action=act
    samples=[]; prev={}
    for frame in range(end+1):
        mats=motion(rig,i,n,frame/end,duration,speed); samples.append([round(mats[s+'Foot'].translation.z,4) for s in ('Left','Right')])
        for key,b in rig.b.items():
            if 'Hand' in key and key[-1:]=='4' or key.endswith('_End') or key=='HeadTop_End': continue
            q=b.rotation_quaternion.copy(); q.normalize()
            if key in prev and q.dot(prev[key])<0: q.negate()
            b.rotation_quaternion=q; prev[key]=q
            b.keyframe_insert(data_path='rotation_quaternion',frame=frame,group=key)
            if key=='Hips': b.keyframe_insert(data_path='location',frame=frame,group=key)
    for curve in act.layers[0].strips[0].channelbag(arm.animation_data.action_slot).fcurves:
        for k in curve.keyframe_points: k.interpolation='LINEAR'
    act['duration']=duration; act['loop']=loop; act['nominalSpeed']=speed
    act['ankleHeightRange']= [min(min(x) for x in samples),max(max(x) for x in samples)]
    slot=arm.animation_data.action_slot
    arm.animation_data.action=None
    t=arm.animation_data.nla_tracks.new(); t.name=n
    strip=t.strips.new(n,0,act); strip.action_slot=slot; t.mute=True


def main():
    args=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else sys.argv[1:] if Path(sys.argv[0]).name=='build_character.py' else []
    parser=argparse.ArgumentParser(); parser.add_argument('--batch',type=int,choices=range(1,len(BATCHES)+1)); parser.add_argument('--fresh',action='store_true'); parser.add_argument('--replace',type=int,nargs='*',default=[]); args=parser.parse_args(args)
    ASSETS.mkdir(parents=True,exist_ok=True); PROJECT.parent.mkdir(exist_ok=True)
    if PROJECT.exists() and not args.fresh:
        bpy.ops.wm.open_mainfile(filepath=str(PROJECT))
    else:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.import_scene.fbx(filepath=str(ROOT/'army3.fbx'),use_image_search=False)
    arm=next(o for o in bpy.context.scene.objects if o.type=='ARMATURE')
    ad=arm.animation_data_create()
    if ad.action:
        ad.action.use_fake_user=True; ad.action=None
    for p in arm.pose.bones: p.matrix_basis.identity(); p.matrix_basis=p.matrix_basis
    scene=bpy.context.scene; scene.render.fps=30; scene.frame_start=0; scene.frame_end=150
    bpy.context.preferences.filepaths.save_version=0
    bpy.context.view_layer.update()
    rig=Rig(arm)
    diagnose(arm,rig)
    glb(ASSETS/'army3-rigged.glb',False)
    rows=read_manifest()
    for i in args.replace:
        old=ad.nla_tracks.get(rows[i-1]['name'])
        if old:
            action=old.strips[0].action; ad.nla_tracks.remove(old); bpy.data.actions.remove(action)
    for idx,(start,end,pack) in enumerate(BATCHES,1):
        if args.batch and idx!=args.batch and not any(start<=i<=end for i in args.replace): continue
        for row in rows[start-1:end]:
            if spec(row['id'],row['name']) and not ad.nla_tracks.get(row['name']):
                print('Bake',row['id'],row['name'],flush=True); bake(arm,rig,row)
        for p in arm.pose.bones:
            p.location=(0,0,0); p.rotation_quaternion=(1,0,0,0); p.scale=(1,1,1)
        scene.frame_set(0)
        bpy.ops.wm.save_as_mainfile(filepath=str(PROJECT),compress=True)
    # Muted tracks are our edit workspace; the exporter needs them enabled to sample.
    for t in ad.nla_tracks: t.mute=False
    glb(ASSETS/'army3-animated.glb',True)
    for row in rows:
        t=ad.nla_tracks.get(row['name']) if row['name'] else None
        if t:
            act=t.strips[0].action
            row.update(pack=next(pack for start,end,pack in BATCHES if start<=row['id']<=end),duration=act['duration'],loop=bool(act['loop']),nominalSpeed=act['nominalSpeed'],events=[dict(time=round(u*act['duration'],4),type=k) for u,k in EVENTS.get(row['id'],[])])
    write_json(ASSETS/'manifest.json',rows)
    write_json(DOCS/'animation-events.json',{str(r['id']):r['events'] for r in rows if r.get('events')})

if __name__=='__main__': main()
