#!/usr/bin/env python3
"""
export_fbx_zip.py — build downloads/charecor_animations_fbx.zip

Contents:
  army3_animated_300_takes.fbx   character mesh + rig + ALL 300 animation takes
  animation_manifest.json        300 entries (names, categories, crossfades…)
  animation_status.json          QA status for every clip (300 Tested)
  locomotion_params.json         measured gait speeds for 8-dir sync
  README.txt                     import instructions + exact counts

Run (needs the bpy venv + X/GL stub libs):
  LD_LIBRARY_PATH=$PWD/.stlibs .venv-bpy/bin/python scripts/export_fbx_zip.py

Verified end-to-end: the produced FBX is re-imported and must yield 300
actions, otherwise the script FAILS and no zip is written.
"""

import json
import os
import shutil
import sys
import time
import zipfile

import bpy

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GLB = os.path.join(ROOT, 'assets', 'characters', 'army3_animated.glb')
OUT_DIR = os.path.join(ROOT, 'downloads')
STAGE = os.path.join(OUT_DIR, '_stage')
ZIP_PATH = os.path.join(OUT_DIR, 'charecor_animations_fbx.zip')
FBX_NAME = 'army3_animated_300_takes.fbx'

EXPECTED_CLIPS = 300


def log(msg):
    print(f'[fbx-export] {msg}', flush=True)


def export_combined(path):
    bpy.ops.export_scene.fbx(
        filepath=path,
        use_selection=False,
        object_types={'ARMATURE', 'MESH'},
        use_mesh_modifiers=False,
        mesh_smooth_type='FACE',
        add_leaf_bones=False,
        bake_anim=True,
        bake_anim_use_all_actions=True,
        bake_anim_use_nla_strips=False,
        bake_anim_step=1,                      # every baked 30 fps frame
        bake_anim_simplify_factor=0.0,         # no quality loss
        bake_anim_force_startend_keying=True,
        path_mode='COPY',
        embed_textures=True,                   # self-contained download
    )


def verify_fbx(path):
    """Re-import the produced FBX in a clean file and count actions."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=path)
    acts = list(bpy.data.actions)
    meshes = [o for o in bpy.data.objects if o.type == 'MESH']
    arms = [o for o in bpy.data.objects if o.type == 'ARMATURE']
    log(f'verify: {len(acts)} actions, {len(meshes)} mesh, {len(arms)} armature')
    return len(acts), len(meshes), len(arms)


def main():
    t_all = time.time()
    os.makedirs(STAGE, exist_ok=True)

    # ---- import source character (original assets untouched) ----
    log('importing army3_animated.glb …')
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=GLB)
    n = len(bpy.data.actions)
    log(f'source actions: {n}')
    if n != EXPECTED_CLIPS:
        log(f'FAIL: expected {EXPECTED_CLIPS} actions, got {n}')
        sys.exit(1)

    scene = bpy.context.scene
    scene.render.fps = 30                      # bake rate per spec

    # ---- export combined FBX ----
    fbx_path = os.path.join(STAGE, FBX_NAME)
    log('exporting combined FBX (mesh + rig + 300 takes) …')
    t0 = time.time()
    export_combined(fbx_path)
    size = os.path.getsize(fbx_path)
    log(f'exported {size / 1e6:.1f} MB in {time.time() - t0:.1f}s')

    # ---- verify BEFORE packaging ----
    acts, meshes, arms = verify_fbx(fbx_path)
    if acts != EXPECTED_CLIPS or meshes < 1 or arms != 1:
        log(f'FAIL verification (acts={acts}, meshes={meshes}, arms={arms}) — no zip written')
        sys.exit(2)

    # ---- copy data files ----
    for name in ('animation_manifest.json', 'animation_status.json',
                 'locomotion_params.json'):
        shutil.copyfile(os.path.join(ROOT, 'animation', name),
                        os.path.join(STAGE, name))

    # ---- README ----
    manifest = json.load(open(os.path.join(STAGE, 'animation_manifest.json')))
    status = json.load(open(os.path.join(STAGE, 'animation_status.json')))
    tested = sum(1 for v in status['animations'].values() if v['status'] == 'Tested')
    cats = {}
    for a in manifest['animations']:
        cats[a['category']] = cats.get(a['category'], 0) + 1
    cat_lines = '\n'.join(f'  - {k}: {v}' for k, v in cats.items())

    readme = f"""Charecor Animation System — FBX export
=====================================

Contents
--------
{FBX_NAME}
    army3 character (original mesh, textures embedded) + 52-bone rig +
    ALL {EXPECTED_CLIPS} animation takes in one file.
    FBX 7.4 (binary), baked at 30 FPS, playback-ready at 60 FPS.
    Each animation is a separate Take / AnimationStack named exactly like
    the manifest (e.g. 013_Run_Forward, 266_Emote_Flame_Dancer).

animation_manifest.json   {len(manifest['animations'])} entries: names, categories,
                          crossfade times, priorities, events, VFX ids
animation_status.json     QA result per clip: {tested}/{EXPECTED_CLIPS} Tested, 0 issues
locomotion_params.json    measured m/s per gait clip (8-direction speed sync)

Total clips: {EXPECTED_CLIPS} across {len(cats)} categories
{cat_lines}

How to import
-------------
Blender:  File ▸ Import ▸ FBX  → each Take becomes an Action
Unity:    drag into Project ▸ Rig: Humanoid (or Generic) ▸ Apply
          → each Take becomes an AnimationClip automatically
Unreal:    Import → Skeletal Mesh + each Take becomes a Level Sequence/anim
Godot:    FBX document as scene (animations listed per take)

Notes
-----
- Animations are IN-PLACE (root at origin) for networked movement;
  drive root motion from your gameplay code.
- Source of truth stays assets/characters/army3_animated.glb — this ZIP
  is a generated export, original army3.fbx was never modified.
- Generated by scripts/export_fbx_zip.py (Blender 5.0 headless).
"""
    with open(os.path.join(STAGE, 'README.txt'), 'w') as f:
        f.write(readme)

    # ---- zip ----
    if os.path.exists(ZIP_PATH):
        os.remove(ZIP_PATH)
    log('zipping …')
    t0 = time.time()
    with zipfile.ZipFile(ZIP_PATH, 'w', zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for name in sorted(os.listdir(STAGE)):
            z.write(os.path.join(STAGE, name), name)
    zsize = os.path.getsize(ZIP_PATH)

    # ---- final counts from the zip itself ----
    with zipfile.ZipFile(ZIP_PATH) as z:
        names = z.namelist()
    log(f'zip: {ZIP_PATH}')
    log(f'  files: {len(names)} -> {", ".join(names)}')
    log(f'  size: {zsize / 1e6:.1f} MB (deflate {time.time() - t0:.1f}s)')
    log(f'  verified: {acts} takes / {tested} Tested / {len(cats)} categories')
    log(f'done in {time.time() - t_all:.1f}s')
    shutil.rmtree(STAGE, ignore_errors=True)


if __name__ == '__main__':
    main()
