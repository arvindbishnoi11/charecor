# Kinetic Motion Lab

A Three.js character animation workbench and offline third-person test range for the original `army3.fbx` character. The original FBX is unchanged. This is a **playable development delivery**, not a finished multiplayer shooter or a production-approved animation set.

## Run

```sh
npm ci
npm run dev
```

Open the preview URL printed by Vite. For static deployment, run `npm run build` and serve `dist/` over HTTP. In the delivery ZIP, `preview/` is already built: from the extracted folder run `python -m http.server 8080 --directory preview`, then visit `http://localhost:8080/`. Don't open `index.html` through `file://`; the browser needs HTTP to fetch the GLBs and JSON.

- **Animation studio:** search any of the 300 slots, select a category or clip, drag to orbit, scroll or use the zoom buttons, scrub, restart, change playback speed and loop, inspect the skeleton and attachments, swap lighting, toggle VFX, or open the emote wheel. Missing entries remain searchable and never fall back to an unrelated clip.
- **Test arena:** WASD to move, Shift to sprint, hold Alt for walking, Space to jump, C to crouch, drag to look, hold RMB to aim and click LMB to fire. Hit the illuminated practice targets. J simulates damage, H runs the healing sequence, Q cancels, and E plays the celebration when stationary. Coarse-pointer browsers get touch movement and action buttons; drag the viewport to look. No matchmaking, server, or live opponents are included.

## Animation inventory

| Status | Count |
| --- | ---: |
| Production-approved | **0** |
| Original baked drafts, structurally validated and browser-tested; `Needs_Polish` | **95** |
| Named entries with no clip; `Missing` | **170** |
| Premium slots without supplied briefs; `Blocked` | **35** |
| Total manifest slots | **300** |

All 95 partial clips are included in the combined export, in six lazy-loaded animation packs, and individually in the ZIP. The 95 tested clips are **the same 95** as the baked drafts, not an additional count. IDs 266–300 are unnamed because the input ends at 265. Four short lobby performances have an emote-wheel preview; they are not counted as premium emotes.

## Files

| Path | Purpose |
| --- | --- |
| `army3.fbx`, `source/army3-animation.blend` | Untouched input and the packed, editable Blender project |
| `public/assets/army3-rigged.glb` | Original rig, mesh, UVs, material assignments and up to eight skin influences |
| `public/assets/army3-animated.glb` | Original rig with all 95 published motion drafts |
| `public/assets/army3-web.glb` | Normalized four-influence browser derivative for Three.js |
| `public/assets/{basic,running,mobility,aim,utility,lobby}.glb` | Animation-only packs that target the named joints of the rig |
| `public/assets/{manifest,animation_status,attachments}.json` | 300-slot catalog, per-slot QA/provenance, and prop configuration |
| `src/` | Studio, offline movement/animation layers, sockets, humanoid mapping and retargeting, marker-driven VFX, and visual replication codec |
| `scripts/`, `tests/` | Blender authoring, batch export, packager, automated QA and unit tests |
| `docs/` | Source inventory, rig diagnostics, phase handoff and validation evidence |

See [asset inventory](docs/asset-inventory.md), [pipeline and phase handoff](docs/pipeline.md), [validation](docs/validation.md), and [performance](docs/performance.md). The ZIP contains the built preview, source, all GLBs, and QA screenshots/contact sheets.
