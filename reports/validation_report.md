# Animation Validation Report

- Generated: 2026-12-18T15:33:04Z
- Source GLB: `assets/characters/army3_animated.glb` (8.4 MB)
- Clips in GLB: 300
- Clips validated: 300
- Status counts: {'Tested': 300}

## Status legend
- `Tested` = all automated structural + motion checks passed
- `Needs_Polish` = one or more checks flagged (see list)
- `Generated` = baked, not yet validated
- `Missing` = no evaluator implemented yet

## Issues

None — all validated clips passed every check.

## Checks performed
1. Rotation tracks present, valid bone references, no NaN/Inf
2. Quaternion normalization (|q| ≈ 1)
3. Track duration ≤ clip duration
4. Loop wrap continuity (first frame == last frame, rot + hips)
5. Duplicate clip detection (track fingerprint)
6. FK world-space: knee direction (inversion), hips height sanity
7. Foot sliding: stance-phase world XZ drift below threshold
8. Ground contact / floating feet for grounded categories
