from pathlib import Path
import importlib.util
import shutil
import subprocess
import tempfile
import unittest
import test_sven_server_shock_arcs_native as arcs_native

from test_sven_server_foundations import ROOT, SOURCE, function


class ShockWeapon(unittest.TestCase):
    def test_registration_waits_for_complete_weapon(self):
        source = (SOURCE / "dlls/sven_shockrifle.cpp").read_text()
        self.assertNotIn("LINK_ENTITY_TO_CLASS", source)
        self.assertIn("sven_shockrifle.cpp", (SOURCE / "dlls/CMakeLists.txt").read_text())
        player = (SOURCE / "dlls/player.cpp").read_text()
        for name, length in (("SRPrimed", 5), ("SRPrimedOff", 1)):
            self.assertIn(f'REG_USER_MSG( "{name}", {length} )', player)

    @unittest.skipUnless(shutil.which("clang++"), "clang++ required")
    def test_actual_core_charge_metadata_holster_and_callback_lifetimes(self):
        self.compile_and_run()

    @unittest.skipUnless(shutil.which("clang++"), "clang++ required")
    def test_owner_holster_gate_matches_build_timebase(self):
        for prediction in (0, 1):
            self.compile_and_run(r'''
            for(float mapTime:{0.0f,100.0f,86400.0f}){
                CSvenShockRifle candidate;CBasePlayer owner;setupBeam(candidate,owner);
                globals.time=mapTime;candidate.Holster();
                assert(owner.m_flNextAttack==UTIL_WeaponTimeBase()+0.5f);
                assert(owner.m_flNextAttack-(CLIENT_WEAPONS?0.0f:mapTime)==0.5f);
                globals.time=100;
            }
            ''', prediction=prediction)

    def compile_and_run(self, extra_cases="", prediction=0):
        header = (SOURCE / "dlls/cbase.h").read_text()
        start = header.index("class EHANDLE\n")
        handles = header[start:header.index("\n};", start) + 3] + "\n"
        base = (SOURCE / "dlls/cbase.cpp").read_text()
        for signature in ("edict_t *EHANDLE::Get(", "edict_t *EHANDLE::Set(",
                          "EHANDLE::operator CBaseEntity *()", "CBaseEntity *EHANDLE::operator = (",
                          "EHANDLE::operator int ()", "CBaseEntity * EHANDLE::operator -> ()"):
            handles += function(base, signature) + "\n"
        valid = function((SOURCE / "dlls/util.cpp").read_text(), "BOOL UTIL_IsValidEntity(")
        timebase = function((SOURCE / "dlls/util.cpp").read_text(), "float UTIL_WeaponTimeBase(")
        core = (SOURCE / "dlls/sven_shockrifle.cpp").read_text()
        core += "\n" + (SOURCE / "dlls/sven_shockrifle_attack.cpp").read_text()
        core += "\n" + (SOURCE / "dlls/sven_shockrifle_drop.cpp").read_text()
        core = "\n".join(line for line in core.splitlines() if not line.startswith("#include"))
        actual_header = (SOURCE / "dlls/sven_shockrifle.h").read_text()
        fixture = (ROOT / "scripts/tests/fixtures/sven_shock_weapon.cpp").read_text()
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            (folder / "test.cpp").write_text(fixture.replace("ACTUAL_HANDLES", handles)
                                              .replace("ACTUAL_VALID", valid)
                                              .replace("ACTUAL_HEADER", actual_header)
                                              .replace("ACTUAL_TIMEBASE", timebase)
                                              .replace("ACTUAL_CORE", core)
                                              .replace("ACTUAL_BEAM_CASES", extra_cases))
            subprocess.run(["clang++", "-std=c++14", "-fsanitize=address,undefined",
                            "-fno-sanitize-recover=all", "-Wno-invalid-offsetof",
                            f"-DCLIENT_WEAPONS={prediction}", str(folder / "test.cpp"), "-o", str(folder / "test")], check=True)
            subprocess.run([str(folder / "test")], check=True)

    @unittest.skipUnless(shutil.which("clang++") and importlib.util.find_spec("unicorn") and
                         all((ROOT / "steam-refs/sven" / name).is_file() for name in ("server.so", "server.dll")),
                         "Optional pinned originals, Unicorn and clang++ required")
    def test_secondary_entry_matches_both_originals_at_controlled_arc_boundaries(self):
        oracle = arcs_native.ShockArcsNative("runTest")
        cases = oracle.run_entries(consume_deadline=101)
        checks = []
        for case in cases:
            if case["water"] and 0 < case["reserve"] <= 5:
                continue
            lines = ["{ CSvenShockRifle candidate; CBasePlayer owner; setupBeam(candidate,owner);",
                     f"candidate.m_iBeamState={case['state']};",
                     f"owner.m_rgAmmo[3]={case['reserve']}; owner.pev->flags={16 if case['water'] else 0};",
                     "owner.m_iWeaponVolume=0; candidate.pev->dmgtime=0;",
                     "int beforeMuzzles=muzzleStarts, beforeEmpty=emptySounds; beamSounds.clear();",
                     "candidate.SecondaryAttack();",
                     f"assert(owner.m_rgAmmo[3]=={case['remaining']});",
                     f"assert(candidate.m_iBeamState=={case['state_after']});",
                     f"assert(owner.m_iWeaponVolume=={case['volume']});",
                     f"assert(std::fabs(candidate.m_flNextConsume-{case['consume_deadline']})<0.0001);",
                     f"assert(std::fabs(candidate.pev->dmgtime-{case['damage_deadline']})<0.0001);",
                     f"assert(muzzleStarts-beforeMuzzles=={case['calls'].count('create')});",
                     f"assert(emptySounds-beforeEmpty=={case['calls'].count('empty')});",
                     f"assert(beamEnds.size()=={4 if 'arcs' in case['calls'] else 0});",
                     "assert(!candidate.m_fSecondaryActive&&!candidate.m_fBeamActive);"]
            sounds = [call for call in case["calls"] if call.endswith(".wav")]
            if "stop" in case["calls"]:
                sounds.append("weapons/lhit_end.wav")
            lines += [f"assert(beamSounds.size()=={len(sounds)});"]
            for index, sound in enumerate(sounds):
                lines.append(f'assert(beamSounds[{index}]=="{sound}");')
            lines.append("}")
            checks.append("\n".join(lines))
        self.compile_and_run("\n".join(checks))

    @unittest.skipUnless(shutil.which("clang++") and importlib.util.find_spec("unicorn") and
                         all((ROOT / "steam-refs/sven" / name).is_file() for name in ("server.so", "server.dll")),
                         "Optional pinned originals, Unicorn and clang++ required")
    def test_actual_beams_match_both_native_damage_armor_and_selection_oracles(self):
        oracle = arcs_native.ShockArcsNative("runTest")
        cases = [
            {"hits": [None] * 4, "consume_deadline": 100},
            {"hits": [0, None, None, None]},
            {"hits": [0, 0, None, None]},
            {"hits": [0] * 4},
            {"hits": [0, 1, 2, 3], "override": 100},
            {"hits": [0, 1, None, None], "fractions": [0.1, 0.5, 1, 1], "movement": [0, 4, 0, 0]},
            {"hits": [0, 1, None, None], "fractions": [0.1, 0.5, 1, 1], "movement": [0, 5, 0, 0]},
            {"hits": [0, 1, None, None], "fractions": [0.1, 0.5, 1, 1], "movement": [4, 4, 0, 0]},
            {"hits": [0, 1, None, None], "fractions": [0.8, 0.1, 1, 1], "movement": [0] * 4},
            {"hits": [None, None, None, 3], "movement": [0] * 4},
            {"hits": [0, None, None, None], "damageable": [0, 1, 1, 1]},
            {"hits": [0, None, None, None], "allsolid": [True, False, False, False]},
            {"hits": [0] * 4, "allsolid": [False, True, False, False]},
            {"hits": [0] * 4, "damage_deadline": 100, "consume_deadline": 100},
            {"hits": [0] * 4, "damage_deadline": 101},
            {"hits": [0] * 4, "friendly": True},
            {"hits": [0, None, None, None], "friendly": True, "armor": 99},
            {"hits": [0, None, None, None], "friendly": True, "armor": 101},
            {"hits": [0, None, None, None], "friendly": True, "alive": False},
            {"hits": [0, None, None, None], "friendly": True, "relationship": 0},
            {"hits": [0, None, None, None], "friendly": True, "relationship": 1},
        ]
        checks = []
        for case in cases:
            linux = oracle.run_arcs(**case)
            windows = oracle.run_arcs(binary="server.dll", **case)
            for key in ("damage", "effects", "calls", "damage_deadline", "consume_deadline", "armor"):
                self.assertEqual(linux[key], windows[key], (case, key))
            lines = ["{ CSvenShockRifle candidate; CBasePlayer owner; CBaseEntity targets[4]; setupBeam(candidate,owner);"]
            lines += [f"candidate.pev->dmgtime={case.get('damage_deadline', 99)};",
                      f"candidate.m_flNextConsume={case.get('consume_deadline', 101)};",
                      f"candidate.m_flDamageOverride={case.get('override', 0)};",
                      f"relationship={case.get('relationship', -1)};"]
            for index in range(4):
                lines += [f"targets[{index}].pev->movetype={case.get('movement', [4] * 4)[index]};",
                          f"targets[{index}].pev->takedamage={case.get('damageable', [1] * 4)[index]};",
                          f"targets[{index}].pev->armorvalue={case.get('armor', 90)};",
                          f"targets[{index}].targetPlayer={int(case.get('friendly', False))};",
                          f"targets[{index}].targetAlive={int(case.get('alive', True))};"]
                hit = case["hits"][index]
                if hit is not None:
                    lines.append(f"hitBeam({index},targets[{hit}]);")
                fraction = case.get("fractions", [0.25 if hit is not None else 1 for hit in case["hits"]])[index]
                lines += [f"beamResults[{index}].flFraction={fraction};",
                          f"beamResults[{index}].fAllSolid={int(case.get('allsolid', [False] * 4)[index])};"]
            lines += ["candidate.FireBeam({100,200,300});",
                      f"assert(beamDamage.size()=={len(linux['damage'])});",
                      f"assert(areaStrengths.size()=={len(linux['effects'])});",
                      f"assert(applyCalls=={linux['calls'].count('apply')});",
                      f"assert(clearCalls=={linux['calls'].count('clear')});"]
            for index, (target, damage) in enumerate(linux["damage"]):
                lines += [f"assert(beamVictims[{index}]==&targets[{target}]);",
                          f"assert(std::fabs(beamDamage[{index}]-{damage})<0.0001);"]
            for index, strength in enumerate(linux["effects"]):
                lines.append(f"assert(std::fabs(areaStrengths[{index}]-{strength})<0.0001);")
            for index, armor in enumerate(linux["armor"]):
                lines.append(f"assert(std::fabs(targets[{index}].pev->armorvalue-{armor})<0.0001);")
            lines += [f"assert(std::fabs(candidate.pev->dmgtime-{linux['damage_deadline']})<0.0001);",
                      f"assert(std::fabs(candidate.m_flNextConsume-{linux['consume_deadline']})<0.0001);", "}"]
            checks.append("\n".join(lines))
        tie = {"hits": [0, 1, None, None], "fractions": [2e-8, 1e-8, 1, 1]}
        linux = oracle.run_arcs(**tie)
        windows = oracle.run_arcs(binary="server.dll", **tie)
        self.assertEqual(linux["damage"], [(0, 2), (1, 6)])
        self.assertEqual(windows["damage"], [(0, 6), (1, 2)])
        checks.append("""{
            CSvenShockRifle candidate; CBasePlayer owner; CBaseEntity targets[2]; setupBeam(candidate,owner);
            hitBeam(0,targets[0],2e-8f); hitBeam(1,targets[1],1e-8f);
            candidate.FireBeam({100,200,300});
            assert(beamDamage==std::vector<float>({6,2}));
        }""")
        self.compile_and_run("\n".join(checks))
