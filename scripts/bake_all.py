"""bake_all.py — bake manifest animations into GLBs.

Outputs:
  assets/characters/army3_animated.glb   mesh + skeleton + every baked clip
  animation/clips/NNN_Name.glb           per-clip minimal skeleton + clip
  animation/packs/<category>.glb         modular packs (skeleton + clips)
  animation/animation_status.json        per-clip status tracking

Usage:
  python3 scripts/bake_all.py                # bake everything
  python3 scripts/bake_all.py --ids 1-25     # bake a batch (still writes full outputs
                                             # from manifest for baked ids; others Missing)
"""
import json, os, sys, time, argparse, re, copy
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from anim_core import (Rig, bake_clip, ClipBuilder, BONE_SHORT, MASK_FULL,
                       MASK_UPPER, MASK_LOWER, q_norm, q_mul, q_conj)
from glb import load_glb, save_glb

BASE_GLB = 'assets/characters/army3.glb'
ANIM_GLB = 'assets/characters/army3_animated.glb'
MANIFEST = 'animation/animation_manifest.json'
STATUS = 'animation/animation_status.json'
FPS = 30

# ---------------------------------------------------------------- dispatch
from registry import get as _reg_get


def build_evaluator(entry):
    fn = _reg_get(entry['animation'])
    if fn is None:
        return None
    return fn(entry)


def _import_builders():
    import poses_builders  # noqa: F401  (registers dispatchers)


# ---------------------------------------------------------------- glb pieces
def skeleton_only_gltf(gltf):
    """Strip mesh/skin/materials; keep RootNode + joint hierarchy, reindexed."""
    nodes = gltf['nodes']
    skin = gltf['skins'][0]
    keep = set(skin['joints'])
    # find RootNode(s): ancestors of joints
    parent = {}
    for i, n in enumerate(nodes):
        for c in n.get('children', []):
            parent[c] = i
    for j in list(keep):
        p = parent.get(j)
        while p is not None:
            keep.add(p)
            p = parent.get(p)
    old_to_new = {}
    new_nodes = []
    for i in sorted(keep):
        old_to_new[i] = len(new_nodes)
        n = nodes[i]
        nn = {'name': n.get('name')}
        if 'translation' in n:
            nn['translation'] = n['translation']
        if 'rotation' in n:
            nn['rotation'] = n['rotation']
        if 'scale' in n:
            nn['scale'] = n['scale']
        ch = [c for c in n.get('children', []) if c in old_to_new or c in keep]
        # children remapped in second pass
        new_nodes.append(nn)
    # second pass: children
    for i in sorted(keep):
        n = nodes[i]
        ch = [old_to_new[c] for c in n.get('children', []) if c in old_to_new]
        if ch:
            new_nodes[old_to_new[i]]['children'] = ch
    out = {
        'asset': {'version': '2.0', 'generator': 'charecor-anim-pipeline'},
        'nodes': new_nodes,
        'scene': 0,
        'scenes': [{'nodes': [old_to_new[r] for r in
                              [i for i in sorted(keep) if i not in parent]]}],
    }
    node_index_by_short = {}
    for old, new in old_to_new.items():
        nm = nodes[old].get('name', '')
        short = nm.split(':')[-1]
        if short in BONE_SHORT:
            node_index_by_short[short] = new
    return out, node_index_by_short


def write_clip_files(rig, clip_defs, out_dir='animation/clips'):
    """clip_defs: list of (entry, frames) -> individual minimal GLBs."""
    os.makedirs(out_dir, exist_ok=True)
    base, node_map = skeleton_only_gltf(rig.gltf)
    written = []
    for entry, frames in clip_defs:
        g = copy.deepcopy(base)
        bin_data = bytearray()
        # rebuild bufferViews/accessors empty
        g.pop('bufferViews', None)
        g.pop('accessors', None)
        g.pop('animations', None)
        cb = ClipBuilder(rig, entry['name'], entry['duration'], fps=FPS,
                         loop=entry['loop'],
                         mask=_mask_for(entry))
        cb.frames = frames
        cb.build_gltf(g, bin_data, node_map)
        path = os.path.join(out_dir, f"{entry['name']}.glb")
        save_glb(path, g, bytes(bin_data))
        written.append(path)
    return written


def write_pack_files(rig, clip_defs, out_dir='animation/packs'):
    os.makedirs(out_dir, exist_ok=True)
    base, node_map = skeleton_only_gltf(rig.gltf)
    by_cat = {}
    for entry, frames in clip_defs:
        by_cat.setdefault(entry['category'], []).append((entry, frames))
    written = []
    for cat, defs in by_cat.items():
        slug = re.sub(r'[^a-z0-9]+', '_', cat.lower()).strip('_')
        g = copy.deepcopy(base)
        g.pop('bufferViews', None)
        g.pop('accessors', None)
        g.pop('animations', None)
        bin_data = bytearray()
        for entry, frames in defs:
            cb = ClipBuilder(rig, entry['name'], entry['duration'], fps=FPS,
                             loop=entry['loop'], mask=_mask_for(entry))
            cb.frames = frames
            cb.build_gltf(g, bin_data, node_map)
        path = os.path.join(out_dir, f'{slug}.glb')
        save_glb(path, g, bytes(bin_data))
        written.append(path)
    return written


def _mask_for(entry):
    layer = entry.get('layer', 'fullbody')
    cat = entry.get('category', '')
    if layer == 'upperbody' and cat not in ('Swimming',):
        return MASK_UPPER
    if layer == 'lowerbody':
        return MASK_LOWER
    return MASK_FULL


def write_animated_glb(rig, clip_defs):
    g = copy.deepcopy(rig.gltf)
    g.pop('animations', None)
    bin_data = bytearray(rig.bin_chunk)
    node_map = {b: rig.idx_by_short[b] for b in BONE_SHORT}
    for entry, frames in clip_defs:
        cb = ClipBuilder(rig, entry['name'], entry['duration'], fps=FPS,
                         loop=entry['loop'], mask=_mask_for(entry))
        cb.frames = frames
        cb.build_gltf(g, bin_data, node_map)
    save_glb(ANIM_GLB, g, bytes(bin_data))
    return ANIM_GLB


# ------------------------------------------------------------------- status
def load_status():
    if os.path.exists(STATUS):
        with open(STATUS) as f:
            return json.load(f)
    return {'version': 1, 'animations': {}}


def save_status(status):
    with open(STATUS, 'w') as f:
        json.dump(status, f, indent=1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--ids', default=None, help='e.g. 1-25 or 3,7,9')
    ap.add_argument('--skip-clip-files', action='store_true')
    args = ap.parse_args()

    wanted = None
    if args.ids:
        wanted = set()
        for part in args.ids.split(','):
            if '-' in part:
                a, b = part.split('-')
                wanted.update(range(int(a), int(b) + 1))
            else:
                wanted.add(int(part))

    with open(MANIFEST) as f:
        manifest = json.load(f)
    _import_builders()

    rig = Rig()
    status = load_status()
    clip_defs = []
    loco_params = {}
    missing = []
    t0 = time.time()
    for entry in manifest['animations']:
        if wanted and entry['id'] not in wanted:
            # keep previously baked if present in status as tested? bake all anyway
            continue
        ev = build_evaluator(entry)
        if ev is None:
            missing.append(entry['name'])
            continue
        frames = bake_clip(rig, ev, entry['name'], entry['duration'], fps=FPS,
                           loop=entry['loop'], mask=_mask_for(entry))
        clip_defs.append((entry, frames))
        if hasattr(ev, 'clip_speed'):
            loco_params[entry['name']] = {
                'gait': ev.clip_gait, 'speed': ev.clip_speed,
                'cycles': ev.clip_cycles, 'period': ev.clip_period,
                'duty': ev.clip_duty, 'stance_travel': ev.clip_stance_travel,
            }
        status['animations'][entry['name']] = {
            'status': 'Generated',
            'duration': entry['duration'],
            'frames': len(frames),
            'loop': entry['loop'],
            'mask': _mask_for(entry)[0] + ('...' if len(_mask_for(entry)) > 3 else ''),
            'baked_at': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
            'bones_animated': len({b for _, lq, _ in frames for b in lq}),
        }
    dt = time.time() - t0
    print(f'baked {len(clip_defs)} clips in {dt:.1f}s; missing dispatch: {len(missing)}')
    if missing:
        print('  missing:', ', '.join(missing[:20]) + ('...' if len(missing) > 20 else ''))

    if clip_defs:
        p = write_animated_glb(rig, clip_defs)
        print('wrote', p, f'({os.path.getsize(p)/1e6:.1f} MB)')
        if not args.skip_clip_files:
            paths = write_clip_files(rig, clip_defs)
            print(f'wrote {len(paths)} clip files -> animation/clips/')
            paths = write_pack_files(rig, clip_defs)
            print(f'wrote {len(paths)} pack files -> animation/packs/')

    save_status(status)
    # runtime locomotion sync parameters (speed mapping, cadence, duty)
    if loco_params:
        with open('animation/locomotion_params.json', 'w') as f:
            json.dump({'version': 1, 'clips': loco_params}, f, indent=1)
        print(f'locomotion params for {len(loco_params)} clips -> '
              'animation/locomotion_params.json')


if __name__ == '__main__':
    main()
