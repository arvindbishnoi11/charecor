# Performance report

`performance-sample.json` records a run at a 1440 × 900 headless browser viewport, DPR 1, with one avatar and no burst VFX. This was **SwiftShader software rendering inside the sandbox**, not a supported consumer device. Sample windows were 2.6 seconds after a short warm-up, one window per quality/mode. The small sample is useful as a smoke test and draw-count measurement only.

| Mode | Preset | Mean FPS | p95 frame | Draw calls | Triangles |
| --- | --- | ---: | ---: | ---: | ---: |
| Studio | Low | 4.2 | 350 ms | 61 | 11,664 |
| Studio | Medium | 5.6 | 283.4 ms | 68 | 21,374 |
| Studio | High | 5.0 | 350 ms | 68 | 21,374 |
| Arena | Low | 4.6 | 583.2 ms | 63 | 10,962 |
| Arena | Medium | 5.7 | 316.5 ms | 96 | 20,984 |
| Arena | High | 5.7 | 300 ms | 96 | 20,984 |

The notebook/browser test is **not evidence for 30 or 60 FPS**, nor evidence that Low is slower on hardware. Medium/High pixel-ratio caps only differ where device pixel ratio exceeds the cap. Low disables directional shadow rendering and reduces concurrent VFX and particles. The app starts with the browser rig, the manifest/config and the basic pack. Further packs are lazy-loaded by category and reused. The test arena preloads the smaller subset it uses; the animated archival GLB and the individual clip files are not runtime dependencies. GLB processing drops bind-equivalent and redundant constant tracks from the runtime packs. Shared materials/geometries, conservative skinned frustum bounds, pooled VFX and disposal limit avoidable work. No KTX2 transcode or alternate mesh LOD was authored.

**Next measurement:** run a production build on a WebGL2 Android phone and the target Intel i3 laptop at native and reduced DPR. Report RAM, p50/p95 frame time, draw calls, and initial transfer for 1/10/30 players, with moving, aiming, and synchronized cosmetic stress scenes. Evaluate shared action data, visibility-aware animation ticks and rig/mesh LOD under that workload before accepting a frame-rate target.
