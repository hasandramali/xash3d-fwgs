# Server rewrite validation

Historical per-slice run logs have been condensed. Tests and their fixtures
remain the executable record; the snapshot retains pinned static evidence.
Passing a build or extracted-method test is not a live compatibility result.

## Automated checks

```sh
python scripts/tests/test_sven_server_foundations.py -v
python -m unittest discover -s scripts/tests -p 'test_sven_server*.py' -v
python -m unittest discover -s scripts/tests -p 'test_sven_*.py' -q
```

The foundations test checks callback/message metadata, reproduces the inventory
when reference binaries/tools are available and exercises actual ammo writers.
Other suites extract actual local methods or emulate original i386 function
bodies with controlled engine boundaries. Refer to each fixture for its scope.

| Area | Coverage |
| --- | --- |
| Wire/HUD/clientdata | LONG ammo, SHORT weapon IDs, secondary clips, clear/resend, ScoreInfo float bits, observer routing and bounded physinfo |
| Player/rules | Spawn/death/control, respawn gates/deadlines, damage modes/relationships, restore failures and callback invalidation |
| Equipment/map rules/config | Target selection, bounded parsing, loadout/strip, callback deletion/reuse, config order and armor capacities |
| Vital items/medkit | Pickup amount/caps/models, regen, player/NPC revival eligibility, pending-state cleanup and retained inventory |
| Combat/reload | Clip transfer, staged reload, damage flags, MultiDamage target identity and impact callback lifetime |
| Weapons | Revolver, Eagle, sniper, M249, M16, Uzi/akimbo and minigun subsets; native-body comparisons where available |
| Shockrifle research | Native metadata/charge/primary/secondary/depletion/holster/muzzle/priming boundaries |
| Shockrifle local cores | Projectile, area-hit and single-muzzle helpers under ASan/UBSan |

High wire IDs used by fixtures test encoding widths, not full gameplay support
for those IDs. A dummy save macro or field-copy test does not prove a binary
save-file roundtrip. Engine/combat/trace/factory callbacks mocked in native
tests remain unverified boundaries.

## Independent server/client builds

CMake could not start in this Termux environment because its executable lacked
a libc++ symbol; this was not a source-level CMake failure. Separate Waf locks
and output directories were used without replacing the working client cache.

```sh
cd hlsdk-portable
WAFLOCK=.lock-waf_sven_server ./waf configure \
  --out=build/server-port --skip-subprojects=cl_dll \
  --build-type=debug --64bits --disable-werror
WAFLOCK=.lock-waf_sven_server ./waf build \
  --out=build/server-port --targets=server -j2

WAFLOCK=.lock-waf_sven_client ./waf configure \
  --out=build/server-port-client --skip-subprojects=dlls \
  --build-type=debug --64bits --disable-werror
WAFLOCK=.lock-waf_sven_client ./waf build \
  --out=build/server-port-client --targets=client -j2
```

Observed artifacts were Android/AArch64
`build/server-port/dlls/libhl_android_arm64.so` and
`build/server-port-client/cl_dll/libclient_android_arm64.so`.
Waf still used valve/hl defaults; no automatic installation into a running Sven
server was performed. The no-VGUI client check is not a full FreeVGUI APK/IPA build.

## Latest server validation: F116

- 25 targeted tests passed in 9.819 seconds.
- All 203 regressions at that point passed in 144.418 seconds.
- ARM64 server build: 2.491 seconds; unchanged cached client: 0.300 seconds.
- The snapshot was reproduced and Python syntax/diff checks passed.
- A later client/engine run passed 208 regressions in 142.479 seconds;
  it did not establish additional server gameplay coverage.

Key current fixtures:

- `test_sven_server_shock_native.py`: original charge/primary/depletion bodies,
  callback order and exact message payloads; callbacks are controlled boundaries.
- `test_sven_server_shock_arcs_native.py`: four traces, hit weighting,
  timing, armor/relationship gates and native secondary entry paths.
- `test_sven_server_shock_area_native.py`: native radius/LOS/damage/beam
  arguments and holster/stop cleanup.
- `test_sven_server_shock_muzzle_native.py`: four-slot reuse/recreation and
  priming thresholds/messages in both binaries.
- `test_sven_server_shockbeam.py`: actual local projectile/EHANDLE behavior,
  impact/reentry/cleanup and callback-driven removal.
- `test_sven_server_shock_area.py`: actual local area and single-muzzle helpers,
  serial/private-data identity, owner/active-item changes, generation reset,
  bounded cursors, invalid input and nested/reentrant calls.

The native muzzle wrapper was exercised in 10 cases; priming/frame behavior in
24 cases; area-hit and holster/stop in 16+12 cases. Low-charge random effects,
full weapon integration, real allocation/rendering and engine packet delivery
are not completed by these fixtures.

## Required live smoke tests

Use a small controlled map and verify both listen and dedicated paths:

1. Join and spawn with health 100, a living scoreboard entry and working movement.
2. Compare two-player health/armor/HUD updates and observer transitions.
3. Pick up, consume and exhaust ammo; test large counts and transitions to zero.
4. Switch, reload and zoom; test `cl_lw 0` and `cl_lw 1` separately.
5. Die, respawn, revive and strip; reacquire a weapon within 0.1 seconds.
6. Disconnect/reconnect and changelevel; verify fresh HUD/ammo/FOV/control state.
7. Test equipment callbacks, failed factories and map-config limits.
8. Exercise supported weapons under attack/reload spam, underwater use,
   cancelled reload, fast switch and drop/reacquisition.
9. Test shockrifle cores only within their implemented scope; they do not
   constitute a complete local weapon.
10. Run real save/load and prolonged multi-player/NPC/projectile stress tests.

Original-engine gameplay comparison, ARMv7/iOS builds/device tests and full
save/load/AI/script behavior remain open. No original binary was executed as
a complete game server in this environment. Native-body emulation is independent
evidence, but does not replace those tests.

