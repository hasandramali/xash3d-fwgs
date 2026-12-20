import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import struct
import subprocess


REFERENCE_HASHES = {
    "server.so": "7a980bbd4b03f7380092e45d0a7515085ffb5142e62589d87e2596e90d89d2ca",
    "server.dll": "f8be8b7ba8af2a5006127c3c36ced3717d94aec1120ef8b5678e28b23f0b07c0",
}


class Image:
    def __init__(self, path):
        self.data = path.read_bytes()
        self.regions = []
        if self.data[:6] == b"\x7fELF\x01\x01":
            offset = struct.unpack_from("<I", self.data, 32)[0]
            stride, count = struct.unpack_from("<HH", self.data, 46)
            for index in range(count):
                fields = struct.unpack_from("<10I", self.data, offset + stride * index)
                if fields[1] != 8:
                    self.regions.append((fields[3], fields[4], fields[5]))
        elif self.data[:2] == b"MZ":
            offset = struct.unpack_from("<I", self.data, 60)[0]
            count = struct.unpack_from("<H", self.data, offset + 6)[0]
            optional = offset + 24
            base = struct.unpack_from("<I", self.data, optional + 28)[0]
            table = optional + struct.unpack_from("<H", self.data, offset + 20)[0]
            for index in range(count):
                address, size, raw = struct.unpack_from("<III", self.data, table + index * 40 + 12)
                self.regions.append((base + address, raw, size))
        else:
            raise ValueError(f"Unsupported reference image: {path}")

    def read(self, address, size):
        for start, raw, length in self.regions:
            if start <= address and address + size <= start + length:
                return self.data[raw + address - start:raw + address - start + size]
        raise ValueError(f"Unmapped reference address: {address:#x}")

    def text(self, address):
        result = bytearray()
        for offset in range(256):
            value = self.read(address + offset, 1)
            if value == b"\0":
                return result.decode("ascii")
            result.extend(value)
        raise ValueError(f"Unterminated reference string: {address:#x}")


def run(tool, *arguments):
    executable = shutil.which(tool)
    if not executable:
        raise RuntimeError(f"Required tool not found: {tool}")
    return subprocess.check_output([executable, *map(str, arguments)], text=True)


def exports(path):
    if path.suffix == ".so":
        listing = run("llvm-nm", "-D", "--defined-only", path)
        return {name: int(address, 16) for address, kind, name in
                re.findall(r"^([0-9a-f]+)\s+([TW])\s+(\S+)$", listing, re.M)}
    listing = run("llvm-objdump", "-p", path).split("Export Table:", 1)[1]
    return {name: 0x10000000 + int(address, 16) for address, name in
            re.findall(r"^\s*\d+\s+0x([0-9a-f]+)\s+(\S+)\s*$", listing, re.M)}


def local_entities(source):
    entities = {}
    for path in sorted((source / "dlls").rglob("*.cpp")):
        text = path.read_text(errors="replace")
        text = re.sub(r"/\*.*?\*/|//[^\n]*", lambda match:
                      re.sub(r"[^\n]", " ", match.group()), text, flags=re.S)
        for match in re.finditer(r"LINK_ENTITY_TO_CLASS\s*\(\s*(\w+)\s*,\s*(\w+)\s*\)", text):
            name, classname = match.groups()
            entities.setdefault(name, []).append({
                "class": classname,
                "source": str(path.relative_to(source)),
                "line": text.count("\n", 0, match.start()) + 1,
            })
    return entities


def registration_messages(path, image):
    listing = run("llvm-objdump", "-d", "--no-show-raw-insn",
                  "--start-address=0x1021c630", "--stop-address=0x1021cc10", path)
    pending = []
    result = []
    for line in listing.splitlines():
        instruction = re.match(r"\s*([0-9a-f]+):\s+(.*)", line)
        if not instruction:
            continue
        address, operation = instruction.groups()
        push = re.match(r"pushl\s+\$(-?0x[0-9a-f]+|-?\d+)\b", operation)
        if push:
            pending.append((int(push[1], 0), int(address, 16)))
        elif operation.startswith("calll"):
            if re.match(r"calll\s+0x1011e190\b", operation) and len(pending) >= 2:
                size, unused = pending[-2]
                name, name_push = pending[-1]
                result.append({"name": image.text(name), "size": size,
                               "registration_call": f"0x{int(address, 16):08x}",
                               "name_push": f"0x{name_push:08x}"})
            pending.clear()
        elif result:
            store = re.match(r"movl\s+%eax, (0x[0-9a-f]+)\b", operation)
            if store and "result_global" not in result[-1]:
                result[-1]["result_global"] = store[1]
    if not result:
        raise ValueError("No message registration calls decoded")
    return result


def inventory(reference, source):
    result = {"scope": "Static evidence only; exports are entity candidates, not verified mechanics.",
              "references": {}, "messages": [], "callbacks": [], "entities": []}
    images = {}
    names = {}
    for filename, expected in REFERENCE_HASHES.items():
        path = reference / filename
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if digest != expected:
            raise ValueError(f"Reference changed: {filename}; review addresses before updating hashes")
        images[filename] = Image(path)
        names[filename] = exports(path)
        result["references"][filename] = {
            "sha256": digest, "function_exports": len(names[filename]),
            "exports": {name: f"0x{address:08x}" for name, address in sorted(names[filename].items())},
        }
    local = local_entities(source)
    candidates = sorted({name for listing in names.values() for name in listing
                         if re.fullmatch(r"[a-z][a-z0-9_]*", name)} | set(local))
    for name in candidates:
        result["entities"].append({
            "name": name,
            "linux_export": name in names["server.so"],
            "windows_export": name in names["server.dll"],
            "local": local.get(name, []),
            "status": "not reviewed",
        })
    header = (source / "engine/eiface.h").read_text()
    fields = header[header.index("(*pfnGameInit)"):header.index("} DLL_FUNCTIONS;")]
    callbacks = re.findall(r"\(\s*\*\s*(pfn\w+)\s*\)", fields)
    if len(callbacks) != 50:
        raise ValueError(f"DLL_FUNCTIONS layout changed: {len(callbacks)} callbacks")
    linux = struct.unpack("<50I", images["server.so"].read(0x00b16640, 200))
    windows = struct.unpack("<50I", images["server.dll"].read(0x104e0c70, 200))
    for index, name in enumerate(callbacks):
        result["callbacks"].append({"slot": index, "name": name,
                                    "linux_address": f"0x{linux[index]:08x}",
                                    "windows_address": f"0x{windows[index]:08x}"})
    result["messages"] = registration_messages(reference / "server.dll", images["server.dll"])
    name, default, flags = struct.unpack("<3I", images["server.dll"].read(0x104e2f10, 12))
    result["cvar_samples"] = [{
        "address": "0x104e2f10",
        "name": images["server.dll"].text(name),
        "default": images["server.dll"].text(default),
        "flags": flags,
        "status": "under investigation",
    }]
    result["player_entrypoints"] = {
        "windows_vtable": "0x103faef0",
        "Spawn": f"0x{struct.unpack('<I', images['server.dll'].read(0x103faef4, 4))[0]:08x}",
        "Killed": f"0x{struct.unpack('<I', images['server.dll'].read(0x103faf50, 4))[0]:08x}",
    }
    result["respawn_contract"] = {
        "extra_delay_property": images["server.dll"].text(0x1047de0c),
        "extra_delay_description": images["server.dll"].text(0x1047de28),
        "minimum_standard_delay": struct.unpack("<d", images["server.dll"].read(0x104af570, 8))[0],
        "countdown_singular": images["server.dll"].text(0x10433560),
        "countdown_plural": images["server.dll"].text(0x1043357c),
        "ready_message": images["server.dll"].text(0x104336c4),
        "last_death_property": images["server.dll"].text(0x1047dddc),
        "status": "partially implemented; revival/observer policy pending",
    }
    result["rules_entrypoints"] = {
        "windows_vtable": "0x1042a9d0",
        "methods": {
            name: f"0x{struct.unpack('<I', images['server.dll'].read(0x1042a9d0 + slot * 4, 4))[0]:08x}"
            for name, slot in (("IsMultiplayer", 6), ("IsDeathmatch", 7), ("IsCoOp", 9),
                               ("FlPlayerFallDamage", 15), ("FPlayerCanTakeDamage", 16),
                               ("PlayerRelationship", 51))
        },
    }
    result["rules_contract"] = {
        "fall_cvar": images["server.dll"].text(0x103f8fb0),
        "fall_constants": {
            name: struct.unpack("<f", images["server.dll"].read(address, 4))[0]
            for name, address in (("safe_speed", 0x1042ddec), ("damage_scale", 0x103f2ff4),
                                  ("speed_range", 0x1042dde8), ("fixed_damage", 0x103dd524))
        },
        "player_virtual_methods": {
            name: f"0x{struct.unpack('<I', images['server.dll'].read(0x103faef0 + offset, 4))[0]:08x}"
            for name, offset in (("IRelationship", 0x44), ("Classify", 0x48), ("IsAlive", 0xc0), ("IsBSPModel", 0xc8))
        },
    }
    result["equipment_contract"] = {
        "windows_vtable": "0x10428a20",
        "capacity": 32,
        "keyvalues": [images["server.dll"].text(address) for address in (0x10428bbc, 0x10428bc8)],
        "entrypoints": {
            name: f"0x{struct.unpack('<I', images['server.dll'].read(0x10428a20 + offset, 4))[0]:08x}"
            for name, offset in (("KeyValue", 0x10), ("Touch", 0x100), ("Use", 0x104))
        },
        "status": "equipmode=0 partially implemented; inventory mode pending",
        "spawn_default_gate": {
            "medkit_disable_cvar": images["server.dll"].text(0x103f93c0),
            "medkit_classname": images["server.dll"].text(0x103f9314),
            "loadout_dispatch": "0x10118ae0",
            "empty_list_weapons": [images["server.dll"].text(address)
                                   for address in (0x103f8cc0, 0x103f49bc)],
            "status": "default loadout subset and mp_nomedkit spawn gate implemented; equip inventory mode pending",
        },
    }
    result["strip_contract"] = {
        "factory": f"0x{names['server.dll']['player_weaponstrip']:08x}",
        "windows_vtable": "0x10434258",
        "entrypoints": {
            name: f"0x{struct.unpack('<I', images['server.dll'].read(0x10434258 + offset, 4))[0]:08x}"
            for name, offset in (("Spawn", 4), ("KeyValue", 0x10), ("Use", 0x104))
        },
        "keyvalues": [images["server.dll"].text(address)
                      for address in (0x104343f0, 0x104343fc, 0x1043440c)],
        "list_separator": images["server.dll"].text(0x104a8b24),
        "affected_modes": {"default": 0, "all": 1, "except_selected": 2},
        "remove_suit_flag": 1,
        "pistol_vtable": "0x10418968",
        "native_drop": f"0x{struct.unpack('<I', images['server.dll'].read(0x10418968 + 0x1ac, 4))[0]:08x}",
        "drop_delay": struct.unpack("<d", images["server.dll"].read(0x104af570, 8))[0],
        "list_modes": {"include": 0, "exclude": 1},
        "list_capacity": 256,
        "list_name_capacity": 128,
        "remove_player_item": "0x10200800",
        "status": "full strip target modes/flag partial port; selective include/exclude implemented, runtime comparison pending",
    }
    result["map_config_contract"] = {
        "paths": {name: images["server.dll"].text(address) for name, address in (
            ("map", 0x103fe4cc), ("defaults", 0x103fe4d8), ("skill", 0x103fe4ac))},
        "service_getter": "0x1012d6d0",
        "context_offset_i386": "0x40c",
        "load_map_context": "0x1012dc00",
        "apply_default_settings": "0x1012dcd0",
        "read_records": "0x101188c0",
        "parse_record": "0x101186b0",
        "line_buffer_bytes": 512,
        "record_fields": 6,
        "record_field_bytes": 64,
        "status": "player/server/skill config subsets implemented; armor config/pickups/charger supported through signed SHORT range; medkit, special settings and full classic-mode controller pending",
        "skill_file_cvar": {
            "name": images["server.dll"].text(struct.unpack('<I', images["server.dll"].read(0x104e2790, 4))[0]),
            "default": images["server.dll"].text(struct.unpack('<I', images["server.dll"].read(0x104e2794, 4))[0]),
            "flags": struct.unpack('<I', images["server.dll"].read(0x104e2798, 4))[0],
        },
        "classic_mode_cvar": images["server.dll"].text(struct.unpack('<I', images["server.dll"].read(0x104e2c7c, 4))[0]),
    }
    result["armor_contract"] = {
        "config_names": [images["server.dll"].text(address) for address in (0x103f8f24, 0x103f8f3c)],
        "battery_vtable": "0x10424928",
        "battery_touch": f"0x{struct.unpack('<I', images['server.dll'].read(0x10424928 + 0x19c, 4))[0]:08x}",
        "player_take_armor": f"0x{struct.unpack('<I', images['server.dll'].read(0x103faef0 + 0x5c, 4))[0]:08x}",
        "capacity_entvars_offset_i386": "0x1b8",
        "value_entvars_offset_i386": "0x1bc",
        "local_config_maximum": 32767,
        "local_limit_reason": "existing signed SHORT Battery reader; not a proven original gameplay limit",
        "charger_skill_cvar": images["server.dll"].text(struct.unpack('<I', images["server.dll"].read(0x104e3bd8 - 12, 4))[0]),
        "battery_skill_cvar": images["server.dll"].text(struct.unpack('<I', images["server.dll"].read(0x104e3bec - 12, 4))[0]),
        "status": "normal armor capacity path implemented; custom pickup flags/amount and general TakeArmor override API pending",
    }
    native_weapondata_bytes = struct.unpack('<I', images["server.dll"].read(0x1012d238, 4))[0]
    native_weapondata_stride = images["server.dll"].read(0x1012d2ef, 1)[0]
    result["weapondata_contract"] = {
        "windows_entrypoint": "0x1012d200",
        "linux_entrypoint": "0x0030a1f0",
        "native_output_bytes": native_weapondata_bytes,
        "native_record_bytes": native_weapondata_stride,
        "native_records": native_weapondata_bytes // native_weapondata_stride,
        "local_records": int(re.search(r'^#define\s+MAX_WEAPONS\s+(\d+)',
                                       (source / "dlls/cdll_dll.h").read_text(), re.M)[1]),
        "zoom_wire_offset": "0x30",
        "windows_extra_writer_vtable_slot": "0x298",
        "linux_extra_writer_vtable_slot": "0x29c",
        "status": "bounded lifetime-safe snapshot, common zoom and per-weapon writer hook implemented; legacy defaults preserved; native Sven-specific writers and wider engine ID space pending",
    }
    result["reload_transfer_contract"] = {
        "helpers": {"server.dll": "0x102aab40", "server.so": "0x0056006a"},
        "arguments": ["maximum_clip", "clip_reference", "ammo_index"],
        "operation": "clip += min(maximum_clip - clip, reserve); reserve -= transferred",
        "status": "guarded server-only helper integrated into common reload completion; client arithmetic unchanged",
    }
    result["weapon_timer_contract"] = {
        "native_postthink_slices": {"server.dll": ["0x101fac0b", "0x101facdd"],
                                   "server.so": ["0x004aa9dd", "0x004aaa91"]},
        "native_extra_timer_slots": {"server.dll": "0x2b0", "server.so": "0x2b4"},
        "common_minimum": {"primary": -1.0, "secondary": -0.001, "tertiary": -0.001, "idle": -0.001},
        "idle_no_decrement_sentinel": 1000.0,
        "local_source": "dlls/sven_weapon_timers.cpp",
        "local_default_hook": "preserve existing HL pev->fuser1 decrement and 1000 sentinel; subclass may override",
        "local_safety": "bounded unique-item traversal, owner/item/next handle checks, callback reentry guard and PostThink owner revalidation",
        "status": "paired native PostThink slices execute the actual shockrifle timer override; portable common dispatcher/default hook sanitizer-tested for both timer builds; live gameplay remains unvalidated",
    }
    result["reload_start_contract"] = {
        "helpers": {"server.dll": "0x102aa390", "server.so": "0x00560ce8"},
        "arguments": ["maximum_clip", "animation", "delay", "body", "current_clip", "ammo_index"],
        "idle_delay": 3.0,
        "status": "guarded server-only StartReload used by DefaultReload; clip/reserve untouched until completion; client path preserved",
    }
    result["shockrifle_contract"] = {
        "status": "research: weapon metadata/charge/primary/secondary/depletion/priming/world/drop boundaries tested; shock_beam, area-hit, four-slot muzzle and low-charge spark cores implemented; weapon and shockroach AI hookup pending",
        "weapon_vtables": {"server.so": "0x00ae3fb0", "server.dll": "0x1043ac34"},
        "local_core": {
            "source": "dlls/sven_shockrifle.cpp",
            "factory_registered": False,
            "implemented": ["world spawn/resources/metadata", "exclusive hold flag", "checked owner binding",
                            "charge arithmetic/depletion transition result", "strict single-step low-charge decay",
                            "deploy", "holster/beam cleanup", "remove cleanup", "own save fields",
                            "primed postframe effects", "idle decay/animation", "idempotent depletion explosion/detach",
                            "primary projectile firing and guarded underwater secondary dispatch",
                            "four-trace beam damage/armor/area/consumption core",
                            "secondary startup/continuation, muzzle presentation and underwater discharge integration",
                            "living-drop preparation: typed spawn, view-angle throw, touch/activity and primed state",
                            "standalone manual-drop commit with checked detach, replacement ownership and pending-child rollback"],
            "pending": ["prediction timing/auxiliary field semantics and local switch policy", "factory activation", "live save/load"],
            "charge_api": "SpendCharges/DecayCharge return a depletion transition; WeaponIdle, empty ItemPostFrame, primary, secondary entry and beam core execute guarded Deplete",
            "recharge_cvar_meaning": "cached 0..20 armor increment used by secondary; not ammo regeneration",
        },
        "manual_drop_finalizer": {
            "detach": {"server.so": "0x00560184", "server.dll": "0x102a8b30"},
            "remove": {"server.so": "0x0055acc6", "server.dll": "0x102a8f40"},
            "order": "valid owner handle: call owner virtual +0x94; regardless of owner validity or detach result: tail-call weapon finalizer",
            "removal_delay": struct.unpack("<d", images["server.dll"].read(0x104af570, 8))[0],
            "local_policy": "allocate before detach; retain weapon on allocation failure, unlike the native unconditional detach; respect callback invalidation and preserve replacement ID ownership",
            "status": "paired native helper/finalizer and null-name caller execution; portable standalone commit sanitizer-tested; live lifecycle and local switch adaptation remain open",
        },
        "manual_drop_caller": {
            "entries": {"server.so": "0x004a41e2", "server.dll": "0x10200ca0"},
            "linux_named_policy": "0x004a3c2a",
            "conversion_result": "null terminates the caller before dynamic_cast, reserve transfer, repeated detach and weaponbox placement, including factory failure",
            "named_policy": {"cvar": "mp_dropweapons", "negative_integer": "reject",
                             "zero_integer": "only weapon_minigun", "positive_integer": "allow",
                             "unconditional_exception": "weapon_shockrifle",
                             "comparison": "case-insensitive; null/empty names bypass this gate"},
            "local_policy": "named gate applied before inventory dispatch with callback owner revalidation; existing multiplayer/weaponstay restrictions retained; strip/death paths unchanged",
            "status": "paired controlled native callers and portable policy sanitizer-tested; full original-engine manual command and local best-weapon switching remain unvalidated",
        },
        "prediction_fields": {
            "writers": {"server.so": "0x004dc82c", "server.dll": "0x10246390"},
            "readers": {"server.so": "0x004dc898", "server.dll": "0x10246420"},
            "output": {"iuser1": "primary ammo index", "iuser2": "primary reserve",
                       "iuser3": "secondary ammo index", "iuser4": "secondary reserve",
                       "fuser1": "auxiliary countdown; gameplay trigger role not established"},
            "input": ["primary ammo index", "primary reserve", "raw auxiliary word"],
            "secondary_input": "ignored by the per-weapon reader",
            "native_use_decrement": {"server.so": "0x004dfacc", "server.dll": "0x100d07b0", "returns": True},
            "common_writer": "both originals include the item without a UseDecrement gate; common snapshot does not copy beam state into m_fInSpecialReload",
            "native_timebase": {"server.so": "0x00544680", "server.dll": "0x1026c880", "returns": 0.0},
            "countdown_hook": {"server.so": "0x004dc7b0", "server.dll": "0x102435c0",
                               "fields": ["auxiliary countdown", "low-charge decay countdown"],
                               "minimum": struct.unpack("<d", images["server.dll"].read(0x10423520, 8))[0]},
            "local_status": "staged UseDecrement remains false; shared extra-timer callback is available; complete shock timer migration and auxiliary gameplay semantics remain open",
            "status": "paired native per-weapon writer/reader, common snapshots and PostThink-to-timer-hook slices executed; complete predictor and timer migration remain open",
        },
        "idle_contract": {
            "entries": {"server.so": "0x004defac", "server.dll": "0x10245810"},
            "order": ["stop active beam", "one-step low-charge decay", "idle deadline check", "shared random", "animation"],
            "random_threshold": 0.75,
            "above_threshold": {"animation": 0, "duration": 3.75},
            "otherwise": {"animation": 4, "duration": 2.5},
        },
        "roach_contract": {
            "vtables": {"server.so": "0x00ae3c48", "server.dll": "0x1043aef8"},
            "spawn": {"server.so": "0x004db308", "server.dll": "0x10246470"},
            "animation_event": {"server.so": "0x004dba94", "server.dll": "0x10246cf0"},
            "leap_touch": {"server.so": "0x004db966", "server.dll": "0x102469e0"},
            "range_check": {"server.so": "0x004dafca", "server.dll": "0x102470a0"},
            "model": images["server.so"].text(0x8fa0b9),
            "bounds": [[-12, -12, 0], [12, 12, 24]],
            "view_height": 20, "body_target_height": 6, "yaw_speed": 270,
            "caps": 10, "schedule_deadline_after_spawn": 20,
            "health_and_bite_source": "headcrab skill values; map health preserved when nonzero",
            "range": {"ground_required": True, "maximum_distance": 256, "minimum_dot_double": 0.65},
            "jump": {"event": 2, "lift": 1, "minimum_gravity": 1, "minimum_height": 16,
                     "maximum_aimed_speed": 650, "fallback_speed": 350, "cooldown": 2},
            "schedule_contract": {
                "entries": {"server.so": "0x004db776", "server.dll": "0x10247380"},
                "native_base_selector": {"server.so": "0x0034632a", "server.dll": "0x101387e0"},
                "native_schedule_types": {"range_attack1": 25, "die": 34},
                "native_tables": {"server.so": ["0x00b1fce0", "0x00b1fca4", "0x00b1fcb8"],
                                  "server.dll": ["0x104eb818", "0x104eb8a4", "0x104eb878"]},
                "names": ["SRRangeAttack1", "SRThrowDie", "SRDetonate"],
                "waits": {"throw_die": 0.1, "detonate": 0.6},
                "expiry": "pending non-range requests delegate to base Die at now >= spawn + 20",
                "airborne_death": "nonprimed Die selects SRThrowDie only with no groundentity and FL_ONGROUND clear",
                "local_task_ids": "local LAST_COMMON_TASK-relative detonation task; never native literal 115",
                "change_schedule": {"server.so": "0x004dc0c6", "server.dll": "0x10247320"},
                "priming": "sticky primed state is set before base ChangeSchedule when selecting SRDetonate",
                "landing_task": {
                    "native_id": 114,
                    "local_id": "TASK_SHOCKROACH_WAIT_FOR_LANDING, local LAST_COMMON_TASK-relative",
                    "start": "wait without calling base StartTask",
                    "run": "complete when groundentity is nonnull or FL_ONGROUND is set; preserve task-failure state",
                    "reachability": "not present in the three verified native roach schedule tables",
                },
            },
            "detonation_contract": {
                "entries": {"server.so": "0x004dbe08", "server.dll": "0x10247180"},
                "killed": {"server.so": "0x004dc03e", "server.dll": "0x10247150"},
                "touch": {"server.so": "0x004dc09a", "server.dll": "0x10247170"},
                "damage_flags": "0x1100 (SHOCK | NEVERGIB)", "radius_multiplier": 2.5,
                "message": {"name": "SRDetonate", "bytes": 13, "charge": 64},
                "order": ["direct damage if different class and damageable", "radius damage", "PVS message", "base Killed with GIB_NEVER"],
                "cleanup": "modelindex zero, no touch, no takedamage, SUB_Remove scheduled now + 0.1",
                "attacker": "damage uses roach owner edict vars; base Killed receives its explicit attacker",
                "local_repeat_policy": "entire detonation/death is idempotent; native repeat calls base Killed again without repeating effects",
            },
            "pickup_contract": {
                "entries": {"server.so": "0x004db6f6", "server.dll": "0x102470f0"},
                "active_item_query": {"server.so": "0x004a6d3e", "server.dll": "0x10205e10"},
                "gate": "roach deadflag zero, grounded, player activator, active item m_bExclusiveHold clear",
                "gift": "weapon_shockrifle, native grant flags 0x5000, final argument zero",
                "failure": "native removes roach after grant boundary even when mocked grant result is zero",
                "status": "native Use/query and property metadata verified; checked new-ownership adapter and staged Use compiled/tested; complete grant flags/API and full weapon pending; not a HasNamedPlayerItem gate",
                "exclusive_hold_property": {
                    "name": "bool m_bExclusiveHold",
                    "linux_registration": ["0x002396ec", "0x00263c8a"],
                    "windows_registration": ["0x103060eb", "0x103067ab"],
                    "scope": "server-only saved field and staged roach Use gate; full selection/ownership policy pending",
                },
                "grant_tail": {
                    "entries": {"server.so": "0x004a0750", "server.dll": "0x102020ff"},
                    "remove": {"server.so": "0x0054b12c", "server.dll": "0x1026a8c0"},
                    "contract": "item with missing/stale/free/no-private owner is removed; valid owner or null item is retained",
                    "local_adapter": "SvenTryGiveNewWeapon; canonical registered new ownership only, no duplicate-ammo conversion",
                    "integration": "staged roach Use requires a successful new grant before removal; legacy GiveNamedItem/DefaultTouch unchanged; roach factory remains unregistered",
                },
            },
            "status": "normal combat, timed/thrown/primed schedules, detonation and staged pickup compiled/tested; full shockrifle and native grant-flag coverage pending; factory unregistered",
        },
        "world_contract": {
            "spawn": {"server.so": "0x004dcb0a", "server.dll": "0x102438c0"},
            "internal_bucket": 4, "caps": 8, "default_ammo": 100,
            "world_model": images["server.so"].text(0x8fa0b9),
            "recharge_cvar": images["server.dll"].text(struct.unpack('<I', images["server.dll"].read(0x104e3ab4, 4))[0]),
            "spawn_recharge_clamp": [0, 20],
            "conversion": {"server.so": "0x004df8b4", "server.dll": "0x10243c50"},
            "conversion_factories": {"server.so": "0x004dc184", "server.dll": "0x10250750"},
            "conversion_entity": "monster_shockroach",
            "conversion_origin": "owner origin, yaw from owner view angles, owner edict assigned before Spawn",
            "conversion_spawnflag": "0x80000000",
            "throw_speed": 400, "activity": 8,
            "primed_conversion": "sets native roach state byte and sends SRPrimedOff to owner",
            "native_failure": "conversion path still calls base detach and returns zero if roach factory fails",
            "status": "both native bodies executed with controlled engine/factory/AI boundaries; portable living-drop preparation and generic manual-drop dispatch tested; shockrifle detach hookup pending",
            "portable_preparation": "dlls/sven_shockrifle_drop.cpp: CreateLivingDrop/BuildLivingDrop; no generic Drop override or factory activation",
        },
        "metadata": {"server.so": "0x004dc710", "server.dll": "0x102434d0"},
        "ammo_name": images["server.so"].text(0x8fa232),
        "id": 28, "hud_slot": 9, "hud_position": 0, "maximum": 100,
        "maximum_clip": -1, "flags": 6, "weight": 25,
        "charge_consumption": {"server.so": "0x004de468", "server.dll": "0x102455d0"},
        "depletion": {"server.so": "0x004ddfe4", "server.dll": "0x10245ff0"},
        "depletion_contract": {
            "status": "both native bodies executed with controlled damage/radius/rules/detach/engine boundaries; local weapon implementation pending",
            "visual_origin": "gun position + globals[0x28] * 16 - globals[0x34] * 12 + globals[0x40] * 8; native basis semantic names not yet verified",
            "direct_damage_cvar": images["server.dll"].text(struct.unpack("<I", images["server.dll"].read(0x104e3820, 4))[0]),
            "radius_damage_cvar": images["server.dll"].text(struct.unpack("<I", images["server.dll"].read(0x104e3834, 4))[0]),
            "radius_origin": "weapon entvars origin, not visual muzzle position",
            "radius_multiplier": struct.unpack("<f", images["server.so"].read(0x8d2e78, 4))[0],
            "native_damage_flags": "0x08001100",
            "order": ["SRDetonate/PVS", "direct damage if takedamage != 0", "radius damage",
                      "rules virtual slot", "owner detach virtual slot", "SUB_Remove scheduled now", "SRPrimedOff/ONE"],
            "messages": [
                {"name": "SRDetonate", "bytes": 13, "fields": ["float32 x", "float32 y", "float32 z", "uint8 charge=64"]},
                {"name": "SRPrimedOff", "bytes": 1, "fields": ["uint8 owner entity index"]},
            ],
        },
        "secondary_contract": {
            "status": "paired native entry/arc oracle and portable startup/continuation/water integration tested; registered weapon and living drop pending",
            "portable_helper": "dlls/sven_shockrifle_attack.cpp: SecondaryAttack/RunSecondary/FireSecondary and FireBeam/TraceBeams, staged class without a factory",
            "entries": {"server.so": "0x004df488", "server.dll": "0x102442d0"},
            "arc_helpers": {"server.so": "0x004de4dc", "server.dll": "0x10244600"},
            "area_hit_helpers": {"server.so": "0x004dcde2", "server.dll": "0x10244d30"},
            "trace_count": 4,
            "trace_length": struct.unpack("<f", images["server.so"].read(0x895514, 4))[0],
            "basis_coefficients": [list(struct.unpack("<fff", images["server.so"].read(0x8fa360 + index * 12, 12)))
                                   for index in range(4)],
            "basis_order": ["forward", "right", "up"],
            "damage_cvar": images["server.dll"].text(struct.unpack("<I", images["server.dll"].read(0x104e3aa0, 4))[0]),
            "damage_interval": struct.unpack("<d", images["server.so"].read(0x895570, 8))[0],
            "damage_gate": "now > weapon dmgtime; skipped for no selected trace",
            "consume_interval": struct.unpack("<d", images["server.so"].read(0x8f8d38, 8))[0],
            "consume_cost": 1,
            "consume_gate": "now >= next consume; one charge per invocation, even without a hit",
            "water_entry_cost": 5,
            "water_entry_gate": "owner FL_INWATER on every secondary invocation, including continuation; separate from timed arc consumption",
            "selection": "prefer hit MOVETYPE_STEP/FLY, then nearest fraction; transfer non-STEP/FLY or missed arc weights to selected trace",
            "selection_order": "zero each nonmobile weight then increment selected, in ascending trace order; selecting a later nonmobile trace can discard earlier increments",
            "damage": "skill * arc weight, or positive map override / 10 * arc weight; no division by number of hits",
            "armor": "target query slots +0xdc and +0xc0 true and owner relationship negative: add weapon armor increment per processed trace up to armortype",
            "area_strength": "one call per hit entity; current trace weighted damage * number of traces sharing that entity; see separately tested area_hit_contract",
            "event": "FEV_NOTHOST, owner, registered shockriflebeam event; zero delay, zero origin/angles and zero custom parameters",
        },
        "area_hit_contract": {
            "entries": {"server.so": "0x004dcde2", "server.dll": "0x10244d30"},
            "radius": 256,
            "damage_divisor": struct.unpack("<f", images["server.so"].read(0x895544, 4))[0],
            "filters": "skip takedamage=0, owner and deadflag=2; ignored edict affects line trace, not candidate inclusion",
            "occlusion": "accept fraction=1 or target hit; startsolid resets endpoint to source and fraction to zero",
            "direct_damage": "unobstructed non-startsolid: TakeDamage(owner vars, owner vars, strength/divisor, 0x08000100)",
            "trace_damage": "otherwise TraceAttack(owner vars, strength/divisor, normalized delta, trace, 0x08000100), ApplyMultiDamage(owner,owner); zero delta points up",
            "beam": {"destination": "MSG_BROADCAST", "service": "SVC_TEMPENTITY", "type": "TE_BEAMPOINTS",
                     "coordinates": "source xyz then endpoint xyz, engine coord writer",
                     "sprite": "runtime supplied short index",
                     "bytes_after_sprite": [0, 0, 1, 20, 100, 96, 180, 255, 255, 50]},
            "local_status": "server helper compiled and sanitizer-tested, not yet invoked by a registered weapon_shockrifle",
            "local_lifetimes": "prefetched serial-checked next candidate, bounded monotonic enumeration, eight nested distinct area calls, lifecycle generation reset",
        },
        "holster_contract": {
            "entries": {"server.so": "0x004dd6e4", "server.dll": "0x10243b20"},
            "stop_beam": {"server.so": "0x004dd5fe", "server.dll": "0x102451b0"},
            "stop_sound": images["server.so"].text(0x8fa30d),
            "beam_handles_removed": 4,
            "owner_next_attack_delay": 0.5,
            "stop_attack_delay": 0.5, "stop_idle_delay": 2.0,
            "message": "SRPrimedOff/ONE owner entity byte, including inactive state and skiplocal=1",
            "cleared_owner_entvars_field": "viewmodel (native 0xbc); UpdateClientData 0x30a4f1..0x30a507 maps its string through ModelIndex to clientdata+0x18",
            "status": "both native holster/stop bodies execute the real zero timebase with controlled sound/remove/writer boundaries; local holster uses owner UTIL_WeaponTimeBase, validated in both timer builds; shock factory remains disabled",
        },
        "muzzle_contract": {
            "entries": {"server.so": "0x004dd2fc", "server.dll": "0x102452c0"},
            "sprite_factories": {"server.so": "0x0036471c", "server.dll": "0x1014e980"},
            "sprite": images["server.so"].text(0x8fa0fa),
            "count": 4, "attachments": [1, 2, 3, 4], "scale": 0.5,
            "rendermode": 3, "rendercolor": [96, 180, 255], "renderamt": 255,
            "renderfx": 14, "native_spawnflags": "0x8000 (temporary sprite; native save-table field offset 0x1a0, not effects 0x118)",
            "factory_arguments": "model, zero origin, animate=false, framerate=0",
            "attachment": "skin=owner entity index, body=attachment, aiment=owner edict, movetype=12",
            "reuse": "valid serial/free/private-data handles are skipped unchanged; missing/invalid slots recreated",
            "local_status": "single creation, four-slot ensure/reuse and snapshot removal compiled and sanitizer-tested; caller initializes four transient handles; complete weapon/save hookup pending",
        },
        "priming_contract": {
            "postframe": {"server.so": "0x004df802", "server.dll": "0x102456a0"},
            "linux_message_helper": "0x004dd866",
            "low_charge_effects": {"server.so": "0x004dd9b0", "server.dll": "0x102459f0"},
            "threshold_inclusive": 30,
            "message": {"name": "SRPrimed", "bytes": 5,
                        "fields": ["uint8 owner entity index", "float32 globals time as four bytes"],
                        "destination": "MSG_ONE owner"},
            "order": "if charge<=30: prime once, deplete if charge<=0; if primed: low-charge effects; then base ItemPostFrame",
            "sticky": "charge>30 does not clear an already primed flag in this function",
            "scope": "both postframe and priming message bodies executed; effects/depletion/base frame are controlled boundaries, not complete weapon tests",
            "local_status": "SRPrimed(5) and SRPrimedOff(1) runtime registrations added; staged deploy/holster senders tested; primed postframe sender pending",
        },
        "low_charge_effects_contract": {
            "entries": {"server.so": "0x004dd9b0", "server.dll": "0x102459f0"},
            "fraction": "min((30 - reserve) / 5, 1)",
            "gate": "shared random [0,1] < fraction",
            "sprite": images["server.so"].text(0x8d1c5a),
            "base_width": "int(5 + 20 * fraction)",
            "factory_width": "int(shared random [base_width, base_width + 30 * fraction])",
            "geometry": "gun position + forward * 24 + right * 4 + per-axis shared random in +/-(8 + 16 * fraction); view pitch multiplied by 9 before basis setup",
            "attachment_range": [1, 4], "lifetime": 0.05,
            "scroll": 50, "noise": 100, "flags": 64, "color": [96, 180, 255],
            "sound_gate": "shared random [0,1] > double 0.7, including beam allocation failure",
            "sounds": [images["server.dll"].text(struct.unpack('<I', images["server.dll"].read(0x104eb9ac + index * 4, 4))[0]) for index in range(6)],
            "local_status": "precache and bounded spark helper implemented and sanitizer-tested; future weapon must call precache and invoke the helper from its primed postframe state; no registered weapon hookup yet",
        },
        "low_charge_decay": {
            "server.so": "0x004deeae", "server.dll": "0x10245500",
            "threshold_inclusive": 30, "cost": 1, "strict_deadline": True,
            "base_interval": struct.unpack("<d", images["server.so"].read(0x8d1e58, 8))[0],
            "remaining_divisor": struct.unpack("<f", images["server.so"].read(0x8a719c, 4))[0],
            "schedule": "now + base_interval + remaining / remaining_divisor; one decrement per invocation",
        },
        "linux_primary": {
            "entry": "0x004df0a8", "charge_cost": 2, "underwater_cost": 20,
            "windows_entry": "0x10243e60",
            "underwater_followup": "virtual secondary attack: ELF slot 0x264 -> 0x004df488, PE slot 0x260 -> 0x102442d0; the separate secondary water cost is not executed by the isolated primary test",
            "delay": 0.2, "underwater_delay": 0.5,
            "projectile": images["server.so"].text(0x8ebc53),
            "velocity": 2000, "origin": "gun position + globals[0x28] * 16 - globals[0x34] * 12 + globals[0x40] * 8; portable ABI: forward * 16 - up * 12 + right * 8",
            "limits": "event/create/animation/random/clock/beam-stop/depletion/discharge boundaries controlled; projectile collision and damage not executed",
        },
        "precache": {
            "linux_entry": "0x004dc970",
            "entities": [images["server.so"].text(0x8d2a7e), images["server.so"].text(0x8ebc53)],
            "events": [images["server.so"].text(0x8fa322), images["server.so"].text(0x8fa337)],
        },
        "projectile": {
            "factory": {"server.so": "0x004e5592", "server.dll": "0x10250660"},
            "vtables": {"server.so": "0x00ae4294", "server.dll": "0x1043aa98"},
            "spawn": {"server.so": "0x004dff26", "server.dll": "0x10242b60"},
            "touch": {"server.so": "0x004e0b32", "server.dll": "0x102431d0"},
            "create_beams": {"server.so": "0x004e4d18", "server.dll": "0x10242c20"},
            "model": images["server.so"].text(0x8fa390),
            "player_damage_cvar": images["server.dll"].text(struct.unpack("<I", images["server.dll"].read(0x104e3a8c, 4))[0]),
            "other_damage_cvar": images["server.dll"].text(struct.unpack("<I", images["server.dll"].read(0x104e3744, 4))[0]),
            "native_damage_flags": "0x08000100",
            "impact_decals": [images["server.so"].text(struct.unpack("<I", images["server.so"].read(0xb23b80 + index * 8, 4))[0])
                              for index in range(42, 45)],
            "impact_message": {"name": "ShkFlash", "bytes": 13, "fields": ["float32 x", "float32 y", "float32 z", "uint8 large=1"]},
            "status": "core server implementation and callback-lifetime fixture; extended damage glow backend, original save format and live comparison pending",
        },
    }
    result["uzi_contract"] = {
        "weapon_vtables": {"server.dll": "0x1044093c", "server.so": "0x00aefe4c"},
        "shared_factories": {"server.dll": "0x102a0ba0", "server.so": "0x00553edc"},
        "metadata": {"server.dll": "0x10273c60", "server.so": "0x00551d70"},
        "prediction_writers": {"server.dll": "0x10274db0", "server.so": "0x00551e1e"},
        "ammo_factories": {"server.dll": "0x1029b1e0", "server.so": "0x00553ffc"},
        "ammo_model": images["server.so"].text(0x9022b8),
        "ammo_amount": 32,
        "reserve": 250,
        "duplicate_pickup_prefix": {
            "server.dll": {"entry": "0x10273d70", "before_conditional_extract": "0x10273ded", "conditional_extract": "0x102a9590"},
            "server.so": {"entry": "0x0055394e", "before_conditional_extract": "0x005539af", "conditional_extract": "0x0055d00a"},
            "extra_ammo_spawnflag": 4096,
            "status": "conversion and owned second Uzi implemented; conditional ammo gate tested on both binaries; full native pickup lifecycle pending",
        },
        "reload_phases": {
            "start_helpers": {"server.dll": "0x10274ac0", "server.so": "0x00553372"},
            "progress_helpers": {"server.dll": "0x10274870", "server.so": "0x005521fc"},
            "phase_seconds": 1.8,
            "animations": [10, 11],
            "paired_request": 12,
            "status": "native two-phase timeline tested with controlled engine/clock calls; server-authoritative local phase state machine implemented",
        },
        "bullet": {"native_id": 9, "local_id": 12, "damage_flags": "DMG_BULLET",
                   "skill_cvar": images["server.so"].text(struct.unpack('<I', images["server.so"].read(0xb18304, 4))[0])},
        "hud_dual_bit": 4,
        "respawn_variant": {"linux_entry": "0x005538ea", "base_helper": "0x0055b4c0",
                            "status": "native Linux wrapper executed with controlled factory/mode callbacks; local pickup CheckRespawn virtual dispatch and callback lifetime guards tested"},
        "split_drop": {"linux_entry": "0x00553c22", "windows_entry": "0x10275070",
                       "linux_player_caller": "0x004a41e2", "default_helper": "0x0055acac",
                       "status": "Linux split/caller and Windows clip prefix executed with controlled callbacks; generic server PackDrop integration retains original item, transfers left clip and half reserve; native world presentation/drop policy and live comparison pending"},
        "status": "server-authoritative weapon_uzi/weapon_uziakimbo, ammo, paired reload, pickup conversion and split drop implemented; native prediction, perk/gold selection, full world-drop lifecycle and live comparison pending",
    }
    result["m16_contract"] = {
        "entrypoints": {
            binary: {name: f"0x{struct.unpack('<I', images[binary].read(table + offset, 4))[0]:08x}"
                     for name, offset in entries}
            for binary, table, entries in (
                ("server.dll", 0x10423f6c, (("Spawn", 4), ("Precache", 12), ("GetItemInfo", 0x1e0),
                                          ("Deploy", 0x1e8), ("Holster", 0x1f0), ("PrimaryAttack", 0x25c),
                                          ("SecondaryAttack", 0x260), ("Reload", 0x268), ("WeaponIdle", 0x274))),
                ("server.so", 0xad5b08, (("Spawn", 4), ("Precache", 12), ("GetItemInfo", 0x1e4),
                                        ("Deploy", 0x1ec), ("Holster", 0x1f4), ("PrimaryAttack", 0x260),
                                        ("SecondaryAttack", 0x264), ("Reload", 0x26c), ("WeaponIdle", 0x278))))
        },
        "burst_helpers": {"server.dll": "0x101b26b0", "server.so": "0x003f2922"},
        "burst_shots": 3,
        "shot_interval": struct.unpack('<f', images["server.so"].read(0x8eed98, 4))[0],
        "grenade_skill_cvar": images["server.so"].text(struct.unpack('<I', images["server.so"].read(0xb183f4, 4))[0]),
        "status": "server-authoritative burst and loaded grenade implemented; native prediction, full projectile effects and live comparison pending",
    }
    result["m249_contract"] = {
        "entrypoints": {
            binary: {name: f"0x{struct.unpack('<I', images[binary].read(table + offset, 4))[0]:08x}"
                     for name, offset in entries}
            for binary, table, entries in (
                ("server.dll", 0x10424230, (("Spawn", 4), ("Precache", 12), ("GetItemInfo", 0x1e0),
                                          ("Deploy", 0x1e8), ("Holster", 0x1f0), ("PrimaryAttack", 0x25c),
                                          ("Reload", 0x268), ("WeaponIdle", 0x274))),
                ("server.so", 0xad5fc8, (("Spawn", 4), ("Precache", 12), ("GetItemInfo", 0x1e4),
                                        ("Deploy", 0x1ec), ("Holster", 0x1f4), ("PrimaryAttack", 0x260),
                                        ("Reload", 0x26c), ("WeaponIdle", 0x278))))
        },
        "staged_reload_helpers": {"server.dll": "0x101b3880", "server.so": "0x003f3f46"},
        "native_bullet_id": 3,
        "skill_cvar": images["server.dll"].text(struct.unpack('<I', images["server.dll"].read(0x104e3b2c, 4))[0]),
        "shot_delay": struct.unpack('<f', images["server.dll"].read(0x1042980c, 4))[0],
        "modern_bodypart_marker": images["server.so"].text(0x8f078c),
        "status": "server-authoritative weapon, alias, ammo and model mode implemented; prediction/replacement pipeline and live comparison pending",
    }
    result["sniper_contract"] = {
        "windows_vtable": "0x1043a510",
        "linux_vtable": "0x00ae4c7c",
        "entrypoints": {
            binary: {name: f"0x{struct.unpack('<I', images[binary].read(table + offset, 4))[0]:08x}"
                     for name, offset in entries}
            for binary, table, entries in (
                ("server.dll", 0x1043a510, (("Spawn", 4), ("Precache", 12), ("GetItemInfo", 0x1e0),
                                          ("Deploy", 0x1e8), ("Holster", 0x1f0), ("PrimaryAttack", 0x25c),
                                          ("SecondaryAttack", 0x260), ("Reload", 0x268), ("WeaponIdle", 0x274))),
                ("server.so", 0xae4c7c, (("Spawn", 4), ("Precache", 12), ("GetItemInfo", 0x1e4),
                                        ("Deploy", 0x1ec), ("Holster", 0x1f4), ("PrimaryAttack", 0x260),
                                        ("SecondaryAttack", 0x264), ("Reload", 0x26c), ("WeaponIdle", 0x278))))
        },
        "staged_reload_helpers": {"server.dll": "0x102410e0", "server.so": "0x004e88d6"},
        "ammo": images["server.dll"].text(0x103f92f0),
        "ammo_entity": images["server.dll"].text(0x103f8eec),
        "bullet_skill_cvar": images["server.dll"].text(
            struct.unpack('<I', images["server.dll"].read(0x104e3924, 4))[0]),
        "shot_delay": struct.unpack('<d', images["server.dll"].read(0x1043d3a8, 8))[0],
        "empty_reload_finish_start": struct.unpack('<d', images["server.dll"].read(0x1043d3b0, 8))[0],
        "empty_reload_attack_delay": struct.unpack('<d', images["server.dll"].read(0x10429838, 8))[0],
        "native_bullet_id": 4,
        "damage_flag": 1 << 24,
        "positive_override_extra_flag": 1 << 26,
        "status": "server-authoritative weapon/ammo implemented; prediction bridge, zoom permission and live comparison pending",
    }
    result["eagle_contract"] = {
        "windows_vtable": "0x104011e0",
        "linux_vtable": "0x00ac37ec",
        "windows_entrypoints": {
            name: f"0x{struct.unpack('<I', images['server.dll'].read(0x104011e0 + offset, 4))[0]:08x}"
            for name, offset in (("Spawn", 4), ("Precache", 0xc), ("GetItemInfo", 0x1e0),
                                 ("Deploy", 0x1e8), ("Holster", 0x1f0), ("PrimaryAttack", 0x25c),
                                 ("SecondaryAttack", 0x260), ("Reload", 0x268),
                                 ("WeaponIdle", 0x274), ("PredictionWriter", 0x298))
        },
        "linux_entrypoints": {
            name: f"0x{struct.unpack('<I', images['server.so'].read(0xac37ec + offset, 4))[0]:08x}"
            for name, offset in (("Spawn", 4), ("Precache", 0xc), ("GetItemInfo", 0x1e4),
                                 ("Deploy", 0x1ec), ("Holster", 0x1f4), ("PrimaryAttack", 0x260),
                                 ("SecondaryAttack", 0x264), ("Reload", 0x26c),
                                 ("WeaponIdle", 0x278), ("PredictionWriter", 0x29c))
        },
        "weapon_id": 27,
        "clip": 7,
        "slot": 1,
        "position": 2,
        "primary_ammo": images["server.dll"].text(0x103f92b8),
        "primary_carry": 36,
        "fast_moving_cone": struct.unpack('<f', images['server.dll'].read(0x1013b0be, 4))[0],
        "fast_autoaim_sine": struct.unpack('<f', images['server.dll'].read(0x1013b068, 4))[0],
        "prediction_fields": {"iuser1": "primary ammo index", "iuser2": "primary ammo reserve",
                              "iuser3": "laser installed flag", "m_fInZoom": "fast/less accurate firing mode, not visible laser enabled"},
        "weapon_mode_cvar": images["server.dll"].text(0x103f90c4),
        "spot": {
            "entity": images["server.dll"].text(0x10404a64),
            "sprite": images["server.dll"].text(0x10404a78),
            "windows_vtable": "0x10401044",
            "linux_vtable": "0x00ac3ab8",
            "windows_spawn": "0x1013ab00", "linux_spawn": "0x00346f9a",
            "windows_suspend": "0x1013ab90", "linux_suspend": "0x00347026",
            "windows_revive": "0x1013abd0", "linux_revive": "0x003467e2",
            "scale": struct.unpack('<f', images['server.dll'].read(0x1013ab2b, 4))[0],
            "object_caps": struct.unpack('<I', images['server.dll'].read(0x1011c5e1, 4))[0],
        },
        "bullet_contract": {
            "native_enum": 6,
            "damage_source": images["server.dll"].text(struct.unpack('<I', images['server.dll'].read(0x104e394c, 4))[0]),
            "damage_divisor": struct.unpack('<f', images['server.dll'].read(0x103f2f48, 4))[0],
            "damage_multiplier": 2,
            "windows_dispatch": "0x1011efa5",
        },
        "status": "server-authoritative weapon_eagle factory, attacks/reload, laser tracking and save fields implemented; native local prediction bridge, full shared bullet/animation/reload hooks and live comparison pending",
    }
    result["player_reload_contract"] = {
        "windows_entrypoint": "0x101fe470",
        "linux_entrypoint": "0x0049c50c",
        "player_anim_id": 6,
        "activity": 32,
        "windows_prefixes": [images['server.dll'].text(address) for address in (0x104333d0, 0x104333e0)],
        "linux_prefixes": [images['server.so'].text(address) for address in (0x8f7147, 0x8f7156)],
        "preserved_activities": [index + 6 for index in range(45)
                                 if struct.unpack('<I', images['server.dll'].read(
                                     0x101ff030 + 4 * images['server.dll'].read(0x101ff038 + index, 1)[0], 4))[0] == 0x101fe5e1],
        "native_weapon_specific_reload_branch_id": 17,
        "status": "generic reload pose, retention during movement and Eagle call implemented; native weapon-specific branches and full player animation/prediction parity pending",
    }
    result["python_control_contract"] = {
        "windows_vtable": "0x10434cac",
        "linux_vtable": "0x00adf8dc",
        "entrypoints": {
            name: f"0x{struct.unpack('<I', images['server.dll'].read(0x10434cac + offset, 4))[0]:08x}"
            for name, offset in (("PrimaryAttack", 0x25c), ("Deploy", 0x1e8), ("Holster", 0x1f0),
                                 ("SecondaryAttack", 0x260), ("Reload", 0x268), ("WeaponIdle", 0x274))
        },
        "linux_entrypoints": {
            name: f"0x{struct.unpack('<I', images['server.so'].read(0xadf8dc + offset, 4))[0]:08x}"
            for name, offset in (("PrimaryAttack", 0x260), ("Deploy", 0x1ec), ("Holster", 0x1f4),
                                 ("SecondaryAttack", 0x264), ("Reload", 0x26c), ("WeaponIdle", 0x278))
        },
        "secondary_delay": struct.unpack('<d', images['server.dll'].read(0x103f2eb8, 8))[0],
        "holster_delay": struct.unpack('<d', images['server.dll'].read(0x104af578, 8))[0],
        "reload_seconds": struct.unpack('<f', images['server.dll'].read(0x10228898, 4))[0],
        "reload_sound_delay": struct.unpack('<f', images['server.dll'].read(0x1022893f, 4))[0],
        "reload_event": images['server.dll'].text(0x10435a1c),
        "reload_pose_helper": "0x102aa980",
        "models": {
            binary: {name: images[binary].text(address) for name, address in layout}
            for binary, layout in (
                ("server.dll", (("world", 0x1043586c), ("classic_world", 0x10435850),
                                ("view", 0x104358b8), ("classic_view", 0x10435880),
                                ("player", 0x104358cc), ("classic_player", 0x1043589c))),
                ("server.so", (("world", 0x8f85e0), ("classic_world", 0x8f85c5),
                               ("view", 0x8f8627), ("classic_view", 0x8f85f1),
                               ("player", 0x8f8638), ("classic_player", 0x8f860c))))
        },
        "primary_delay": struct.unpack('<d', images['server.dll'].read(0x103f2ed0, 8))[0],
        "fire_event": images['server.dll'].text(0x10435a08),
        "primary_cones": {
            name: struct.unpack('<f', images['server.dll'].read(address, 4))[0]
            for name, address in (("moving", 0x102285c2), ("standing", 0x102285aa), ("crouched", 0x10228585))
        },
        "linux_primary_cones": {
            name: struct.unpack('<f', images['server.so'].read(address, 4))[0]
            for name, address in (("moving", 0x8d0c8c), ("standing", 0x8d0c88), ("crouched", 0x8d0c84))
        },
        "primary_weapon_volume": struct.unpack('<I', images['server.dll'].read(0x102283d3, 4))[0],
        "native_bullet_enum": images['server.dll'].read(0x10228615, 1)[0],
        "damage_override": {
            "windows_capture": "0x1022816c", "linux_capture": "0x004b4e40",
            "windows_conversion": "0x102285ff", "linux_conversion": "0x004b555a",
            "source": "entvars.dmg at Spawn", "conversion": "float to int, truncation toward zero",
            "local_validation": "finite positive representable integer or zero/default skill damage",
            "save_type": "FIELD_FLOAT, local save format only",
        },
        "status": "server control/primary/idle, map damage override capture/local save, classic model selection and successful reload pose/delayed event implemented; local event includes owner because native prediction bridge is absent; full shared bullet/damage, classic controller/HUD and live parity pending",
    }
    result["python_control_contract"]["idle_literals"] = {}
    for binary, layout in (
            ("server.dll", (("threshold1", 0x103f2ea8, 'd'), ("threshold2", 0x103f2e58, 'f'),
                            ("threshold3", 0x103f9ec0, 'd'), ("short_base", 0x10439fb0, 'd'),
                            ("long_base", 0x10439fc0, 'd'), ("scale1", 0x103dd524, 'f'),
                            ("scale2", 0x10413ac8, 'd'), ("scale3", 0x104055b8, 'd'),
                            ("scale4", 0x104055c0, 'd'))),
            ("server.so", (("threshold1", 0x8d22a0, 'd'), ("threshold2", 0x89551c, 'f'),
                           ("threshold3", 0x8d3898, 'd'), ("short_base", 0x8f87e8, 'd'),
                           ("long_base", 0x8f87f0, 'd'), ("scale1", 0x887034, 'f'),
                           ("scale2", 0x89b1ac, 'f'), ("scale3", 0x8a719c, 'f'),
                           ("scale4", 0x8d1de0, 'f')))):
        result["python_control_contract"]["idle_literals"][binary] = {
            name: struct.unpack('<' + kind, images[binary].read(address, struct.calcsize(kind)))[0]
            for name, address, kind in layout
        }
    result["multidamage_contract"] = {
        "entrypoints": {
            "server.dll": {"clear": "0x102abbe0", "apply": "0x102abc00", "add": "0x102abc30"},
            "server.so": {"clear": "0x0055eafe", "apply": "0x0055eb28", "add": "0x0055eb76"},
        },
        "native_accumulator_layout": ["entity pointer", "float amount", "integer flags"],
        "native_apply_consumes_state": False,
        "native_flags_union_before_target_switch": True,
        "native_switch_flush_attacker": "inflictor",
        "status": "normal clear/merge/switch/repeat-apply behavior preserved; local EHANDLE sidecar guards removed, free, kill-marked, serial-reused and private-replaced targets, including incoming target deletion during prior-target flush; general nested-damage isolation, NPC impact and shooter lifetime remain pending; player impact guard recorded separately",
    }
    result["player_bullet_impact_contract"] = {
        "entrypoints": {
            "server.dll": {"target_lookup": "0x1011ec18", "explicit_trace_call": "0x1011ed09", "explicit_sound_call": "0x1011ed3f"},
            "server.so": {"target_lookup": "0x00327b5e", "explicit_trace_call": "0x00327c6f", "explicit_sound_call": "0x00327d12"},
        },
        "null_hit_world_lookup": True,
        "local_guard": "capture edict serial/private identity before TraceAttack; validate before impact sound and again before decal; reject trace hit replacement",
        "status": "player invalid-target/impact callback hardening implemented independently; valid local sound/decal behavior preserved, not full native effect parity; NPC, shooter/attacker lifetime and internal sound callbacks remain pending",
    }
    result["pistol_damage_contract"] = {
        "windows_flags_entry": "0x1011ec3d", "linux_flags_entry": "0x00327b7a",
        "windows_monster_branch": "0x1011ec92", "linux_monster_branch": "0x00328ad5",
        "maximum_health_field": images['server.dll'].text(struct.unpack('<I', images['server.dll'].read(0x104e7d14, 4))[0]),
        "windows_maximum_health_offset": struct.unpack('<I', images['server.dll'].read(0x104e7d18, 4))[0],
        "native_pistol_bullet_ids": [5, 6],
        "native_light_bullet_ids": [1, 2],
        "native_buckshot_bullet_id": 7,
        "buckshot_extra_damage_flag": struct.unpack('<I', images['server.dll'].read(0x1011ef8f, 4))[0] & ~2,
        "buckshot_skill_cvars": {
            binary: images[binary].text(struct.unpack('<I', images[binary].read(address, 4))[0])
            for binary, address in (("server.dll", 0x104e3988), ("server.so", 0xb183e0))
        },
        "light_bullet_skill_cvars": {
            binary: [images[binary].text(struct.unpack('<I', images[binary].read(address, 4))[0])
                     for address in addresses]
            for binary, addresses in (("server.dll", (0x104e3938, 0x104e3960)),
                                      ("server.so", (0xb18430, 0xb18408)))
        },
        "positive_override_only": True,
        "monster_gib_comparison": "damage >= captured integer maximum health",
        "nonmonster_gib": "never",
        "status": "positive player override gate and 9mm/MP5/revolver/Eagle/buckshot explicit-damage gib flags implemented; buckshot default and override preserve native extra damage flag; max-health snapshot initialized and existing save field reused; remaining bullet families and full hitgroup/penetration/effect parity pending",
    }
    result["medkit_contract"] = {
        "weapon_factory": f"0x{names['server.dll']['weapon_medkit']:08x}",
        "ammo_factory": f"0x{names['server.dll']['ammo_medkit']:08x}",
        "weapon_vtable": "0x10428fd0",
        "entrypoints": {
            name: f"0x{struct.unpack('<I', images['server.dll'].read(0x10428fd0 + offset, 4))[0]:08x}"
            for name, offset in (("Spawn", 4), ("Precache", 0xc), ("AddToPlayer", 0x1d0),
                                 ("Deploy", 0x1e8), ("Holster", 0x1f0),
                                 ("GetItemInfo", 0x1e0), ("PrimaryAttack", 0x25c),
                                 ("SecondaryAttack", 0x260), ("WeaponIdle", 0x274))
        },
        "ammo_name": images["server.dll"].text(0x10429290),
        "ammo_entity": images["server.dll"].text(0x1042937c),
        "world_models": [images["server.dll"].text(address) for address in (0x10429298, 0x104292b8)],
        "skill_cvar": images["server.dll"].text(struct.unpack('<I', images["server.dll"].read(0x104e38d4, 4))[0]),
        "skill_default": images["server.dll"].text(struct.unpack('<I', images["server.dll"].read(0x104e38d8, 4))[0]),
        "points_cvar": images["server.dll"].text(0x103f91e0),
        "primary_range": struct.unpack('<f', images["server.dll"].read(0x103f2fb8, 4))[0],
        "regeneration_rates": [struct.unpack('<f', images["server.dll"].read(address, 4))[0]
                               for address in (0x103eb1d4, 0x103f9ea8)],
        "regeneration_threshold": struct.unpack('<f', images["server.dll"].read(0x103f2e90, 4))[0],
        "points_per_health": struct.unpack('<f', images["server.dll"].read(0x103f2e4c, 4))[0],
        "self_heal_ratio": struct.unpack('<f', images["server.dll"].read(0x103eb1c0, 4))[0],
        "spawn_disable_default": images["server.dll"].text(struct.unpack('<I', images["server.dll"].read(0x104e2b40, 4))[0]),
        "player_revive": {
            name: f"0x{struct.unpack('<I', images['server.dll'].read(0x103faef0 + offset, 4))[0]:08x}"
            for name, offset in (("eligibility", 0x164), ("schedule", 0x16c),
                                 ("completion", 0x1cc), ("restore_life", 0x350))
        },
        "status": "primary/ammo/regen, player and persistent bloody NPC secondary revival, death drop policy subsets implemented; NPC special-state parity, poison, death world-model parity and prediction pending",
    }
    result["medkit_contract"]["player_revive"].update({
        "range": struct.unpack('<f', images["server.dll"].read(0x103f2fa4, 4))[0],
        "search_radius": 64,
        "charge_seconds": struct.unpack('<f', images["server.dll"].read(0x103f2f10, 4))[0],
        "delay_seconds": struct.unpack('<f', images["server.dll"].read(0x103eb1d4, 4))[0],
        "health_fraction": struct.unpack('<f', images["server.dll"].read(0x103eb1d4, 4))[0],
    })
    result["medkit_contract"]["monster_revive"] = {
        "generic_vtable": "0x10417c1c",
        "scientist_vtable": "0x10438334",
        **{
            name: f"0x{struct.unpack('<I', images['server.dll'].read(0x10438334 + offset, 4))[0]:08x}"
            for name, offset in (("eligibility", 0x164), ("fade_delay", 0x168),
                                 ("schedule", 0x16c), ("completion", 0x1cc))
        },
        "blood_color_field_i386": "0x470",
        "health_fraction": struct.unpack('<d', images["server.dll"].read(0x103eb1f8, 8))[0],
        "delay_seconds": struct.unpack('<f', images["server.dll"].read(0x103eb1d4, 4))[0],
        "timeout_seconds": struct.unpack('<f', images["server.dll"].read(0x103f2f88, 4))[0],
        "not_revivable_field_i386": "0x604",
        "eligibility_key": images["server.dll"].text(0x1042b0cc),
        "eligibility_key_handler": "0x101c8fa7",
        "status": "non-player bloody persistent corpse revival and map no-revive gate implemented; maker/cinematic/boss special state and push-apart parity pending",
    }
    result["medkit_contract"]["forgiveness"] = {
        "entrypoint": "0x101c5beb",
        "required_memory_bit": 1,
        "cleared_memory_bits": [1, 4],
        "saved_fields": {
            images["server.dll"].text(struct.unpack('<I', images["server.dll"].read(address + 4, 4))[0]): {
                "offset_i386": hex(struct.unpack('<I', images["server.dll"].read(address + 8, 4))[0]),
                "count": struct.unpack('<I', images["server.dll"].read(address + 12, 4))[0],
            }
            for address in (0x104e7bd0, 0x104e7bf0, 0x104e7d00)
        },
        "status": "provocation memory and enemy-handle cleanup implemented; this is not poison/time-based damage cleanup",
    }
    result["death_inventory_contract"] = {
        "pack": "0x101fbf10",
        "weapon_rule": "0x101e12f0",
        "ammo_rule": "0x101e1370",
        "weapon_transfer": "0x1021cd80",
        "ammo_transfer": "0x1021cee0",
        "once_wrapper": "0x10202ce0",
        "cvars": {
            images["server.dll"].text(struct.unpack('<I', images["server.dll"].read(address, 4))[0]):
            images["server.dll"].text(struct.unpack('<I', images["server.dll"].read(address + 4, 4))[0])
            for address in (0x104e2c2c, 0x104e2ed4)
        },
        "modes": {"0": "none", "1": "active weapon and its reserves", "2": "all weapons and positive reserves"},
        "active_exclusion_flag": 128,
        "status": "co-op policy/retention implemented using local weaponbox; native per-player override and active world-drop presentation pending",
    }
    result["vital_item_contract"] = {
        "cap_key": images["server.dll"].text(0x104246e4),
        "health_vtable": "0x10424544",
        "battery_vtable": "0x10424928",
        "health_touch": f"0x{struct.unpack('<I', images['server.dll'].read(0x10424544 + 0x19c, 4))[0]:08x}",
        "battery_touch": f"0x{struct.unpack('<I', images['server.dll'].read(0x10424928 + 0x19c, 4))[0]:08x}",
        "cap_keyvalue": f"0x{struct.unpack('<I', images['server.dll'].read(0x10424544 + 0x10, 4))[0]:08x}",
        "health_models": [images["server.dll"].text(address) for address in (0x10424710, 0x104246f0)],
        "battery_models": [images["server.dll"].text(address) for address in (0x10424ae8, 0x10424ac8)],
        "amount_entvars_offset_i386": "0x160",
        "status": "nonnegative pickup amount/cap and custom model subset implemented; negative grants/full item flags and classic controller pending",
    }
    for name, address in (("player_record_names", 0x104e0d40), ("server_record_names", 0x104e0e08)):
        entries = []
        for index in range(64):
            pointer = struct.unpack("<I", images["server.dll"].read(address + index * 4, 4))[0]
            if not pointer:
                break
            entries.append(images["server.dll"].text(pointer))
        else:
            raise ValueError(f"Unterminated map config name table: {name}")
        result["map_config_contract"][name] = entries
    result["maprule_contracts"] = [
        {
            "entity": name,
            "factory": f"0x{names['server.dll'][name]:08x}",
            "windows_vtable": f"0x{table:08x}",
            "entrypoints": {
                method: f"0x{struct.unpack('<I', images['server.dll'].read(table + offset, 4))[0]:08x}"
                for method, offset in (("Spawn", 4), ("KeyValue", 0x10), ("Use", 0x104))
            },
            "status": "contract verified; basic runtime subset",
        }
        for name, table in (("game_score", 0x10427714), ("game_end", 0x104278bc),
                            ("game_text", 0x10427a5c), ("game_team_master", 0x10427cbc),
                            ("game_team_set", 0x10427e78), ("game_zone_player", 0x10428018),
                            ("game_player_hurt", 0x10428200), ("game_counter", 0x104286e0),
                            ("game_counter_set", 0x10428880), ("game_player_team", 0x10428c10))
    ]
    result["world_contract"] = {
        "minimum": struct.unpack("<f", images["server.dll"].read(0x103f9f6c, 4))[0],
        "maximum": struct.unpack("<f", images["server.dll"].read(0x103f9f4c, 4))[0],
        "source": "server.dll 0x100fe1a0: player virtual +0xd4",
    }
    result["wire_writers"] = {}
    ranges = {
        "CurWeapon": (0x102026E0, 0x10202740),
        "CurWeaponClear": (0x10202750, 0x102027A7),
        "WeapPickup": (0x102A9910, 0x102A9995),
        "WeaponList": (0x10202560, 0x102026D5),
        "SecondaryClipDefault": (0x102A9320, 0x102A9385),
        "ResetHUD": (0x101FD120, 0x101FD182),
        "InitHUD": (0x101FD190, 0x101FD1FA),
        "HUDLifecycle": (0x101FC530, 0x101FC5BB),
        "ScoreInfo": (0x101FD630, 0x101FD7F8),
        "ScoreInfoClear": (0x101FD200, 0x101FD335),
        "UpdateClientData": (0x1012C380, 0x1012C66B),
        "ObserverFOVReset": (0x1020861A, 0x1020867A),
        "PlayerSpawn": (0x101F7D60, 0x101F8788),
        "ObserverExit": (0x10207950, 0x10207DC7),
        "PlayerKilledHealth": (0x101FB779, 0x101FB79A),
        "EnableControl": (0x102022A0, 0x102022C4),
        "DispatchSpawn": (0x100FC1B0, 0x100FC253),
        "PlayerVtableInit": (0x10137577, 0x10137587),
        "GameRulesFactory": (0x101736A0, 0x10173724),
        "GameRulesInstall": (0x102A5126, 0x102A513D),
        "RespawnDelayRead": (0x102001B0, 0x10200229),
        "RespawnDelayProperty": (0x10304D34, 0x10304D4B),
        "KilledRespawnPenaltyClamp": (0x101FB808, 0x101FB81E),
        "DeathRespawnReady": (0x10202FBD, 0x1020300E),
        "DeathRespawnDeadline": (0x10203018, 0x10203088),
        "DeathCameraDeadline": (0x10203154, 0x1020319B),
        "DeathRespawnInputAndSpawn": (0x102034EC, 0x10203564),
        "DeathRespawnCountdown": (0x102030D8, 0x10203154),
        "DeathRespawnReadyMessage": (0x102034C2, 0x102034EC),
        "CountdownRoundingPositive": (0x1039D9E2, 0x1039DA3D),
        "KilledDeathTime": (0x101FBAFA, 0x101FBB07),
        "DeathTimeProperty": (0x10304D1D, 0x10304D34),
        "RulesSpawnEquip": (0x101E01B0, 0x101E0239),
        "RulesSpawnDefault": (0x101E0239, 0x101E0289),
        "LoadoutEmptyList": (0x10118AE0, 0x10118B32),
        "LoadoutRepeatedAmmo": (0x10118A60, 0x10118AD3),
        "LoadoutItemDispatch": (0x10119593, 0x101195BE),
        "MapConfigLoadContext": (0x1012DC00, 0x1012DCCC),
        "MapConfigDefaultSettings": (0x1012DCD0, 0x1012DD5A),
        "MapConfigReadRecords": (0x101188C0, 0x10118A14),
        "MapConfigParseRecord": (0x101186B0, 0x101188AD),
        "MapConfigClassifyRecord": (0x101184D7, 0x101185D1),
        "MapConfigInitOrder": (0x101DF01D, 0x101DF0BE),
        "MapServerSettings": (0x101195E0, 0x1011AACD),
        "MapSkillSettings": (0x1011AAF0, 0x1011AC87),
        "MapSkillLoader": (0x1012D980, 0x1012DA61),
        "GlobalSkillLoader": (0x1012DA70, 0x1012DB54),
        "ClassicModeAccessor": (0x10339B50, 0x10339BC1),
        "ClassicModeActive": (0x10101FE0, 0x10101FE8),
        "NoSuitScoreInfo": (0x101FD500, 0x101FD61A),
        "BatteryTouch": (0x101C7720, 0x101C78D9),
        "PlayerTakeArmor": (0x101FAE20, 0x101FAE4D),
        "MonsterTakeArmor": (0x10120C10, 0x10120C49),
        "EntityTakeArmor": (0x100FE080, 0x100FE124),
        "ArmorChargerDeny": (0x102A1FD0, 0x102A2063),
        "ArmorChargerGrant": (0x102A0000, 0x102A0028),
        "ArmorChargerCapacity": (0x102A21B0, 0x102A21B9),
        "VitalItemKeyValue": (0x101C74C0, 0x101C7523),
        "HealthKitTouch": (0x101C7530, 0x101C7658),
        "EntityTakeHealth": (0x100FDF90, 0x100FE080),
        "ItemPickupDispatch": (0x101B0BF0, 0x101B0D05),
        "HealthKitPrecache": (0x101C7B10, 0x101C7B5F),
        "BatteryPrecache": (0x101C7BF0, 0x101C7C3F),
        "MedkitFactory": (0x101C6B80, 0x101C6C22),
        "WeaponDataWindows": (0x1012d200, 0x1012d3ae),
        "MedkitSpawn": (0x101C5710, 0x101C5774),
        "MedkitItemInfo": (0x101C5840, 0x101C58BD),
        "MedkitAmmoFactory": (0x101C6C30, 0x101C6CD8),
        "MedkitPrimary": (0x101c5990, 0x101c5f90),
        "MedkitDeploy": (0x101c64e0, 0x101c6545),
        "MedkitHolster": (0x101c6550, 0x101c65c9),
        "MedkitSecondary": (0x101c5f90, 0x101c64e0),
        "MedkitRegenerate": (0x101c6650, 0x101c6750),
        "MedkitAmmoModel": (0x101c7420, 0x101c7437),
        "MedkitReviveTarget": (0x101c6750, 0x101c6a84),
        "DeathDropWeaponRule": (0x101e12f0, 0x101e1370),
        "DeathDropAmmoRule": (0x101e1370, 0x101e13f0),
        "DeathDropPack": (0x101fbf10, 0x101fc1bb),
        "DeathDropWeaponTransfer": (0x1021cd80, 0x1021ce94),
        "DeathDropAmmoTransfer": (0x1021cea0, 0x1021d006),
        "DeathDropOnce": (0x10202ce0, 0x10202da0),
        "PlayerReviveEligibility": (0x10205c70, 0x10205ca3),
        "MonsterReviveEligibility": (0x101dc260, 0x101dc29d),
        "MonsterReviveComplete": (0x101ca800, 0x101ca8cb),
        "MonsterReviveKeyValue": (0x101c8fa7, 0x101c8fe8),
        "MedkitForgiveness": (0x101c5beb, 0x101c5e83),
        "MonsterScientistFactory": (0x1023b0b0, 0x1023b13e),
        "MonsterGenericFactory": (0x1017a8f0, 0x1017a9b8),
        "MonsterReviveEligibility": (0x101dc230, 0x101dc258),
        "ReviveSchedule": (0x101dc2d0, 0x101dc30e),
        "ReviveSpaceThink": (0x101ca420, 0x101ca800),
        "PlayerReviveComplete": (0x101f8830, 0x101f88af),
        "PlayerReviveLife": (0x101f8b80, 0x101f8ef0),
        "LoadoutAliases": (0x10118D86, 0x10118E02),
        "LoadoutPlayerStats": (0x1011903C, 0x101191CA),
        "LoadoutUnknownItem": (0x10119496, 0x1011955A),
        "GiveNamedItemCreate": (0x10201FDB, 0x10202099),
        "GiveNamedItemTouch": (0x102020DB, 0x1020216B),
        "RemoveAllItems": (0x101FC210, 0x101FC3EC),
        "StripFactory": (0x1021DDF0, 0x1021DE6A),
        "StripKeyValue": (0x102205D0, 0x102206D4),
        "StripUse": (0x1021DA10, 0x1021DB1A),
        "StripAllItems": (0x1021DB20, 0x1021DB75),
        "StripSelective": (0x1021DB75, 0x1021DDE7),
        "PistolFactory": (0x1018BA40, 0x1018BB30),
        "NativeItemDrop": (0x102A8F40, 0x102A8F80),
        "RemovePlayerItem": (0x10200800, 0x102009B9),
        "StripTokenizer": (0x1026C0C0, 0x1026C1BA),
        "BoundedStringCopy": (0x100D8920, 0x100D898F),
        "ItemClassname": (0x1011C410, 0x1011C42B),
        "EquipKeyValue": (0x101C48F0, 0x101C49F3),
        "EquipTouch": (0x101C4A00, 0x101C4A3B),
        "EquipUseDispatch": (0x101C4A40, 0x101C4B3D),
        "EquipUseSingle": (0x101C4C12, 0x101C4C22),
        "EquipPlayer": (0x101C4E60, 0x101C4F4F),
        "ClientKill": (0x10126500, 0x101265C3),
        "PlayerIsAlive": (0x10138160, 0x10138191),
        "ScoreUse": (0x101C2F70, 0x101C2FE0),
        "ScoreKeyValue": (0x101C2FE0, 0x101C304F),
        "EndUse": (0x101C30E0, 0x101C310C),
        "TextUse": (0x101C31A0, 0x101C3381),
        "TextChannelKey": (0x101C3390, 0x101C3444),
        "TeamMasterUse": (0x101C3990, 0x101C3A82),
        "TeamMasterQueries": (0x101C3A90, 0x101C3B50),
        "TeamSetUse": (0x101C3BE0, 0x101C3C49),
        "PlayerHurtUse": (0x101C40D0, 0x101C4177),
        "CounterSpawn": (0x101C4610, 0x101C466C),
        "CounterUse": (0x101C4670, 0x101C4760),
        "CounterSetUse": (0x101C4800, 0x101C4858),
        "PlayerTeamUse": (0x101C5170, 0x101C528E),
        "ZoneUse": (0x101C3E40, 0x101C3F92),
        "ZoneIteration": (0x1026DDE0, 0x1026DF79),
        "ZonePlayerCallback": (0x101C7AB0, 0x101C7B0E),
        "EntityIsInWorld": (0x100FE1A0, 0x100FE1E5),
        "TeamsMatch": (0x1026A960, 0x1026A999),
        "CaseInsensitiveCompare": (0x103A635C, 0x103A6395),
        "ClientPrint": (0x1026B260, 0x1026B2F9),
        "PlayerRestore": (0x101FBCA0, 0x101FBF00),
        "DispatchRestoreCalls": (0x100FC8C7, 0x100FC8F2),
        "GameRulesVtableInit": (0x101DED62, 0x101DED68),
        "GameRulesModeQueries": (0x101DF790, 0x101DF7CD),
        "GameRulesFallDamage": (0x101E00D0, 0x101E0147),
        "GameRulesDamagePermission": (0x101E0150, 0x101E01A9),
        "GameRulesRelationship": (0x101E13F0, 0x101E1438),
        "EntityIsBSPModel": (0x100FB090, 0x100FB0DA),
        "PlayerClassify": (0x101FE460, 0x101FE470),
        "MonsterRelationship": (0x101C89A0, 0x101C8A25),
        "PythonSecondaryWindows": (0x10228790, 0x102287a6),
        "PlayerBulletExplicitFlagsWindows": (0x1011ec3d, 0x1011ed0b),
        "PythonSpawnPrecacheWindows": (0x10228100, 0x1022829b),
        "PythonPostReloadWindows": (0x102aa980, 0x102aaa26),
        "PythonPrimaryWindows": (0x10228360, 0x10228784),
        "PythonConeSelectorWindows": (0x102a9e60, 0x102a9f5b),
        "PythonDeployWindows": (0x102287b0, 0x10228808),
        "PythonHolsterWindows": (0x10228810, 0x1022888e),
        "PythonReloadWindows": (0x10228890, 0x1022895b),
        "PythonIdleWindows": (0x10228960, 0x10228b5a),
        "EaglePredictionWindows": (0x1013bf20, 0x1013bf75),
        "EaglePrimaryWindows": (0x1013adf0, 0x1013b3e5),
        "EagleReloadWindows": (0x1013b860, 0x1013b985),
        "EagleIdleWindows": (0x1013b990, 0x1013bc97),
        "EagleHolsterWindows": (0x1013b780, 0x1013b858),
        "EagleBulletDamageWindows": (0x1011ef98, 0x1011efbe),
        "PlayerReloadSelectionWindows": (0x101fe5c0, 0x101fe5ec),
        "PlayerReloadSequenceWindows": (0x101fe856, 0x101fe998),
        "PlayerReloadRetentionWindows": (0x101fec84, 0x101fecc4),
        "EagleSecondaryWindows": (0x1013b3f0, 0x1013b6c1),
        "EagleDeployWindows": (0x1013b6d0, 0x1013b773),
        "EagleSpotSpawnWindows": (0x1013ab00, 0x1013ab80),
        "EagleSpotSuspendWindows": (0x1013ab90, 0x1013abbf),
        "EagleSpotReviveWindows": (0x1013abd0, 0x1013abe5),
    }
    for contract in result["maprule_contracts"]:
        address = int(contract["factory"], 16)
        ranges["RuleFactory_" + contract["entity"]] = (address, address + 0x90)
    result["map_config_contract"]["ammo_dispatch"] = []
    for command, name, amount, maximum, start, end in (
            (0x103f8e34, 0x103f92b4, 17, 250, 0x10118e14, 0x10118e29),
            (0x103f8e68, 0x103f92b4, 200, 250, 0x10118e6c, 0x10118e84),
            (0x103f8e74, 0x103f92b8, 6, 36, 0x10118e9b, 0x10118ead),
            (0x103f8e80, 0x103f92bc, 12, 125, 0x10118ec4, 0x10118ed6),
            (0x103f8ebc, 0x103f92c8, 5, 50, 0x10118eed, 0x10118eff),
            (0x103f8e90, 0x103f92d0, 200, 600, 0x10118f16, 0x10118f2e),
            (0x103f8e9c, 0x103f92d4, 2, 10, 0x1011955a, 0x1011956c),
            (0x103f8ecc, 0x103f92e0, 1, 5, 0x10118f71, 0x10118f83),
            (0x103f8edc, 0x103f92e8, 20, 100, 0x10118f9a, 0x10118fac),
            (0x103f8eec, 0x103f92f0, 5, 15, 0x10118fc3, 0x10118fd5),
            (0x103f8ef8, 0x103f92f8, 1, 30, 0x10118fec, 0x10118ffe)):
        entry = "LoadoutAmmo_" + images["server.dll"].text(command).lower()
        ranges[entry] = (start, end)
        result["map_config_contract"]["ammo_dispatch"].append({
            "command": images["server.dll"].text(command),
            "ammo": images["server.dll"].text(name),
            "amount": amount, "maximum": maximum, "evidence": entry,
        })
    result["map_config_contract"]["ammo_dispatch"].append({
        "command": images["server.dll"].text(0x103f8e40),
        "ammo": images["server.dll"].text(0x103f92b4),
        "amount": 30, "classic_amount": 50, "maximum": 250, "evidence": "LoadoutAmmo9mmArMode",
    })
    ranges["LoadoutAmmo9mmArMode"] = (0x1011956e, 0x10119593)
    for name, (start, end) in ranges.items():
        listing = run("llvm-objdump", "-d", "--no-show-raw-insn",
                      f"--start-address={start:#x}", f"--stop-address={end:#x}", reference / "server.dll")
        result["wire_writers"][name] = {
            "address": f"0x{start:08x}",
            "instructions": [f"0x{address}: {operation.strip()}" for address, operation in
                             re.findall(r"^\s*([0-9a-f]+):\s+([^\n]+)", listing, re.M)],
        }
    server_strings = {}
    for operation in result["wire_writers"]["MapServerSettings"]["instructions"]:
        match = re.search(r"pushl\s+\$(0x[0-9a-f]+)", operation)
        if match and 0x10300000 <= int(match[1], 16) < 0x104f0000:
            try:
                value = images["server.dll"].text(int(match[1], 16))
            except (UnicodeDecodeError, ValueError):
                continue
            server_strings[value] = match[1]
    result["map_config_contract"]["server_writer_strings"] = server_strings
    for name, start, stop in (("UpdateClientDataLinux", 0x30a414, 0x30a874),
                              ("WeaponDataLinux", 0x30a1f0, 0x30a414),
                              ("PythonSecondaryLinux", 0x4b5036, 0x4b5064),
                              ("PlayerBulletExplicitFlagsLinux", 0x327b7a, 0x327c71),
                              ("PlayerBulletMonsterFlagsLinux", 0x328ad5, 0x328afd),
                              ("PythonSpawnPrecacheLinux", 0x4b4dba, 0x4b5036),
                              ("PythonPrimaryLinux", 0x4b530e, 0x4b5762),
                              ("PythonHolsterLinux", 0x4b5064, 0x4b50f6),
                              ("PythonReloadLinux", 0x4b5762, 0x4b5878),
                              ("PythonIdleLinux", 0x4b50f6, 0x4b530e),
                              ("EaglePredictionLinux", 0x346802, 0x346858),
                              ("EaglePrimaryLinux", 0x347338, 0x347a08),
                              ("EagleReloadLinux", 0x347a08, 0x347baa),
                              ("PlayerReloadSelectionLinux", 0x49ccd8, 0x49cd07),
                              ("PlayerReloadSequenceLinux", 0x49d350, 0x49d4a6),
                              ("EagleSpotSpawnLinux", 0x346f9a, 0x347026),
                              ("EagleSpotSuspendLinux", 0x347026, 0x34706a),
                              ("EagleSpotReviveLinux", 0x3467e2, 0x346802)):
        listing = run("llvm-objdump", "-d", "--no-show-raw-insn",
                      f"--start-address={start:#x}", f"--stop-address={stop:#x}", reference / "server.so")
        result["wire_writers"][name] = {
            "address": f"0x{start:08x}",
            "instructions": [f"0x{address}: {operation.strip()}" for address, operation in
                             re.findall(r"^\s*([0-9a-f]+):\s+([^\n]+)", listing, re.M)],
        }
    return result


def main():
    root = Path(__file__).resolve().parent.parent
    source = root / "hlsdk-portable"
    if not source.is_dir():
        source = root / "3rdparty/hlsdk-portable"
    parser = argparse.ArgumentParser(description="Inventory the pinned Sven server references without executing them")
    parser.add_argument("--reference-dir", type=Path, default=root / "steam-refs/sven")
    parser.add_argument("--hlsdk-dir", type=Path, default=source)
    parser.add_argument("--output", type=Path,
                        default=root / "Documentation/development/sven-server/reference-inventory.json")
    arguments = parser.parse_args()
    result = inventory(arguments.reference_dir, arguments.hlsdk_dir)
    arguments.output.parent.mkdir(parents=True, exist_ok=True)
    arguments.output.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n")
    print(f"{len(result['entities'])} entity candidates, {len(result['messages'])} message registrations, "
          f"{len(result['callbacks'])} DLL callbacks: {arguments.output}")


if __name__ == "__main__":
    main()
