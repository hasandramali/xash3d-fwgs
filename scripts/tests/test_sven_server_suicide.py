from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from test_sven_server_foundations import SOURCE, function


class Suicide(unittest.TestCase):
    @unittest.skipUnless(shutil.which("clang++"), "clang++ required for suicide fixture")
    def test_actual_clientkill_guards_and_cooldown(self):
        client = (SOURCE / "dlls/client.cpp").read_text()
        fixture = r'''
#include <assert.h>
#define GIB_NEVER 1
struct CBaseEntity;
struct entvars_t { float health=100; CBaseEntity *object=nullptr; int deadflag=0,iuser1=0; };
struct edict_t { entvars_t v; };
struct CBaseEntity {
    virtual ~CBaseEntity() {}
    virtual bool IsPlayer() { return false; }
    static CBaseEntity *Instance(entvars_t *variables) { return variables->object; }
};
struct CBasePlayer : CBaseEntity {
    edict_t entity; entvars_t *pev=&entity.v;
    float m_fNextSuicideTime=0;
    int kills=0;
    CBasePlayer() { pev->object=this; }
    bool IsPlayer() override { return true; }
    bool IsAlive() { return pev->health>0 && pev->deadflag==0; }
    bool IsObserver() { return pev->iuser1!=0; }
    void Killed(entvars_t *attacker,int mode) {
        assert(attacker==pev && mode==GIB_NEVER && pev->health==-10);
        kills++; pev->deadflag=1;
    }
};
static struct { float time=100; } globals;
static auto gpGlobals=&globals;
'''
        fixture += function(client, "void ClientKill(")
        fixture += r'''
int main() {
    CBasePlayer player;
    edict_t empty; CBaseEntity npc;
    ClientKill(nullptr); ClientKill(&empty);
    empty.v.object=&npc; ClientKill(&empty);
    player.pev->iuser1=4; ClientKill(&player.entity); assert(player.kills==0 && player.m_fNextSuicideTime==0);
    player.pev->iuser1=0; player.pev->deadflag=1;
    ClientKill(&player.entity); assert(player.kills==0);
    player.pev->deadflag=0; ClientKill(&player.entity);
    assert(player.kills==1 && player.m_fNextSuicideTime==101);
    globals.time=105; ClientKill(&player.entity);
    assert(player.kills==1 && player.m_fNextSuicideTime==101);
    player.pev->health=100; player.pev->deadflag=0; globals.time=100.99f;
    ClientKill(&player.entity); assert(player.kills==1 && player.pev->health==100);
    globals.time=101; ClientKill(&player.entity); assert(player.kills==2 && player.m_fNextSuicideTime==102);
}
'''
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "suicide.cpp"
            executable = Path(directory) / "suicide"
            source.write_text(fixture)
            subprocess.run(["clang++", "-std=c++11", "-fsanitize=address,undefined",
                            "-fno-sanitize-recover=all", str(source), "-o", str(executable)], check=True)
            subprocess.run([str(executable)], check=True)
