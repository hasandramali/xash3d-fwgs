# Sven controller exit: message-version compatibility

## Evidence (2026-12-14)

The supplied Android ARM64 `engine.log` identifies its remote server as
Sven Co-op 5.25, engine build 8997. Our pinned reference libraries identify
themselves as 5.26. These versions must not share all fixed message sizes.

The official [5.26 change log](https://wiki.svencoop.com/Change_log/5.26)
explicitly changes `HideHUD` from BYTE to SHORT for the additional hide flags.
The pinned 5.26 `client.so` reader at `0xa0026` calls `READ_SHORT`.
The 5.26 Windows server registers size 2 at `0x1021c818` and writes it through
the SHORT callback at `0x101fca11`.

The failing controller packet contains these consecutive bytes, beginning
at offset 38 in the annotated dump:

```text
7f 01 00 00  5b 02  05 16 03  7f 01 00 00  07 bb 22 db 43
CameraMouse  HideHUD setview    CameraMouse    time
```

`CameraMouse` has a u16 variable length of 1 and mode 0. `HideHUD` has one
payload byte, 02. Reading it as two bytes consumes the following `setview`
opcode, 05. Its entity-index byte, 16, is then mistaken for
`svc_spawnbaseline`, producing the reported unknown delta field / bad-message
failure. The suspicious HUD masks `0x0502` and `0x050b` have the same cause.
The camera command must be parsed, not replaced with a client-forced view.

An earlier annotated 819-byte packet independently contains `ScoreInfo` at
offset 12 with 22 payload bytes, then `TeamInfo` at offset 35. The existing
20-byte fallback leaves two bytes in the command stream. Both client
scoreboard readers already support the 22-byte variant; no scoreboard or
badge behavior needs changing.

The pinned `hw.dll` registration handler at `0x1d2ca60..0x1d2cb87` reads
BYTE ID, BYTE size (`ff` means variable), then four LONGs containing a
plain 16-byte message name. It compares that name using `strcmp` and updates
the registered ID/size. It does not read a message-name hash. Discarding
these registrations prevented explicit server metadata from correcting the
fallback table.

Reference SHA-256:

```text
client.so  50580344e1c59b3c77e8e4e52ed9f185fcec7da2da936873ec122f12c735a022
server.dll f8be8b7ba8af2a5006127c3c36ced3717d94aec1120ef8b5678e28b23f0b07c0
hw.dll     e3c7f374b70845fb6f45c05906e4b5fe3dc9f394ab37bb653501d3b6a3282596
```

## Implementation boundaries

- The pre-signon GoldSrc server banner selects the known 5.25 fallback:
  `HideHUD=1`, `ScoreInfo=22`. The default 5.26 table remains `2` / `20`.
  Unknown older versions are not assigned an invented profile.
- The profile survives client-state clearing during signon/changelevel and
  resets on disconnect, including the already-disconnected path. Only an
  initial server banner can select it; ordinary in-game chat cannot.
- Native user-message registrations now use the existing registration
  parser and override fallback metadata while preserving client hooks.
  Truncated registrations cannot partially mutate the table.
- The HUD reader accepts either supported HideHUD width and rejects other
  sizes without reading them. The 5.26 high-bit flags remain intact.
- No controller EXIT/input routing, map exit permission, forced first-person,
  parser limit increase, delta bypass or heuristic payload resynchronization
  was introduced. The server remains authoritative over the view entity.

## Validation

`test_sven_message_versions.py` compiles the actual profile, fallback table,
link/registration, view-entity and HideHUD methods, plus the registered-message
payload-reading block, with ASan/UBSan. The captured camera command sequence
is framed for 5.25 and its 5.26 equivalent; both reach the following time
command, retain mode-0 messages and parse the view entity. Checks also cover
22-byte ScoreInfo boundaries, server overrides, hook preservation, every
truncated registration prefix, invalid banners, disconnect wiring and both
HUD widths. This is a focused parser harness, not a complete native engine
or live-server gameplay test.

All 259 regressions pass in 228.363 seconds, including the two new tests.
All three modified engine translation units pass
native C syntax checks (existing header/format warnings remain). The Android
ARM64 client target builds successfully. Live controller exit on the remote
5.25 server, ARMv7 and iOS device testing are still required.
