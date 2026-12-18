# Phase 1 — source asset inventory

At base `e69c96088564cf698ef73c71bce7edef5ab98585`, recursive Git inventory contains only `README.md` and `army3.fbx` (1,422,864 bytes; SHA-256 `ddce158be91c16fd7e490c3f432d2362ba05ec9f4292f7bc09190f5470385b66`). The latter is the only playable character candidate and is preserved byte-for-byte. No separate GLB/GLTF, textures, animation controller, game source, weapon, backpack, helmet, healing item, vehicle, or emote prop is present. No additional motion capture or license record was found. Confirm redistribution rights for the supplied character before shipping commercially.

## FBX 7400 · Mixamo / mott_var01

- `mott_var01:Mesh_0090`: 5,115 source vertices, 9,710 polygons, one UV layer, seven ordered material slots (`lambert4/5/1/3/2/6/7`). Source weights: 132 vertices with one group, 3292 with two, 1161 with three, 398 with four, 112 with five, 17 with six, 2 with seven, 1 with eight. Blender source retains all weights; GLB uses multi-set joints/weights when needed. No re-rigging performed.
- Six unique embedded JPEGs (body, legs, hands, eye mask, hair alpha, body normal); two FBX Video objects reference duplicate files without their own payloads. UVs and material assignments are imported directly; FBX Lambert and glTF PBR shading are not mathematically identical.
- Existing bind pose, A-pose rest rig; hips are the root, with three spine joints, neck, head and end marker, clavicles, arms, five finger chains per hand, legs and toe chains. No facial rig found. Approximately 1.87 m tall; centimeter source scale. Blender conversion: Z up, faces −Y; glTF conversion: Y up, faces +Z. Per-joint rest matrices/orientations and bind/weights diagnostics are recorded separately in `rig-report.json`.
- Two animation stacks: `Take 001` and `mixamo.com`. The first contains no connected animation curves; the latter imports as a one-interval take (frames 1–2 at 30 FPS), not a reusable action. Kept in the Blender project for reference, excluded from the manifest clips.
- Manifest transcription removes the duplicate pasted vehicle list; IDs 266–300 have no supplied names or briefs.
