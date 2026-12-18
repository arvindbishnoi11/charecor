# Pipeline and phase handoff

## Rebuild and resume

1. Install Blender **4.5 LTS**. The script also runs under CPython with the matching `bpy` package and its normal OS library dependencies. Do not run Blender generation in `npm run dev`.
2. `blender -b -t 4 --python scripts/build_character.py` opens the saved project, bakes only missing authored actions, saves each batch, and exports the two archival GLBs plus the manifest. `-- --batch 1` runs just one batch; choose 1–7 in catalog order (basic, running, air, crouch, aim, utility, lobby). `-- --replace 108 109` explicitly replaces those action IDs; avoid `--fresh` when preserving work. For a new source mesh, review rig binding and pose before generating.
3. `npm run assets` validates baking and creates lazy animation-only packs. Use `python scripts/package_assets.py --individual export/individual-animations` for single-clip GLBs. Both types depend on the target rig; they intentionally contain no skinned mesh. To instantiate in Blender, open the source `.blend` or import the combined GLB.
4. Start the app, then run `npm test`, `npm run validate:gltf`, `npm run test:browser`, `npm run qa:sheets`, and `npm run qa:benchmark`. Browser scripts expect a live Vite server (`PREVIEW_URL`, defaults to `http://127.0.0.1:5173/`) and a Chromium executable. Set `CHROMIUM_PATH` for a local executable if the packaged Linux headless Chromium doesn't run on your OS. `python scripts/record_qa.py` joins browser results and ground checks into the per-entry status manifest. Regenerate browser evidence after changing exports.

## Coordinate and retargeting contract

- The Blender authoring space is meters in world space, Z up, forward −Y. The glTF runtime is Y up, forward +Z. In the actor's local space +X is anatomical left.
- The source shoe geometry, UVs, weights and material assignment are retained in the Blender project and archival exports. The Three.js web derivative keeps and normalizes the strongest four influences on the vertices that need reduction. It is not a byte-for-byte copy of the source weighting. Found textures are packed into the Blender project and embedded in GLB. No external texture calls are needed.
- `src/rig.js` exposes `boneMap`, `captureRest`, `retargetClip`, and `attachSockets`. Call `captureRest` on the actual rest pose of both rigs **before** playing an animation. For nonstandard names pass explicit canonical-to-node overrides, and confirm the parent axes/character-facing orientation. The retarget pass conjugates source rotation deltas into target parent rest axes, normalizes quaternions, rescales vertical hip motion by height, and discards horizontal motion. It does not solve contacts for an arbitrary new rig; validate proportions, joint limits, fingers and hand/foot contacts before shipping a retarget. Only the repository rig and a synthetic orientation/scale fixture are available for testing.
- Fifteen-to-25-slot passes are saved as NLA-backed actions; some narrow later batches have fewer authored motions. The authoring code uses anatomical offsets, stance/swing trajectories, analytical two-link IK, finger curl and local quaternion keyframes at 30 FPS. Three.js interpolates between samples. Use the Blender file for hand-polishing. Muted NLA tracks are a storage shelf: solo an action track or pick it in the Action Editor to preview it in Blender.

## Runtime boundaries

- `src/arena.js` owns local input, velocity integration, floor/obstacle collision and camera for the offline range. Local velocity is mapped continuously to neighboring gait sectors; walk/run/sprint/crouch share normalized cycle phase. The visual layer consumes movement; animation markers, VFX and prop visibility never move collision. Authored turn clips are previewable, but the range currently damps facing directly rather than playing each discrete turn action.
- `src/state.js` defines priorities, headroom for future modes, and marker windows. Arena locomotion blends with bone-filtered upper-body aim/fire/heal. Aim poses bake spine, neck and fingers; gun props use grip hints and visual offhand IK. That isn't a complete set of independent facial, breathing, recoil and head-tracking runtime layers. Feet remain approximate under directional blends, hard acceleration, and scale differences.
- Ten named sockets are created from the recognized skeleton. Fictional preview props are generated in Three.js, not injected into the archival character FBX. The medikit sequence carries its own item marker lifecycle and supports heal, cancellation, damage interruption and weapon restoration. Lunging/holstering choreography and per-weapon calibration need another pass.
- `VfxPool` allocates a bounded reusable pool once. Ring, spark, dust, heal and pulse families consume markers, auto-expire, and obey quality limits. Other requested VFX families, audio assets and optional bloom aren't delivered. A timed audio hook is exposed, but no audio plays by default. The target scoring demonstration is local and does not use effects as collision.
- `src/replication.js` defines a versioned 16-byte visual snapshot and jitter buffer: state, slot ID, quantized direction/speed/aim, weapon, timestamp, sequence, cancellation and damage flags. `RemoteVisualBuffer.push(bytes, serverSampleMs)` accepts ordered snapshots; `.sample(serverNow)` returns interpolated motion and a start-relative `actionTime`. Integrate with an authoritative movement service and synchronized clock; no socket server, lag compensation, opponent playback integration, or 300-action network test is included.

## Phase handoff

| Phase | Delivery / remaining work |
| --- | --- |
| 1. Inventory | Complete for the base revision. No source assets beyond the FBX. |
| 2. Rig / retarget | Validated original rig and repeatable export; custom-rig support needs more real test fixtures. |
| 3. Locomotion | 69 drafts across standing/basic, run, air, landing, crouch; land roll and the prone category remain open. Test in production movement for blend-space foot slip. |
| 4. Weapon handling | 12 aim/pose/fire drafts; prototype prop fitting. Equip/unequip, reloads, remaining firearm poses and melee are not delivered. |
| 5. Healing / damage | 9 medikit and directional impact drafts; other item interactions, throwables, barriers, revive, knockdown and elimination remain open. |
| 6. Vehicles / swim / parachute | Named manifest slots with no authored motion or props. |
| 7. Lobby & emotes | 5 lobby/victory drafts; no premium briefs were supplied. |
| 8. VFX | Pooled foundation with five visual families and sound hooks. No heavyweight cosmetic shaders in GLB. |
| 9. Preview | Studio and offline test arena operating, including touch mode. |
| 10. Optimization / QA | Structural checks, contact sheets, browser QA and software benchmark. Real Intel i3/Android and battle-scale profiling, LOD authoring, texture transcoding, production key reduction and ground-lock polish remain open. |
