# Crowded models and gib lighting: behavior-preserving CPU reductions

## Scope — 2026-12-07

The user reported FPS drops when many gibs or 18–20 players are visible at once.
This work does not claim a single profiled bottleneck or a solution to every
drop. It reduces demonstrable repetition in the existing model rendering path;
it does not claim FPS equal to or better than the original Sven binary.

## Implementation

- `ref/common/ref_light.c`: model dynamic lighting skips lights with zero or
  negative radii. For positive radii, the same squared distance is calculated;
  if it exceeds the squared radius, no square root is needed. Equality retains
  the old calculation, preserving boundary behavior, particularly for very
  small floating-point values. Contributing lights retain their color,
  direction, intensity and ordering.
- With `r_dynamic 0`, the inactive light list is not scanned. This optimization
  neither disables active dynamic lights nor lowers their update rate.
- `ref/gl/gl_studio.c`: when no entity lights are selected, empty
  `R_LightStrength` preparation is skipped for each vertex. Both classic and
  weighted-bone paths are preserved. With entity lights present, the existing
  path remains unchanged.
- In the same case, three-channel color conversion occurs once per normal
  rather than at every triangle-strip corner. Alpha is still generated at each
  corner from the mesh's current `tr.blend`. The color table is rebuilt from
  current lighting values for every submodel draw; stale colors are not reused
  across entities, maps or frames. Fixed additional storage at full capacity
  is `16384 * 3 = 49152` bytes; there is no per-entity allocation or growing cache.

Gib count, lifetime and physics; NPC/player animations; polygon/texture quality;
`gl_picmip`; dynamic light appearance; and existing lightmap updates are
unchanged. No console setting or periodic frame skipping was added.

## Validation

`scripts/tests/test_sven_model_lighting.py` extracts the actual model lighting
and studio color functions from their source files and compares them with the
previous calculation under ASan/UBSan:

- 12000 randomized entity/light scenes: sky, inverse lighting, light multiplier,
  alias/studio, negative/zero radius and disabled dynamic lighting.
- Floating-point neighbors on both sides of radius boundaries, ranging from
  tiny/subnormal values to large map distances; matching color, integer
  ambient/shade, lighting direction, static sample output and floor color.
- Byte-identical colors for repeated vertex/normal pairs, different alpha,
  flipped viewmodels and transitions between 0–4 entity lights.
- Bit equality with floating-point contraction disabled; with contraction
  enabled, tolerances of `1e-6` for normalized floating-point color and `1e-5`
  for light direction account for compiler FMA rounding differences.
  Integer ambient/shade and vertex RGBA must match exactly in both builds.
- In a scene with 32 live but out-of-range lights, total square roots decrease
  from 34 to 2; the number of static BSP light samples is unchanged.

All `test_sven_*.py` regressions passed: 208 tests in 142.479 seconds.
Both actual renderer C translation units passed local syntax checks. These tests
do not replace Android/iOS APK/IPA builds, GPU measurements or crowded-server
device testing. No ARMv7-specific assembly/SIMD, unaligned access or reference
binary offsets were added; ARMv7 device testing was not performed here.

Static BSP light sampling, bone calculations and actual model draw calls remain.
If the remaining load comes from those operations or GPU/map geometry, this
change alone will not eliminate every FPS drop.
