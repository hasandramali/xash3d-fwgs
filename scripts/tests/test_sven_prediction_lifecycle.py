from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from test_sven_server_foundations import ROOT, SOURCE, function


class PredictionLifecycle(unittest.TestCase):
    def test_reset_is_connection_scoped_and_optional(self):
        parser = (ROOT / "engine/client/parse/cl_parse.c").read_text()
        server = function(parser, "static void CL_ParseServerData(")
        self.assertLess(server.index("pfnResetWeaponPrediction();"), server.index("pfnVidInit();"))
        self.assertIn("s_predictions[prediction].used = true", server)
        exports = (ROOT / "engine/client/dll_int/cl_game.c").read_text()
        self.assertIn('{ "HUD_ResetWeaponPrediction", (void **)&clgame.dllFuncs.pfnResetWeaponPrediction }', exports)
        source = (SOURCE / "cl_dll/hl/hl_weapons.cpp").read_text()
        video = function(source, "void HUD_ClientWeaponsVidInit(")
        self.assertNotIn("s_bPredictionReset", video)
        self.assertNotIn("g_bSvenLocalWeapons", video)
        reset = function(source, 'extern "C" void DLLEXPORT HUD_ResetWeaponPrediction(')
        self.assertIn("s_bPredictionReset = 1", reset)
        self.assertIn("player.m_pActiveItem = NULL", reset)

    @unittest.skipUnless(shutil.which("clang++"), "clang++ required")
    def test_actual_initializer_rebuilds_every_session_but_not_video_refresh(self):
        source = (SOURCE / "cl_dll/hl/hl_weapons.cpp").read_text()
        actual = function(source, "void HUD_PrepEntity(")
        actual += "\n" + function(source, "void HUD_ClientWeaponsVidInit(")
        actual += "\n" + function(source, 'extern "C" void DLLEXPORT HUD_ResetWeaponPrediction(')
        actual += "\n" + function(source, "void HUD_InitClientWeapons(")
        actual += "\n" + function((SOURCE / "cl_dll/hl/sven_weapons.cpp").read_text(), "void SvenWeapons_Prepare(")
        actual += "\n" + function(source, "BOOL CBasePlayerWeapon::DefaultReload(")
        actual += "\n" + function((SOURCE / "dlls/glock.cpp").read_text(), "void CGlock::Reload(")
        fixture = (ROOT / "scripts/tests/fixtures/sven_prediction_lifecycle.cpp").read_text()
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            (folder / "test.cpp").write_text(fixture.replace("ACTUAL_METHODS", actual))
            subprocess.run(["clang++", "-std=c++14", "-fsanitize=address,undefined",
                            "-fno-sanitize-recover=all", "-I", str(SOURCE / "cl_dll"),
                            str(folder / "test.cpp"), "-o", str(folder / "test")], check=True)
            subprocess.run([str(folder / "test")], check=True)
