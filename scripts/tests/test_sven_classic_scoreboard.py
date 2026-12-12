from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from test_sven_server_foundations import ROOT, SOURCE, function


class ClassicScoreboard(unittest.TestCase):
    def test_badge_decoder_and_rendering_are_removed(self):
        for path in ("engine/common/sven_badges.c", "common/sven_badges.h"):
            self.assertFalse((ROOT / path).exists())
        for path in ("cl_dll/sven_badges.cpp", "cl_dll/sven_badges.h", "common/sven_badges.h"):
            self.assertFalse((SOURCE / path).exists())
        panel = (SOURCE / "cl_dll/vgui_ScorePanel.cpp").read_text()
        self.assertNotIn("m_PrivilegeIcons", panel)
        self.assertNotIn("COLUMN_PRIVILEGE", panel)
        self.assertNotIn("COLUMN_SERVEROP", panel)
        self.assertNotIn("SvenBadge", (ROOT / "engine/common/system.c").read_text())
        self.assertNotIn("sven_badges", (SOURCE / "cl_dll/CMakeLists.txt").read_text())
        ammo = (SOURCE / "cl_dll/ammo.cpp").read_text()
        self.assertIn("HOOK_MESSAGE( ClExtrasInfo )", ammo)

    @unittest.skipUnless(shutil.which("clang++"), "clang++ required")
    def test_scoreinfo_wire_fields_remain_compatible_without_badges(self):
        hud = (SOURCE / "cl_dll/hud.h").read_text()
        start = hud.index("struct extra_player_info_t\n")
        extra = hud[start:hud.index("\n};", start) + 3]
        viewport = (SOURCE / "cl_dll/vgui_TeamFortressViewport.cpp").read_text()
        scoreboard = (SOURCE / "cl_dll/scoreboard.cpp").read_text()
        ammo = (SOURCE / "cl_dll/ammo.cpp").read_text()
        methods = function(viewport, "int TeamFortressViewport::MsgFunc_ScoreInfo(")
        methods += "\n" + function(scoreboard, "int CHudScoreboard::MsgFunc_ScoreInfo(")
        methods += "\n" + function(ammo, "int CHudAmmo::MsgFunc_ClExtrasInfo(")
        fixture = (ROOT / "scripts/tests/fixtures/sven_classic_scoreboard.cpp").read_text()
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            source = directory / "scoreboard.cpp"
            executable = directory / "scoreboard"
            source.write_text(fixture.replace("ACTUAL_EXTRA", extra).replace("ACTUAL_METHODS", methods))
            subprocess.run(["clang++", "-std=c++14", "-fsanitize=address,undefined",
                            "-fno-sanitize-recover=all", str(source), "-o", str(executable)], check=True)
            subprocess.run([str(executable)], check=True)
