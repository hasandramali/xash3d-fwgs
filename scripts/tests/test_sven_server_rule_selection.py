import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from test_sven_server_foundations import SOURCE, SNAPSHOT, function


class RuleSelection(unittest.TestCase):
    def test_reference_factory_and_delay_default(self):
        data = json.loads(SNAPSHOT.read_text())
        self.assertEqual(data["cvar_samples"][0]["name"], "mp_respawndelay")
        self.assertEqual(data["cvar_samples"][0]["default"], "6")
        factory = "\n".join(data["wire_writers"]["GameRulesFactory"]["instructions"])
        self.assertIn("calll\t*0x104f9d6c", factory)
        self.assertIn("calll\t*0x104f9d70", factory)
        self.assertIn("calll\t0x101ded10", factory)

    @unittest.skipUnless(shutil.which("clang++"), "clang++ required for rules fixture")
    def test_actual_selection_and_mode_queries(self):
        rules = (SOURCE / "dlls/gamerules.cpp").read_text()
        multiplayer = (SOURCE / "dlls/multiplay_gamerules.cpp").read_text()
        fixture = r'''
#include <assert.h>
#include <stdio.h>
#include <string.h>
#define BOOL int
#define TRUE 1
#define FALSE 0
static struct { float deathmatch=0,coop=0; } globals;
static auto gpGlobals=&globals;
static struct { float value=0; } teamplay,sv_busters;
static int g_teamplay,commands,executions;
static bool configCoop;
static void Command(const char *command) { assert(!strcmp(command,"exec game.cfg\n")); commands++; }
static void Execute() { assert(commands==executions+1); executions++; if(configCoop) gpGlobals->coop=1; }
#define SERVER_COMMAND(command) Command(command)
#define SERVER_EXECUTE() Execute()
struct CGameRules { virtual ~CGameRules() {} virtual int Kind() const=0; };
struct CHalfLifeRules : CGameRules { int Kind() const override { return 1; } };
struct CHalfLifeMultiplay : CGameRules {
    int Kind() const override { return 2; }
    BOOL IsMultiplayer(); BOOL IsDeathmatch(); BOOL IsCoOp();
};
struct CHalfLifeTeamplay : CHalfLifeMultiplay { int Kind() const override { return 3; } };
struct CMultiplayBusters : CHalfLifeMultiplay { int Kind() const override { return 4; } };
'''
        fixture += "\n".join([
            function(rules, "CGameRules *InstallGameRules("),
            function(multiplayer, "BOOL CHalfLifeMultiplay::IsMultiplayer("),
            function(multiplayer, "BOOL CHalfLifeMultiplay::IsDeathmatch("),
            function(multiplayer, "BOOL CHalfLifeMultiplay::IsCoOp("),
        ])
        fixture += r'''
static void Check(float coop,float deathmatch,float team,float busters,int kind) {
    globals.coop=coop; globals.deathmatch=deathmatch;
    teamplay.value=team; sv_busters.value=busters;
    CGameRules *rules=InstallGameRules(); assert(rules->Kind()==kind);
    assert(g_teamplay==(kind==3));
    if(kind!=1) {
        auto multiplayer=static_cast<CHalfLifeMultiplay *>(rules);
        assert(multiplayer->IsMultiplayer());
        assert(multiplayer->IsCoOp()==(globals.coop!=0));
        assert(multiplayer->IsDeathmatch());
    }
    delete rules;
}
int main() {
    Check(0,0,0,0,1); Check(0,1,0,0,2); Check(0,2,0,0,2);
    Check(0,1,1,0,3); Check(0,1,0,1,4);
    Check(1,0,0,0,2); Check(1,1,1,1,2); Check(1,0,1,1,2);
    configCoop=true; Check(0,0,0,0,2);
    assert(commands==executions && commands==9);
    puts("Rules: config before selection, coop precedence, consistent queries and legacy modes passed.");
}
'''
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "rules.cpp"
            executable = Path(directory) / "rules"
            source.write_text(fixture)
            subprocess.run(["clang++", "-std=c++11", "-Wall", "-Wextra", "-Werror",
                            "-fsanitize=undefined,address", str(source), "-o", str(executable)], check=True)
            subprocess.run([str(executable)], check=True)


if __name__ == "__main__":
    unittest.main()
