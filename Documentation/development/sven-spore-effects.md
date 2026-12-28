# Shock Trooper spores and alien gib review

## Scope and pinned reference

The reported NPC is the Shock Trooper. This review covers its spore grenade
trail/burst, the shared client alien-gib message path, and the engine sprite
formats used by those effects. It is not a claim that every Xen monster,
custom projectile, replacement asset, or gib physics detail has been compared.

Reference `steam-refs/sven/client.dll`, SHA-256:
`f40e74b7a703d193188d628066660ff0ac4be2b09613ae4b7f8d2c671991e7d6`.
Addresses below are Windows virtual addresses for this binary only.

## Confirmed original behavior

- `SporeTrail` is registered at `0x10030862` with handler `0x1002d680`.
  The handler reads an entity short and an enabled byte, then calls the
  client effect controller. It does not infer a detonation from an entity
  disappearing from the rendered list.
- The effect initializer at `0x10012490` resolves `sprites/glow01.spr`,
  `sprites/pitdronespit.spr`, `sprites/spore_exp_01.spr`, and
  `sprites/spore_exp_c_01.spr`. Its model-index helper at `0x10013a60`
  dispatches through the event API's model-index callback.
- Burst cleanup at `0x100127e0` emits two pitdrone sprite sprays, along
  positive/negative Z, each with count 100, speed 150, spread 200. It randomly
  selects one of the two explosion sprites at scale 3, additive rendering,
  no-dissipation effect, full opacity, lifetime 1, animated-sprite flag
  `0x100`, and RGB `(200,190,95)`.
- The burst function was executed directly under Unicorn with controlled
  engine callbacks for both random branches. The sprite indices, render
  parameters, spray parameters/order, and written RGB were checked.
- Native opacity arguments are byte-range floats (255 for the burst).
  The local Xash `R_TempSprite` API instead multiplies its float by 255;
  the portable client correctly passes normalized opacity 1 here.
- `Gib` handler `0x100318a0` forwards to `0x10025b90`. Its alien branch
  dispatches gib kind 2 with blood color 195. The shared creator at
  `0x100173d0` resolves `models/agibs.mdl` for that kind and uses body
  selections 0 through 4. The portable alien model, blood color, and body
  range agree with these statically inspected branches.

The supplied `pitdronespit.spr` header uses `SPR_INDEXALPHA` (2); the supplied
spore explosion sprites use `SPR_ADDITIVE` (1). Existing engine palette and
blend paths support these formats. No global blend-mode override was added
to conceal an effect/model mismatch.

## Confirmed local defects and changes

`cl_dll/entity.cpp` still contained an older, independent `SporeFx` fallback,
in addition to the message-driven implementation in `sven_effects.cpp`:

1. It matched the filename `spore.mdl`, guessed detonation after 0.18 seconds
   without a rendered update, and emitted an extra substitute flash/spray.
   Leaving the visible set is not proof of detonation.
2. Its static model pointer, spray index, and tracked entity array were not
   reset on map changes. A cached index could refer to a different resource
   in the next server's model table.
3. It retained raw temp-entity pointers. The effect expired after 0.1 seconds,
   while its pointer trust window was 0.12 seconds, without checking pool
   reuse. Updating a recycled entry could affect an unrelated effect.

That duplicate fallback has been removed. The existing bounded `SporeTrail`
implementation is now the sole local spore-effect driver: it uses callback
tokens rather than retained writable temp-entity pointers, clears its
tracking/model indices in `InitHUD`, and invalidates glow tokens in `VidInit`.
It does not fabricate a burst on a lost/hidden projectile.

`EffectModel` also previously returned `CL_LoadModel`'s failure sentinel -1.
Callers tested it as a boolean, so failure was treated as a usable index.
It now returns zero for missing, nonpositive, or wrong-type model results.
Sprite effects require sprite models; gib allocation requires a studio model.
No arbitrary fallback sprite or external-mod name mapping is introduced.

The gib count is checked for nonfinite/out-of-range input before converting
to an integer. The pre-existing mobile cap of 32 is preserved; no limit was
increased and no additional gibs are spawned.

## Validation and limits

`scripts/tests/test_sven_spore_effects.py` exercises the actual portable
spore handlers, update callbacks, entity hook, and alien-gib handler under
ASan/UBSan, plus the original Windows burst body under Unicorn. Cases include
duplicate enable/disable, pool exhaustion, old glow tokens, PVS loss, missing
or wrong-type models, invalid payload size, and extreme gib-count cvars.
Rendering an unannounced `spore.mdl` must allocate no heuristic effects.

The changed client sources compiled for ARMv7 and ARM64, including VGUI
configuration, and the local ARM64 non-VGUI client linked successfully.
Sprite occlusion, usermessage-profile, and WAD-literal-name regression tests
were also run. A new APK and a visual comparison of the reported Shock
Trooper scene are still required; the supplied log is from the earlier WAD
report, not a capture of this visual failure.
