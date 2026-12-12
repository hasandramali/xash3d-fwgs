# Brush dynamic-light traversal crash

## Report

The supplied engine.log records Android ARM64 build 4273, 318639d-dirty,
on cd_hub. Its fatal stack is R_MarkLights (ref_light.c:102), called by
R_PushDlightsForBmodel, R_DrawBrushModel and the normal scene renderer.
The fault is SEGV_MAPERR at 0x632e6c65646f7d; register x8 contains
0x00632e6c65646f6d. This is not a voice parser/decoder stack. Missing skybox
files and texture eviction/reload messages also occur, but their proximity
does not establish that they caused the crash.

At that source line R_MarkLights dereferences the BSP splitting plane. The
old caller constructed `nodes + hulls[0].firstclipnode` without checking the
root index. The walker then trusted every node, plane and surface range.
A negative terminal-content root is not an index into the render-node array.
Out-of-range roots or invalid child/plane references can likewise reach
unmapped memory. The log does not capture the brush name, root index or
contents of its node array, so it cannot distinguish these possibilities or
prove where the bad pointer originated. No upstream heap-corruption cause
is claimed solved merely by validating this traversal.

## Narrow correction

- Shared root lookup rejects non-brush/null models, missing node arrays and
  negative/out-of-range root indices before doing pointer arithmetic. Both
  dynamic-light entry points and extended static-light root lookup use it.
- Dynamic traversal validates node alignment/membership and plane membership
  against the model arrays before dereferencing them. Leaves are outside the
  internal-node array and need no dereference for light marking.
- Surface ranges are checked without overflowing first+count; missing surface
  metadata and invalid planes are skipped. Valid model lighting is unchanged.
- Each light traversal has a node-count visit budget to stop cycling through
  malformed references indefinitely. There are no per-node allocations,
  new console spam, larger resource budgets or changes to r_dynamic policy.

These checks use native sizes/uintptr_t rather than i386 offsets. The code is
shared by GL/GLES and software renderers. It does not repair malformed BSP
data globally or validate the lifetimes of arbitrary freed allocations.

## Validation

A sanitizer fixture extracts the actual dynamic-light functions. The old
code fails with a stack-buffer-underflow on a negative brush root in
R_MarkLights. The corrected code handles negative/oversized roots, an invalid
plane pointer, invalid/cyclic children, overflowing face ranges and null or
non-brush models. Valid two-node geometry still receives both light bits,
and the original world-space light positions remain unchanged.

That fixture and the existing model-lighting comparisons pass three tests.
The modified shared renderer translation unit passes native syntax checking.
There is no full APK/renderer link, ARMv7/iOS device run or live cd_hub
reproduction for this change yet.

Final complete regression run: 251 tests passed in 174.280 seconds. The
targeted traversal/model-lighting group passed three tests in 7.283 seconds.
