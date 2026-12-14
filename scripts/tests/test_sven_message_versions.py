from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from test_sven_server_foundations import ROOT, SOURCE, function


class SvenMessageVersions(unittest.TestCase):
    @unittest.skipUnless(shutil.which("clang++"), "clang++ required")
    def test_wire_profiles_registration_and_camera_restore(self):
        game = (ROOT / "engine/client/dll_int/cl_game.c").read_text()
        parser = (ROOT / "engine/client/parse/cl_parse.c").read_text()
        methods = "static qboolean svenLegacyMessages;\n"
        for signature in ("void CL_ResetSvenMessageProfile(", "void CL_SetSvenServerBanner(",
                          "int CL_SvenUserMessageSize(", "static void CL_ClearUserMessage(",
                          "void CL_LinkUserMessage("):
            methods += function(game, signature) + "\n"
        start = game.index("static const struct { const char *name; int number; int size; } svenUsrMsgs[]")
        methods += game[start:game.index("\n};", start) + 3] + "\n"
        methods += function(game, "void CL_RestoreSvenUserMessages(") + "\n"
        methods += function(parser, "static void CL_RegisterUserMessage(") + "\n"
        methods += function(parser, "static void CL_ParseViewEntity(") + "\n"
        ammo = (SOURCE / "cl_dll/ammo.cpp").read_text()
        methods += function(ammo, "int CHudAmmo::MsgFunc_HideHUD(") + "\n"
        start = parser.index("\n\tiSize = clgame.msg[i].size;", parser.index("void CL_ParseUserMessage("))
        end = parser.index("\n\tif( cl_trace_messages.value )", start)
        methods += ("void ReadPayload(sizebuf_t *msg, int i, byte *output)\n{\n"
                    "byte pbuf[MAX_USERMSG_LENGTH] = {}; int iSize; qboolean variableSize;\n"
                    + parser[start:end] + "\nmemcpy(output, pbuf, sizeof(pbuf));\n}\n")
        fixture = (ROOT / "scripts/tests/fixtures/sven_message_versions.cpp").read_text()
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            source = directory / "versions.cpp"
            executable = directory / "versions"
            source.write_text(fixture.replace("ACTUAL_METHODS", methods))
            subprocess.run(["clang++", "-std=c++14", "-Wno-writable-strings",
                            "-fsanitize=address,undefined", "-fno-sanitize-recover=all",
                            str(source), "-o", str(executable)], check=True)
            subprocess.run([str(executable)], check=True)

    def test_profile_lifetime_and_server_registration_routing(self):
        parser = (ROOT / "engine/client/parse/cl_parse.c").read_text()
        main = (ROOT / "engine/client/cl_main.c").read_text()
        disconnect = function(main, "void CL_Disconnect(")
        self.assertLess(disconnect.index("CL_ResetSvenMessageProfile();"),
                        disconnect.index("if( cls.state == ca_disconnected )"))
        self.assertIn("proto == PROTO_GOLDSRC && cls.signon == 0 && !MSG_CheckOverflow( msg )", parser)
        registration = parser[parser.index("\tcase svc_usermessage:"):]
        registration = registration[:registration.index("\n\tcase ", 1)]
        self.assertIn("CL_RegisterUserMessage( msg, proto );", registration)
        self.assertNotIn("cl_sven_proto", registration)
        self.assertIn('CL_SvenUserMessageSize( "HideHUD", 2 )', parser)
        self.assertIn('CL_SvenUserMessageSize( "ScoreInfo", 20 )', parser)


if __name__ == "__main__":
    unittest.main()
