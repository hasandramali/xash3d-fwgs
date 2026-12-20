# Server/client contracts

This is a consolidated contract reference, not a complete protocol specification.
Evidence belongs to the pinned binaries in `reference-inventory.json`.
Message and event IDs are assigned at runtime; do not hardcode numeric IDs.

## DLL ABI

The i386 references use GetEntityAPI version 140 (`0x8c`) and copy 50
32-bit callbacks, or 200 bytes. GetEntityAPI2 uses the same table and reports
the expected version on mismatch.

| Entry | Linux | Windows |
| --- | --- | --- |
| GetEntityAPI | `0x002fc204` | `0x100fc140` |
| GetEntityAPI2 | `0x002fc29a` | `0x100fc170` |
| DLL_FUNCTIONS table | `0x00b16640` | `0x104e0c70` |
| GameInit, slot 0 | `0x0037cc20` | `0x101724b0` |
| ClientPutInServer, slot 18 | `0x00311da4` | `0x101265d0` |
| ServerActivate, slot 21 | `0x0030802a` | `0x1012b290` |
| PM_Move, slot 34 | `0x0057afac` | `0x1033a2d0` |
| UpdateClientData, slot 38 | `0x0030a414` | `0x1012c380` |
| GetWeaponData, slot 42 | `0x0030a1f0` | `0x1012d200` |

These slots match the local `engine/eiface.h` ordering. This does not verify
every callback's behavior. Local copies use native pointer sizes; never use
the i386 200-byte size as an ARM64 structure-copy size. Wire widths are separate.

## Core usermessages

The native Sven weapon-data ownership bridge is protocol-specific, not an
automatic consequence of `cl_lw 1`. Local Xash-protocol servers use the
clientdata weapon bitmask unless an explicit compatible ownership extension
is negotiated. The HUD must not discard that mask merely because prediction
is enabled. This legacy mask does not establish support for extended IDs.

`-1` denotes variable-length registration, not a fixed payload or message ID.

| Message | Registration | Payload |
| --- | ---: | --- |
| Health | 4 | LONG health |
| Battery | 2 | Signed SHORT armor |
| AmmoX / AmmoPickup | 5 | BYTE ammo index, LONG count |
| CurWeapon | -1 | BYTE state, signed SHORT weapon ID, LONG primary clip, LONG secondary clip |
| WeaponList | -1 | STRING name, BYTE ammo1 index, LONG max1, BYTE ammo2 index, LONG max2, BYTE slot, BYTE position, SHORT ID, BYTE flags |
| WeapPickup | -1 | Signed SHORT weapon ID for normal local pickups |
| ScoreInfo | 20 | See below |
| ResetHUD | 1 | BYTE 0 |
| InitHUD | -1 | Empty payload in the current initial sender |
| ItemPickup | Variable | STRING item name |

Ammo counts are little-endian LONGs; the old count-254 restriction was not
part of the wire format. Gameplay capacity still applies. Ammo index -1
appears as 255 in WeaponList; its payload is `strlen(name) + 16` bytes.

CurWeapon clear is `(0, -1, 0, 0)`. It clears active selection, not the complete
ownership table, and does not by itself mean death. Active state is 1,
on-target active state is 3, and bit 4 is dual wielding, not reloading.
A secondary-only clip change must trigger an update. The second LONG is a
loaded secondary clip, not reserve ammo. Base weapons without one return -1.

WeapPickup's normal local sender uses two bytes; the client retains legacy
four-byte pickup compatibility. Notify only after successful AddToPlayer.
Weapon ID, entity index, ammo index and resource precache index are distinct.

## ScoreInfo and HUD lifecycle

| Offset | Type | Meaning |
| --- | --- | --- |
| 0 | BYTE | Player entity index |
| 1–4 | IEEE754 float32 bits | Score/frags |
| 5–8 | LONG | Deaths |
| 9–12 | IEEE754 float32 bits | Health or visibility sentinel |
| 13–16 | IEEE754 float32 bits | Armor or visibility sentinel |
| 17 | BYTE | Hide-HUD mask, not a team SHORT |
| 18 | BYTE | Show-privilege selection |
| 19 | BYTE | Server-operator information |

Float bits are transferred without numeric float-to-integer conversion.
The local role fields are zero because a complete role backend is absent.

Official badge roles are supplied separately by ClExtrasInfo; byte 18 alone
must never be treated as a donor tier. Its optional decoder is bounded and
fail-closed, and does not alter the surrounding message stream. The encrypted
envelope and native key derivation are recorded in findings.md (December 10
scoreboard follow-up). Invalid or unsupported badge records do not disconnect
the player. Local server privilege generation remains unimplemented.
The client still accepts its existing 20/22-byte forms. Original recipient-
specific health/armor hiding, including -128.0 and -1.0 branches, is not fully
implemented merely because the normal packet format matches.

Reset sends ResetHUD, invalidates local health/armor/hide/FOV/train/weapon
delta caches and clears the ammo cache so unchanged nonzero counts are resent.
It does not alter authoritative health, ownership, ammo or FOV.
Initial join additionally sends InitHUD and gamerules InitHUD; ordinary
respawn/reset must not replay join initialization.

Spawn clears stale observer/control/train/think state before gamerules callbacks.
After PlayerSpawn, self-view is restored only if the player identity is still
valid. Callback-created state must not be erased afterward.

## Observer, FOV, prediction and restore

In-eye clientdata takes view/health/FOV from the valid target, observer mode
and target index from the observer, and the target's active weapon ID through
iuser3 independently of sendweapons. Physinfo always belongs to the connection
and is bounded to 256 bytes. Non-player targets do not expose player weapon data.
Leaving in-eye mode uses FOV 0, preserving user defaults such as 75/80/100.

Ammo-type sentinels are preserved; reserve reads validate
`0..MAX_AMMO_SLOTS-1`. Weapondata uses the verified common 88-byte record,
bounded local IDs and lifetime-safe per-weapon writer hooks. The native
256-record space is not copied into the local 64-ID implementation.

Several new local weapons are server-authoritative with UseDecrement=FALSE
and owner-delivered events. Their presence does not imply native `cl_lw 1`
prediction. Absolute server timers and UTIL_WeaponTimeBase owner timers
must not be interchanged.

F135 shockrifle evidence: the paired native per-weapon writers place primary
ammo index/reserve in iuser1/iuser2, secondary index/reserve in iuser3/iuser4,
and an unidentified raw auxiliary word in fuser1. Their readers apply only
primary index/reserve and that word; secondary fields are ignored there.
The integrated Windows common writer does not copy beam state into
m_fInSpecialReload, and includes the item without a UseDecrement gate. This
does not validate the current local prediction eligibility or identify timer
semantics. No writer change or factory activation follows from field offsets
alone. See findings.md F135 for exact paired addresses and test boundaries.

F136 refines that boundary: Linux and Windows common snapshot paths now both
execute with the real weapon writer. The auxiliary word is decremented by
the native per-weapon PostThink callback with a -0.01 floor, as is low-charge
decay; its gameplay trigger remains unidentified. Native weapon timebase is
zero. Common countdown floors are primary=-1 and secondary/tertiary/idle=
-0.001, with idle=1000 held; the custom shock callback has no such sentinel.
The local server exposes this extra-timer callback, preserving the legacy HL
fuser1 default. Local shockrifle is still server-authoritative/absolute and
ineligible for snapshots until a coherent per-weapon migration is completed.
Its owner holster gate is now correctly based on UTIL_WeaponTimeBase instead
of map time; owner and weapon timers must not be conflated.

Failed class Restore propagates failure through DispatchRestore; do not call
Spawn/Precache on a failed or invalid restored object. Landmark offsets are
restored on every exit. Successful restoration schedules inventory/HUD refresh
without resetting saved authoritative state. Original save-file ABI and full
runtime save/load remain unverified.

## Co-op, equipment and strip

Co-op selection takes precedence over other rules modes; IsCoOp does not imply
IsDeathmatch=false. `mp_falldamage` supports disabled (-1), fixed 10 (0/default)
and progressive (1) modes. Relationship and damage gates are implemented subsets,
not the complete Sven classification/override system.

The co-op respawn base delay is six seconds plus the player's additional delay.
Permission and deadline are checked before spawning. Countdown uses TextMsg,
HUD_PRINTCENTER and `Respawn allowed in N seconds`, with singular handling.
Save timestamps use the appropriate FIELD_TIME/FIELD_FLOAT distinction.

Equipment callbacks, GiveNamedItem, Drop and RemovePlayerItem must revalidate
entity handles after callbacks. RemovePlayerItem detaches but does not generally
destroy an item: weaponbox transfers require that distinction.

For player_weaponstrip, affected mode 1 selects all players, 2 selects everyone
except the selected player, and other values select that player. Flag 1 removes
the suit. An empty weapons_list performs a full strip; nonempty mode 0 includes
listed names and mode 1 excludes them. Other list modes do nothing.
Lists are case-sensitive, semicolon-separated, without trimming or wildcards:
at most 256 names of 127 bytes each. Selective strip does not globally clear
ammo/train/flashlight/suit. It updates the existing HUD/weapon paths.

Traversal is bounded and callback-safe, but arbitrary reentrant pickup/strip
is not claimed to be fully transactional. No complete extended-ID ownership
protocol was invented.

## Config, items, revival and reload

Map loadout and supported server/skill settings use existing grant, precache,
HUD and clientdata paths. Config preparation runs default → map → global skill →
map skill before RefreshSkillData. Co-op skill values are not overwritten by
Half-Life deathmatch constants.

Armor configuration and temporary pickup caps respect the current signed-SHORT
reader (maximum 32767); this is a local compatibility limit, not a claimed native
gameplay maximum. Health pickup caps do not rewrite normal maximum health.

Medkit metadata: ID 18, slot 0/position 2, health ammo/max 100, no clip, flags 128.
The player-revive subset consumes 50 ammo and schedules revival after 0.5 seconds,
subject to hull clearance, with half maximum health and retained state rather
than a fresh Spawn/loadout. Persistent bloody NPC revival, is_not_revivable
and provocation cleanup are subsets; special native states and poison remain open.

Reload start changes timers/animation, not clip/reserve quantities. Completion
uses the guarded server transfer helper; client arithmetic is preserved.
Uzi's second magazine transfers in its own verified phase.

## Weapon-specific metadata and state

| Weapon | Contract |
| --- | --- |
| Sniper | ID 23, slot 5/position 0, clip 5, m40a1 reserve 15; scope FOV 20, default return 0 |
| M249/SAW | ID 24, slot 5/position 1, clip 200, 556 reserve 600; ammo_556 gives 100, ammo_556clip gives 30 |
| M16 | ID 25, slot 2/position 3, clip 30, 556 reserve 600; ARgrenades reserve 10 and loaded secondary clip 1 |
| Uzi/dual Uzi | Shared ID 17, slot 1/position 3, clip 32, 9mm reserve 250, flags 32; dual ownership differs from selected dual mode |
| Shockrifle, researched only | ID 28, slot 9/position 0, no clip, shock charges/max 100, flags 6, weight 25 |

M16 loading changes reserve 10→9 and loaded clip 0→1; firing changes loaded 1→0
without consuming another reserve round. Its burst advances at most once per
frame, rather than replaying all overdue shots in one frame.

Uzi weapondata uses iuser3 for dual mode and iuser4 for the second clip.
Split-drop retains the original item and transfers the separate left clip and
half the reserve according to the tested subset.

Minigun heavy movement reuses existing maxspeed/fuser4 paths; fuser4>=1 blocks
jumping. Native barnacle-victim bits must be translated semantically, not copied
as local flags. Tertiary attack uses existing IN_ALT1 and its own server timer;
ready secondary/primary has priority. No new input bit or wire field was added.

## Shockrifle effects and message boundaries: F111–F116

| Message | Fixed payload |
| --- | --- |
| ShkFlash | 13 bytes: float32 x/y/z bits, BYTE large flag |
| SRDetonate | 13 bytes: float32 x/y/z bits, BYTE charge (64 in the verified depletion path) |
| SRPrimedOff | 1 byte: owner entity index |
| SRPrimed | 5 bytes: owner entity BYTE, four bytes of global-time float32 bits |

These fixed float messages are not quantized engine WRITE_COORD payloads.
Register message IDs at runtime. F123 adds the 13-byte local SRDetonate
registration and the roach detonation writer; the existing client reader is
unchanged. The full weapon and its SRPrimed/SRPrimedOff registrations remain
pending. Roach damage flags are 0x1100; weapon depletion uses 0x08001100.
Do not silently conflate those paths or send engine coordinates in place of
the three float32 bit patterns.

Secondary's beam event uses the runtime shockriflebeam index, owner edict,
FEV_NOTHOST, zero delay/origin/angles and six zero custom parameters. Do not
invent endpoint or damage fields in that event.

Area-hit presentation uses MSG_BROADCAST/SVC_TEMPENTITY/TE_BEAMPOINTS:
six engine coordinates, SHORT runtime sprite, then frame 0, rate 0, life 1,
width 20, noise 100, RGB 96/180/255, alpha 255, speed 50.
Use the local engine coordinate serializer, not the fixed-float message format.

Muzzle sprites follow the owner with MOVETYPE_FOLLOW: skin=owner entity index,
body=attachment 1..4 and aiment=owner edict. Native effects bit 0x8000 is
confirmed as a write, but its consumer remains unresolved; no guessed renderer
meaning was added. See `findings.md` for current research and safety boundaries.

F124's checked new-weapon grant uses existing Spawn/Touch and inventory state.
It adds no usermessage or ownership heuristic. Success means exact new-item
ownership and attachment, not duplicate ammo acceptance or a native grant
return-code interpretation. F125 connects it to the staged shockroach Use
handler without registering the factory. The saved server-only exclusive-hold
field does not add a message or change client prediction structures.

F128 connects the staged postframe sender: SRPrimed is owner BYTE followed by
the raw little-endian float32 time bits, not a numerically converted LONG.
Depletion emits PVS SRDetonate with three raw float32 coordinates and BYTE 64,
then the existing owner-only SRPrimedOff after checked detachment. No new
message ID or wire format is introduced. Depleted weapons do not continue
through base attack dispatch; the class is still not factory-registered.

F127 registers SRPrimed with size 5 and SRPrimedOff with size 1. The staged
empty-deploy path sends owner BYTE plus four zero bytes; holster sends the
owner BYTE even for skiplocal=1, as in the pinned originals. At that slice the
postframe sender and combat/prediction wiring were not enabled. Message IDs
are still assigned by REG_USER_MSG, not copied from the original client.
