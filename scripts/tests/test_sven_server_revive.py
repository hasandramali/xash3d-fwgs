import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from test_sven_server_foundations import SOURCE, SNAPSHOT, function


class Revive(unittest.TestCase):
    def test_reference_player_revival_contract(self):
        data = json.loads(SNAPSHOT.read_text())
        contract = data["medkit_contract"]["player_revive"]
        self.assertEqual(contract["eligibility"], "0x10205c70")
        self.assertEqual(contract["schedule"], "0x101dc2d0")
        self.assertEqual(contract["completion"], "0x101f8830")
        self.assertEqual(contract["restore_life"], "0x101f8b80")
        self.assertEqual(contract["range"], 16)
        self.assertEqual(contract["search_radius"], 64)
        self.assertEqual(contract["charge_seconds"], 2)
        self.assertEqual(contract["delay_seconds"], 0.5)
        self.assertEqual(contract["health_fraction"], 0.5)
        writer = "\n".join(data["wire_writers"]["PlayerReviveLife"]["instructions"])
        self.assertIn("movl\t$0x3, 0x10c(%eax)", writer)
        self.assertIn("movl\t$0x3, 0x108(%eax)", writer)
        self.assertIn("movl\t$0x0, 0x170(%eax)", writer)
        player = (SOURCE / "dlls/player.cpp").read_text()
        for signature in ("void CBasePlayer::Spawn(", "void CBasePlayer::Killed("):
            self.assertIn("m_fRevivePending = FALSE;", function(player, signature))
        self.assertIn("ProcessRevival()", function(player, "void CBasePlayer::PlayerDeathThink("))
        for field in ("m_fRevivePending, FIELD_BOOLEAN", "m_flReviveStarted, FIELD_TIME"):
            self.assertIn(field, player)
        source = (SOURCE / "dlls/sven_revive.cpp").read_text()
        self.assertNotIn("Spawn(", source)
        self.assertNotIn("GiveNamedItem", source)
        self.assertNotIn("RemoveAllItems", source)

    @unittest.skipUnless(shutil.which("clang++"), "clang++ required")
    def test_actual_player_revive_state_machine(self):
        source = (SOURCE / "dlls/sven_revive.cpp").read_text()
        source = "\n".join(line for line in source.splitlines() if not line.startswith("#include"))
        fixture = r'''
#include <cassert>
#include <cmath>
#include <cstring>
#include <algorithm>
#define BOOL int
#define DLL_GLOBAL
#define TRUE 1
#define FALSE 0
#define Q_min(first,second) std::min(first,second)
#define Q_max(first,second) std::max(first,second)
enum {DEAD_NO=0,DEAD_DYING=1,DEAD_DEAD=2,DEAD_RESPAWNABLE=3};
enum {FL_KILLME=1,FL_SPECTATOR=2,FL_PROXY=4,FL_CLIENT=8,FL_DUCKING=16};
enum {EF_NODRAW=128,EF_NOINTERP=32,PFLAG_OBSERVER=32,PFLAG_DUCKING=8};
enum {DAMAGE_AIM=2,SOLID_SLIDEBOX=3,MOVETYPE_WALK=3,TRAIN_NEW=192,TRAIN_OFF=0,ACT_IDLE=0};
enum {dont_ignore_monsters=0,human_hull=1,head_hull=3};
struct Vector {
    float x,y,z;
    Vector(float first=0,float second=0,float third=0):x(first),y(second),z(third){}
};
const Vector g_vecZero, VEC_VIEW(0,0,28), VEC_DUCK_VIEW(0,0,12);
const Vector VEC_HULL_MIN(-16,-16,-36),VEC_HULL_MAX(16,16,36);
const Vector VEC_DUCK_HULL_MIN(-16,-16,-18),VEC_DUCK_HULL_MAX(16,16,18);
struct {float time=10;} globals,*gpGlobals=&globals;
int g_fGameOver=0;
struct Rules {bool coop=true;bool IsCoOp(){return coop;}} rules,*g_pGameRules=&rules;
struct Entvars {
    float health=0,max_health=200,armorvalue=73,nextthink=11;
    float frags=9,air_finished=0,dmg=0,dmg_take=0,dmg_save=0,friction=0,framerate=0,frame=0,fov=30;
    int deadflag=DEAD_DEAD,flags=FL_CLIENT,effects=EF_NOINTERP,modelindex=1;
    int takedamage=0,solid=0,movetype=0,fixangle=0,iuser1=0,iuser2=0,iuser3=0,iuser4=0,sequence=0;
    Vector origin,velocity,basevelocity,avelocity,punchangle,view_ofs,angles;
};
struct Entity {bool valid=true;unsigned serial=1;};
bool UTIL_IsValidEntity(Entity *entity){return entity && entity->valid;}
class CBaseEntity : public Entity {};
class EHANDLE {
    CBaseEntity *entity=nullptr;unsigned serial=0;
public:
    EHANDLE &operator=(CBaseEntity *value){entity=value;serial=value->serial;return *this;}
    Entity *Get(){return entity && entity->valid && entity->serial==serial ? entity : nullptr;}
    operator CBaseEntity*(){return Get()?entity:nullptr;}
};
struct Item {int deployments=0;void Deploy(){deployments++;}};
class CBasePlayer : public CBaseEntity {
public:
    Entvars vars,*pev=&vars;
    bool m_fRevivePending=false,m_fRespawnReadyMessage=true,m_fInitHUD=false,m_fWeapon=true;
    bool m_fDeathInventoryProcessed=false;
    bool m_fNotRevivable=false;
    int m_pfnThink=1,m_afPhysicsFlags=0,m_iFOV=30,m_iHideHUD=255,m_iTrain=7;
    int m_bitsDamageType=123,m_iClientHealth=0,m_iClientBattery=0,m_iClientFOV=30,m_iClientHideHUD=255;
    int m_Activity=0,m_IdealActivity=0,m_iDeaths=7;
    unsigned char m_rgbTimeBasedDamage[8]={};
    float m_flReviveStarted=0,m_flTimeOfLastDeath=8,m_flFallVelocity=100;
    float m_flNextReviveAttempt=0;
    float m_flRespawnTimer=2,m_fDeadTime=8,m_flNextAttack=99;
    CBasePlayer *m_hObserverTarget=nullptr,*m_pTank=nullptr;
    Item *m_pActiveItem=nullptr,*m_pClientActiveItem=nullptr;
    int IsObserver(){return pev->iuser1;}
    Entity *edict(){return this;}
    template<typename Callback>void SetThink(Callback){m_pfnThink=0;}
    int LookupActivity(int){return 2;}
    void ResetSequenceInfo(){}
    BOOL RevivalStateValid(); BOOL CanBeRevived(); BOOL BeginRevival();
    BOOL ProcessRevival(); BOOL CompleteRevival();
};
float UTIL_WeaponTimeBase(){return 0;}
struct TraceResult {bool fStartSolid=false,fAllSolid=false;};
bool standingBlocked=false,duckBlocked=false;
int traces=0,links=0,views=0,invalidateAt=0,killAt=0;
CBasePlayer *current=nullptr;
void Invalidate(int point){
    if(invalidateAt==point)current->serial++;
    if(killAt==point){current->pev->health=0;current->pev->deadflag=DEAD_DYING;}
}
void UTIL_TraceHull(Vector,Vector,int,int hull,Entity*,TraceResult *trace){
    traces++;trace->fStartSolid=trace->fAllSolid=hull==human_hull?standingBlocked:duckBlocked;
    Invalidate(1);
}
void UTIL_SetSize(Entvars*,Vector,Vector){links++;Invalidate(2);}
void UTIL_SetOrigin(Entvars*,Vector){links++;Invalidate(3);}
void SetView(Entity *owner,Entity *target){assert(owner==target);views++;Invalidate(4);}
#define SET_VIEW(owner,target) SetView(owner,target)
'''
        cases = r'''
int main(){
    CBasePlayer player;current=&player;Item item;player.m_pActiveItem=&item;
    player.m_rgbTimeBasedDamage[0]=5;player.pev->origin=Vector(100,200,300);
    assert(player.CanBeRevived() && player.BeginRevival() && !player.CanBeRevived());
    assert(!player.BeginRevival()); globals.time=10.49f;assert(player.ProcessRevival());
    assert(player.pev->deadflag==DEAD_DEAD && traces==0);
    globals.time=10.5f;assert(player.ProcessRevival());
    assert(player.pev->health==100 && player.pev->max_health==200 && player.pev->armorvalue==73);
    assert(player.pev->deadflag==DEAD_NO && player.pev->solid==3 && player.pev->movetype==3 && player.pev->takedamage==2);
    assert(player.pev->origin.x==100 && player.pev->origin.y==200 && player.pev->origin.z==300);
    assert(player.pev->view_ofs.z==28 && player.pev->flags==FL_CLIENT && player.pev->fov==0);
    assert(player.m_iDeaths==7 && player.pev->frags==9 && player.m_pActiveItem==&item && item.deployments==1);
    assert(player.m_fInitHUD && player.m_iClientHealth==-1 && !player.m_fWeapon);
    assert(player.m_flNextAttack==0 && player.m_rgbTimeBasedDamage[0]==0 && player.pev->air_finished==22.5f);
    assert(!player.m_fRevivePending && player.pev->nextthink==-1 && !player.m_pfnThink);
    assert(!player.ProcessRevival() && !player.CanBeRevived());
    for(int variant=0;variant<12;variant++){
        CBasePlayer rejected;current=&rejected;
        if(variant==0)rejected.pev->effects|=EF_NODRAW;
        if(variant==1)rejected.pev->modelindex=0;
        if(variant==2)rejected.pev->iuser1=1;
        if(variant==3)rejected.pev->max_health=NAN;
        if(variant==4)rejected.pev->flags|=FL_KILLME;
        if(variant==5)rejected.m_pfnThink=0;
        if(variant==6)rejected.m_afPhysicsFlags=PFLAG_OBSERVER;
        if(variant==7)rejected.pev->origin.x=INFINITY;
        if(variant==8)rules.coop=false;
        if(variant==9)rejected.pev->flags=0;
        if(variant==10)g_fGameOver=1;
        if(variant==11)rejected.m_fNotRevivable=true;
        assert(!rejected.CanBeRevived() && !rejected.BeginRevival());rules.coop=true;g_fGameOver=0;
    }
    for(int mode=0;mode<2;mode++){
        CBasePlayer body;current=&body;standingBlocked=true;duckBlocked=mode==1;
        globals.time=20;assert(body.BeginRevival());globals.time=20.5f;assert(body.ProcessRevival());
        if(mode==0)assert(body.pev->health==100 && body.pev->view_ofs.z==12 && (body.pev->flags&FL_DUCKING));
        else{
            assert(body.pev->health==0 && body.m_fRevivePending);
            const int attempts=traces;
            for(int repeat=0;repeat<200;repeat++)assert(body.ProcessRevival());
            assert(traces==attempts);
            globals.time=20.59f;assert(body.ProcessRevival());assert(traces==attempts);
            globals.time=20.61f;assert(body.ProcessRevival());assert(traces==attempts+2);
            globals.time=24.01f;
            assert(!body.ProcessRevival() && !body.m_fRevivePending && body.pev->health==0);
        }
    }
    standingBlocked=duckBlocked=false;
    for(int point=1;point<=4;point++){
        CBasePlayer body;current=&body;body.m_pActiveItem=&item;
        globals.time=30;assert(body.BeginRevival());globals.time=30.5f;invalidateAt=point;
        const int before=item.deployments;assert(body.ProcessRevival());
        assert(item.deployments==before);
        if(point==1)assert(body.pev->health==0);
        invalidateAt=0;
    }
    for(int point=2;point<=4;point++){
        CBasePlayer body;current=&body;body.m_pActiveItem=&item;
        globals.time=35;assert(body.BeginRevival());globals.time=35.5f;killAt=point;
        const int before=item.deployments;assert(body.ProcessRevival());
        assert(item.deployments==before && body.pev->deadflag==DEAD_DYING);killAt=0;
    }
    CBasePlayer invalid;current=&invalid;globals.time=40;assert(invalid.BeginRevival());
    globals.time=39;assert(!invalid.ProcessRevival() && !invalid.m_fRevivePending);
    globals.time=40;assert(invalid.BeginRevival());invalid.pev->deadflag=DEAD_NO;
    assert(!invalid.ProcessRevival() && !invalid.m_fRevivePending);
}
'''
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary)
            (path / "revive.cpp").write_text(fixture + source + cases)
            subprocess.run(["clang++", "-std=c++11", "-fsanitize=undefined", "-fno-sanitize-recover=all",
                            str(path / "revive.cpp"), "-o", str(path / "revive")], check=True,
                           capture_output=True, text=True)
            subprocess.run([str(path / "revive")], check=True, capture_output=True, text=True)
