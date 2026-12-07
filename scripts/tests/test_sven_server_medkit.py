import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from test_sven_server_foundations import SOURCE, SNAPSHOT, function


class Medkit(unittest.TestCase):
    def test_reference_forgiveness_is_not_poison(self):
        data = json.loads(SNAPSHOT.read_text())
        contract = data["medkit_contract"]["forgiveness"]
        self.assertEqual(contract["required_memory_bit"], 1)
        self.assertEqual(contract["cleared_memory_bits"], [1, 4])
        self.assertEqual(contract["saved_fields"]["m_afMemory"]["offset_i386"], "0x46c")
        self.assertEqual(contract["saved_fields"]["m_hEnemy"]["offset_i386"], "0x1f0")
        self.assertEqual(contract["saved_fields"]["m_hOldEnemy"]["count"], 4)
        instructions = "\n".join(data["wire_writers"]["MedkitForgiveness"]["instructions"])
        self.assertIn("testb\t$0x1, 0x46c(%eax)", instructions)
        self.assertIn("andl\t$-0x6, 0x46c(%eax)", instructions)
        helper = function((SOURCE / "dlls/monsters.cpp").read_text(), "void CBaseMonster::MedicForgetProvocation(")
        self.assertNotIn("m_bitsDamageType", helper)
        self.assertNotIn("m_rgbTimeBasedDamage", helper)

    def test_reference_heal_and_regeneration(self):
        data = json.loads(SNAPSHOT.read_text())
        contract = data["medkit_contract"]
        self.assertEqual(contract["skill_cvar"], "sk_plr_HpMedic")
        self.assertEqual(contract["skill_default"], "0")
        self.assertEqual(contract["points_cvar"], "mp_disable_medkit_points")
        self.assertEqual(contract["entrypoints"]["Deploy"], "0x101c64e0")
        self.assertEqual(contract["entrypoints"]["AddToPlayer"], "0x101c58c0")
        self.assertEqual(contract["primary_range"], 32)
        for actual, expected in zip(contract["regeneration_rates"], [0.5, 0.2]):
            self.assertAlmostEqual(actual, expected)
        self.assertEqual(contract["regeneration_threshold"], 1.5)
        self.assertAlmostEqual(contract["points_per_health"], 0.1)
        self.assertEqual(contract["self_heal_ratio"], 0.25)
        writers = data["wire_writers"]
        primary = "\n".join(writers["MedkitPrimary"]["instructions"])
        self.assertIn("pushl\t$0x2000000", primary)
        self.assertIn("pushl\t$0x3", primary)
        regeneration = "\n".join(writers["MedkitRegenerate"]["instructions"])
        self.assertIn("pushl\t$0x5", regeneration)
        self.assertIn("pushl\t$0x64", regeneration)
        precache = (SOURCE / "dlls/weapons.cpp").read_text()
        self.assertIn('UTIL_PrecacheOtherWeapon( "weapon_medkit" )', precache)
        self.assertIn('UTIL_PrecacheOther( "ammo_medkit" )', precache)
        self.assertIn('sven_medkit.cpp', (SOURCE / "dlls/CMakeLists.txt").read_text())

    @unittest.skipUnless(shutil.which("clang++"), "clang++ required")
    def test_actual_medkit_with_engine_fixture(self):
        source = (SOURCE / "dlls/sven_medkit.cpp").read_text()
        source = "\n".join(line for line in source.splitlines() if not line.startswith("#include"))
        source = function((SOURCE / "dlls/monsters.cpp").read_text(),
                          "void CBaseMonster::MedicForgetProvocation(") + "\n" + source
        fixture = r'''
#include <cassert>
#include <cmath>
#include <cstring>
#include <algorithm>
#include <climits>
#define BOOL int
#define TRUE 1
#define FALSE 0
#define EXPORT
#define WEAPON_MEDKIT 18
#define WEAPON_NOCLIP -1
#define MAX_AMMO_SLOTS 32
#define MAX_OLD_ENEMIES 4
#define bits_MEMORY_PROVOKED 1
#define bits_MEMORY_SUSPICIOUS 4
#define Q_max std::max
#define LINK_ENTITY_TO_CLASS(name, type)
#define DEFINE_FIELD(type, member, kind) {0}
#define IMPLEMENT_SAVERESTORE(type, base) int type::Save(CSave&){return 1;} int type::Restore(CRestore&){return 1;}
#define PRECACHE_MODEL(name) ((void)0)
#define PRECACHE_SOUND(name) ((void)0)
#define ENT(pev) (pev)
#define STRING(value) (value)
#define SET_MODEL(entity, name) ((entity)->model = (name))
#define MESSAGE_BEGIN(...) ((void)0)
#define WRITE_SHORT(value) (pickupId = (value))
#define MESSAGE_END() ((void)0)
#define EMIT_SOUND(...) (++sounds)
#define ALERT(...) (++diagnostics)
#define CVAR_GET_FLOAT(name) (!strcmp(name, "sk_plr_HpMedic") ? medicSkill : disablePoints)
#define CVAR_GET_POINTER(name) (&classicCvar)
#define RANDOM_FLOAT(low, high) 0.25f
struct CSave{}; struct CRestore{}; struct TYPEDESCRIPTION{int dummy;};
struct Vector {
    float x=0, y=0, z=0;
    Vector(float first=0,float second=0,float third=0):x(first),y(second),z(third){}
    Vector operator+(Vector other) const {return {x+other.x,y+other.y,z+other.z};}
    Vector operator-(Vector other) const {return {x-other.x,y-other.y,z-other.z};}
    Vector operator*(float scale) const {return {x*scale,y*scale,z*scale};}
    float Length() const {return std::sqrt(x*x+y*y+z*z);}
};
struct {float time=0; int maxClients=2,maxEntities=32; Vector v_forward={1,0,0};} globals, *gpGlobals=&globals;
struct cvar_t {float value=0;} classicCvar;
float medicSkill=20, disablePoints=0;
int sounds=0, diagnostics=0, pickupId=0;
const int dont_ignore_monsters=0, head_hull=3, PLAYER_ATTACK1=1;
struct entvars_t {float health=100,max_health=100,frags=0,nextthink=0; int weaponmodel=0; void *owner=nullptr;
    const char *classname="weapon_medkit", *model=nullptr; Vector v_angle,origin; float frame=0;};
class CBaseEntity {
public:
    entvars_t vars; entvars_t *pev=&vars;
    bool valid=true, player=false, monster=false, bsp=false;
    bool monsterRevivePending=false;
    int m_afMemory=0;
    CBaseEntity *m_hEnemy=nullptr,*m_hOldEnemy[MAX_OLD_ENEMIES]={};
    bool HasMemory(int bits){return m_afMemory&bits;}
    void Forget(int bits){m_afMemory&=~bits;}
    void MedicForgetProvocation();
    bool CanBeginMonsterRevival(){return valid && monster && pev->health<=0 && !monsterRevivePending;}
    bool BeginMonsterRevival(){if(!CanBeginMonsterRevival())return false;monsterRevivePending=true;return true;}
    int relationship=0, healingBits=0;
    virtual ~CBaseEntity()=default;
    virtual int GiveAmmo(int,const char*,int){return -1;}
    virtual int TakeHealth(float amount,int bits){healingBits=bits;if(amount<=0 || pev->health>=pev->max_health)return 0;pev->health=std::min(pev->health+amount,pev->max_health);return 1;}
    int IsPlayer(){return player;}
    bool IsAlive(){return pev->health>0;}
    bool IsBSPModel(){return bsp;}
    CBaseEntity *MyMonsterPointer(){return monster?this:nullptr;}
    CBaseEntity *edict(){return this;}
    Vector Center(){return pev->origin;}
    static CBaseEntity *Instance(CBaseEntity *entity){return entity;}
    template<typename Callback> void SetThink(Callback){}
};
using CBaseMonster=CBaseEntity;
bool UTIL_IsValidEntity(CBaseEntity *entity){return entity && entity->valid;}
class EHANDLE {
    CBaseEntity *entity=nullptr;
public:
    EHANDLE &operator=(CBaseEntity *value){entity=value;return *this;}
    CBaseEntity *Get(){return UTIL_IsValidEntity(entity)?entity:nullptr;}
    operator CBaseEntity*(){return Get();}
};
struct ItemInfo {const char *pszName,*pszAmmo1,*pszAmmo2;int iMaxAmmo1,iMaxAmmo2,iMaxClip,iSlot,iPosition,iId,iFlags,iWeight;};
class CBasePlayerWeapon;
class CBasePlayer : public CBaseEntity {
public:
    int m_rgAmmo[MAX_AMMO_SLOTS]={},m_iWeaponVolume=0;
    float m_flNextAttack=0;
    CBasePlayerWeapon *m_pActiveItem=nullptr;
    bool pending=false;
    CBasePlayer(){player=true;}
    bool CanBeRevived(){return valid && pev->health<=0 && !pending;}
    bool BeginRevival(){if(!CanBeRevived())return false;pending=true;return true;}
    Vector GetGunPosition(){return {};}
    int IRelationship(CBaseEntity *target){return target->relationship;}
    int TakeHealthWithLimit(float amount){return TakeHealth(amount,0);}
    void SetAnimation(int){}
    int GiveAmmo(int count,const char *name,int maximum) override {
        assert(!strcmp(name,"health"));
        if(m_rgAmmo[1]>=maximum)return -1;
        m_rgAmmo[1]=std::min(maximum,m_rgAmmo[1]+count); return 1;
    }
};
class CBasePlayerWeapon : public CBaseEntity {
public:
    CBasePlayer *m_pPlayer=nullptr;
    int m_iId=0,m_iClip=0,m_iDefaultAmmo=0,m_iPrimaryAmmoType=1,lastAnim=-1;
    float m_flNextPrimaryAttack=0,m_flNextSecondaryAttack=0,m_flTimeWeaponIdle=0;
    int AddToPlayer(CBasePlayer *owner){m_pPlayer=owner;return 1;}
    void AttachToPlayer(CBasePlayer *owner){m_pPlayer=owner;pev->owner=owner;}
    int DefaultDeploy(const char*,const char*,int anim,const char*){lastAnim=anim;return 1;}
    void FallInit(){}
    void SendWeaponAnim(int anim){lastAnim=anim;}
    void Holster(int){}
};
class CBasePlayerAmmo : public CBaseEntity {public:void Spawn(){}};
struct TraceResult {float flFraction=1;CBaseEntity *pHit=nullptr;Vector vecEndPos;};
CBaseEntity *lineTarget=nullptr,*hullTarget=nullptr;
CBasePlayer *players[3]={};
CBaseEntity *UTIL_PlayerByIndex(int index){return players[index];}
CBaseEntity *extraCorpse=nullptr;
CBaseEntity *UTIL_FindEntityInSphere(CBaseEntity *previous,Vector,float){
    CBaseEntity *list[]={players[1],players[2],extraCorpse};
    int start=0;
    if(previous){while(start<3 && list[start]!=previous)start++;start++;}
    while(start<3 && !list[start])start++;
    return start<3?list[start]:nullptr;
}
float UTIL_WeaponTimeBase(){return 0;}
float distance=0;
void UTIL_MakeVectors(Vector){}
void UTIL_TraceLine(Vector,Vector end,int,CBaseEntity*,TraceResult *trace){distance=end.x;trace->vecEndPos=end;trace->pHit=lineTarget;trace->flFraction=lineTarget?0.5f:1;}
void UTIL_TraceHull(Vector,Vector end,int,int hull,CBaseEntity*,TraceResult *trace){assert(hull==3);trace->vecEndPos=end;trace->pHit=hullTarget;trace->flFraction=hullTarget?0.5f:1;}
'''
        cases = r'''
int main(){
    CSvenMedkit weapon; CBasePlayer owner,target;
    weapon.Spawn(); ItemInfo info{}; weapon.GetItemInfo(&info);
    assert(info.iId==18 && info.iSlot==0 && info.iPosition==2 && info.iFlags==128);
    assert(info.iWeight==-5 && info.iMaxAmmo1==100 && !strcmp(info.pszAmmo1,"health"));
    assert(!info.pszAmmo2 && info.iMaxClip==-1 && weapon.m_iDefaultAmmo==50);
    assert(weapon.AddToPlayer(&owner) && pickupId==18);
    assert(!weapon.UseDecrement() && weapon.CanDeploy() && weapon.IsUseable());
    weapon.AttachToPlayer(&owner); owner.m_pActiveItem=&weapon;
    assert(weapon.Deploy() && weapon.lastAnim==5);
    weapon.Holster(); assert(owner.m_flNextAttack==0.5f && owner.pev->weaponmodel==0);
    owner.m_rgAmmo[1]=50; owner.pev->health=50; target.pev->health=60;
    lineTarget=&target; weapon.PrimaryAttack();
    assert(distance==32 && target.pev->health==80 && owner.pev->health==55);
    assert(owner.m_rgAmmo[1]==30 && owner.pev->frags==2 && weapon.lastAnim==3);
    assert(weapon.m_flNextPrimaryAttack==0.5f && owner.m_iWeaponVolume==128);
    target.pev->health=99.5f; disablePoints=1; weapon.PrimaryAttack();
    assert(target.pev->health==100 && owner.m_rgAmmo[1]==30 && owner.pev->frags==2);
    target.pev->health=10; target.relationship=2; weapon.PrimaryAttack();
    assert(target.pev->health==10 && owner.m_rgAmmo[1]==30);
    target.relationship=0; owner.m_rgAmmo[1]=3; weapon.PrimaryAttack();
    assert(target.pev->health==13 && owner.m_rgAmmo[1]==0);
    weapon.PrimaryAttack(); assert(target.pev->health==13);
    owner.m_rgAmmo[1]=50; target.pev->health=0; weapon.PrimaryAttack();
    assert(target.pev->health==0 && owner.m_rgAmmo[1]==50);
    target.pev->health=10; medicSkill=NAN; weapon.PrimaryAttack();
    assert(target.pev->health==10); medicSkill=0; weapon.PrimaryAttack(); assert(target.pev->health==10);
    medicSkill=20; lineTarget=nullptr; hullTarget=&target; weapon.PrimaryAttack();
    assert(target.pev->health==30);
    CBaseEntity npc; npc.monster=true; npc.pev->health=10; hullTarget=&npc;
    weapon.PrimaryAttack(); assert(npc.pev->health==30 && npc.healingBits==(1<<25));
    weapon.m_iPrimaryAmmoType=MAX_AMMO_SLOTS; weapon.PrimaryAttack(); assert(npc.pev->health==30);
    weapon.m_iPrimaryAmmoType=1; medicSkill=INFINITY; weapon.PrimaryAttack(); assert(npc.pev->health==30);
    medicSkill=1e30f; owner.m_rgAmmo[1]=INT_MAX; npc.pev->health=10; npc.pev->max_health=1e30f;
    weapon.PrimaryAttack(); assert(owner.m_rgAmmo[1]==INT_MAX-100);
    owner.m_rgAmmo[1]=0; weapon.AttachToPlayer(&owner);
    globals.time=3.01f; weapon.Regenerate(); assert(owner.m_rgAmmo[1]==5);
    owner.m_pActiveItem=nullptr; globals.time+=7.51f; weapon.Regenerate(); assert(owner.m_rgAmmo[1]==10);
    globals.time+=100; weapon.Regenerate(); assert(owner.m_rgAmmo[1]==15);
    owner.m_rgAmmo[1]=99; globals.time+=8; weapon.Regenerate(); assert(owner.m_rgAmmo[1]==100);
    owner.pev->health=0; globals.time+=8; weapon.Regenerate(); assert(owner.m_rgAmmo[1]==100 && weapon.pev->nextthink>globals.time);
    owner.pev->health=50; owner.m_rgAmmo[1]=0; weapon.AttachToPlayer(&owner);
    weapon.pev->owner=nullptr; globals.time+=8; weapon.Regenerate(); assert(owner.m_rgAmmo[1]==0);
    weapon.AttachToPlayer(&owner); owner.valid=false; weapon.PrimaryAttack(); weapon.Regenerate(); assert(owner.m_rgAmmo[1]==0);
    owner.valid=true; CSvenMedkitAmmo ammo; assert(ammo.AddAmmo(&owner)); assert(owner.m_rgAmmo[1]==10);
    owner.m_rgAmmo[1]=100; assert(!ammo.AddAmmo(&owner));
    players[1]=&owner; players[2]=&target;
    globals.time=1000; owner.m_pActiveItem=&weapon; target.pev->health=0;
    target.pev->origin=Vector(16,0,0); lineTarget=nullptr; hullTarget=nullptr; disablePoints=0;
    weapon.SecondaryAttack(); assert(weapon.lastAnim==2 && weapon.pev->frame==1 && owner.m_rgAmmo[1]==100 && !target.pending);
    globals.time=1002; weapon.SecondaryAttack(); assert(!target.pending);
    globals.time=1002.01f; weapon.SecondaryAttack();
    assert(target.pending && owner.m_rgAmmo[1]==50 && weapon.lastAnim==3 && owner.pev->frags==7);
    weapon.SecondaryAttack(); assert(owner.m_rgAmmo[1]==50);
    target.pending=false; globals.time=1010; owner.m_rgAmmo[1]=100;
    weapon.SecondaryAttack(); weapon.WeaponIdle(); globals.time+=3;
    weapon.SecondaryAttack(); assert(!target.pending && weapon.pev->frame==1);
    weapon.Holster(); assert(owner.m_flNextAttack==0.5f);
    globals.time+=3; weapon.SecondaryAttack(); assert(!target.pending && owner.m_rgAmmo[1]==100);
    owner.m_rgAmmo[1]=49; weapon.SecondaryAttack(); assert(weapon.pev->frame==0 && !target.pending);
    owner.m_rgAmmo[1]=100; globals.time+=3; weapon.SecondaryAttack();
    target.pev->origin=Vector(1000,0,0); globals.time+=3; weapon.SecondaryAttack();
    assert(!target.pending && owner.m_rgAmmo[1]==100 && weapon.pev->frame==0);
    target.pev->origin=Vector(16,0,0); lineTarget=&npc;
    weapon.SecondaryAttack(); assert(!target.pending && weapon.pev->frame==0);
    lineTarget=nullptr;players[2]=nullptr;
    CBaseEntity corpse;corpse.monster=true;corpse.pev->health=0;corpse.pev->origin=Vector(16,0,0);
    extraCorpse=&corpse;globals.time+=3;weapon.SecondaryAttack();
    const float previousScore=owner.pev->frags;
    globals.time+=2.01f;weapon.SecondaryAttack();
    assert(corpse.monsterRevivePending && owner.m_rgAmmo[1]==50 && owner.pev->frags==previousScore);
    CBaseEntity angry;angry.monster=true;angry.relationship=2;angry.m_afMemory=1|4|8;
    angry.m_hEnemy=&owner;angry.m_hOldEnemy[0]=&owner;angry.m_hOldEnemy[3]=&target;
    lineTarget=&angry;owner.m_rgAmmo[1]=0;disablePoints=0;
    weapon.PrimaryAttack();
    assert(angry.m_afMemory==8 && !angry.m_hEnemy && !angry.m_hOldEnemy[0] && !angry.m_hOldEnemy[3]);
    assert(owner.m_rgAmmo[1]==0 && owner.pev->frags==previousScore && angry.pev->health==100);
    angry.m_afMemory=1;angry.pev->health=110;owner.m_rgAmmo[1]=10;weapon.PrimaryAttack();
    assert(angry.pev->health==110 && owner.m_rgAmmo[1]==10 && !angry.m_afMemory);
    angry.pev->health=80;angry.m_afMemory=4;weapon.PrimaryAttack();
    assert(angry.pev->health==80 && angry.m_afMemory==4 && owner.m_rgAmmo[1]==10);
    angry.m_afMemory=1;weapon.PrimaryAttack();
    assert(angry.pev->health==90 && !angry.m_afMemory && owner.m_rgAmmo[1]==0);
    assert(diagnostics==0);
}
'''
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary)
            (path / "medkit.cpp").write_text(fixture + source + cases)
            subprocess.run(["clang++", "-std=c++11", "-fsanitize=undefined", "-fno-sanitize-recover=all",
                            str(path / "medkit.cpp"), "-o", str(path / "medkit")], check=True,
                           capture_output=True, text=True)
            subprocess.run([str(path / "medkit")], check=True, capture_output=True, text=True)
