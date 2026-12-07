#include <cassert>
#include <cmath>
#include <cstddef>
#include <initializer_list>
#include <climits>
#include <limits>
typedef int BOOL;
enum { FALSE=0, TRUE=1, LOUD_GUN_VOLUME=1000, BRIGHT_GUN_FLASH=512,
       EF_MUZZLEFLASH=2, PLAYER_ATTACK1=5, BULLET_PLAYER_357=3,
       FEV_NOTHOST=1, FL_DUCKING=16384, FL_KILLME=1<<30 };
#define FBitSet(value,mask) ((value)&(mask))
#define GET_PRIVATE(entity) ((entity)->pvPrivateData)
struct Vector {
    float x,y,z;
    Vector(float first=0,float second=0,float third=0): x(first),y(second),z(third) {}
    Vector operator+(const Vector &other) const { return Vector(x+other.x,y+other.y,z+other.z); }
    float Length() const { return std::sqrt(x*x+y*y+z*z); }
};
const Vector VECTOR_CONE_1DEGREES(0.01745f,0.01745f,0.01745f), g_vecZero;
const float AUTOAIM_10DEGREES=0.173648f;
struct Vars { int flags=0, effects=0, waterlevel=0; Vector velocity,v_angle,punchangle; };
struct edict_t { bool free=true; int serialnumber=0; void *pvPrivateData=nullptr; Vars v; };
edict_t pool[128];
int used=0;
edict_t *EntityForVars(Vars *vars) {
    for(int index=0;index<used;++index) if(&pool[index].v==vars) return &pool[index];
    return nullptr;
}
#define ENT(value) EntityForVars(value)
class CBaseEntity {
    edict_t *entry;
public:
    Vars *pev;
    CBaseEntity(): entry(&pool[used++]) {
        assert(used<128); entry->free=false; ++entry->serialnumber; entry->pvPrivateData=this;
        pev=&entry->v;
    }
    virtual ~CBaseEntity() { entry->free=true; entry->pvPrivateData=nullptr; }
    edict_t *edict() { return entry; }
};
ACTUAL_HANDLES
struct Globals { float time=1234; } globals, *gpGlobals=&globals;
int g_bSvenLocalWeapons=0;
#define EVENT_SPREAD(value) (g_bSvenLocalWeapons ? 0.0f : (value))
int fired=0, emitted=0, sequence=0, bulletStep=0, eventStep=0;
int eventFlags=0, eventEmpty=0, callback=0;
float eventFirst=0, eventSecond=0;
int expectedDamage=0;
Vector lastSpread;
float UTIL_WeaponTimeBase() { return CLIENT_WEAPONS ? 0 : globals.time; }
float UTIL_SharedRandomFloat(int,float low,float) { return low; }
void UTIL_MakeVectors(Vector) {}
void CaptureEvent(int flags,edict_t *,unsigned short,float,const Vector &,const Vector &,
                  float first,float second,int firstInt,int secondInt,int empty,int last) {
    ++emitted; eventStep=++sequence; eventFlags=flags; eventFirst=first; eventSecond=second; eventEmpty=empty;
    assert(firstInt==0 && secondInt==0 && last==0);
}
#define PLAYBACK_EVENT_FULL(...) CaptureEvent(__VA_ARGS__)
class CBasePlayer : public CBaseEntity {
public:
    int m_iWeaponVolume=0, m_iWeaponFlash=0, m_rgAmmo[2]={0,36}, random_seed=317;
    int animations=0, suitCalls=0;
    Vector GetGunPosition() { return Vector(10,20,30); }
    Vector GetAutoaimVector(float angle) { assert(angle==AUTOAIM_10DEGREES); return Vector(1,0,0); }
    void SetAnimation(int animation) { assert(animation==PLAYER_ATTACK1); ++animations; }
    void SetSuitUpdate(const char *,int,int) { ++suitCalls; }
    Vector FireBulletsPlayer(int,Vector,Vector,Vector,float,int,int,int,Vars *,int);
};
class CPython : public CBaseEntity {
public:
    CBasePlayer *m_pPlayer;
    int m_iClip=2, m_fFireOnEmpty=0, m_iPrimaryAmmoType=1;
    float m_flNextPrimaryAttack=-10, m_flTimeWeaponIdle=-20;
    float m_flDamageOverride=0;
    int dry=0, reloads=0;
    unsigned short m_usFirePython=7;
    void PlayEmptySound() { ++dry; }
    void Reload() { ++reloads; }
    void PrimaryAttack();
};
CPython *active;
Vector CBasePlayer::FireBulletsPlayer(int count,Vector source,Vector aim,Vector spread,float distance,
                                    int bullet,int tracer,int damage,Vars *attacker,int seed) {
    assert(count==1 && source.x==10 && aim.x==1 && distance==8192);
    assert(bullet==BULLET_PLAYER_357 && tracer==0 && damage==expectedDamage && attacker==pev && seed==317);
    ++fired; bulletStep=++sequence; lastSpread=spread;
    if(callback==1) delete active;
    if(callback==2) delete this;
    if(callback==3) active->m_pPlayer=nullptr;
    if(callback==4) ++active->edict()->serialnumber;
    if(callback==5) ++edict()->serialnumber;
    if(callback==6) active->edict()->v.flags|=FL_KILLME;
    if(callback==7) edict()->v.flags|=FL_KILLME;
    return Vector(0.31f,0.17f,0);
}
ACTUAL_METHODS
bool Near(float left,float right) { return std::fabs(left-right)<0.001f; }
int main() {
    CBasePlayer player;
    CPython weapon; weapon.m_pPlayer=&player; active=&weapon;
    for(int stance=0;stance<4;++stance) {
        player.pev->velocity=stance>=2 ? Vector(0,0,1) : Vector();
        player.pev->flags=stance%2 ? FL_DUCKING:0;
        weapon.m_iClip=2; weapon.m_flNextPrimaryAttack=-10;
        int before=fired;
        weapon.PrimaryAttack();
        assert(fired==before+1 && weapon.m_iClip==1 && player.m_rgAmmo[1]==36);
        float cone=CLIENT_DLL ? 0.01745f : (stance>=2 ? 0.0349f : (stance ? 0.01745f : 0.02618f));
        assert(Near(lastSpread.x,cone) && Near(lastSpread.y,cone) && Near(lastSpread.z,cone));
        assert(player.m_iWeaponVolume==(CLIENT_DLL ? 1000 : 1536));
        assert(player.m_iWeaponFlash==512 && (player.pev->effects&EF_MUZZLEFLASH));
        assert(Near(weapon.m_flNextPrimaryAttack,(CLIENT_DLL ? 0:UTIL_WeaponTimeBase())+0.75f));
        assert(Near(weapon.m_flTimeWeaponIdle,UTIL_WeaponTimeBase()+10));
        assert(eventFlags==(CLIENT_WEAPONS ? FEV_NOTHOST:0));
        assert(CLIENT_DLL ? bulletStep<eventStep : eventStep<bulletStep);
        assert(Near(eventFirst,CLIENT_DLL ? 0.31f:0) && Near(eventSecond,CLIENT_DLL ? 0.17f:0));
    }
    g_bSvenLocalWeapons=1;
    weapon.m_iClip=1; player.m_rgAmmo[1]=0;
    weapon.PrimaryAttack();
    assert(eventEmpty==(CLIENT_DLL ? 0:1) && player.suitCalls==1);
    assert(eventFirst==0 && eventSecond==0);
    for(int kind=0;kind<3;++kind) {
        weapon.m_iClip=kind==2 ? 2 : -kind;
        weapon.m_fFireOnEmpty=1; player.pev->waterlevel=kind==2 ? 3:0;
        int bullets=fired, events=emitted, dry=weapon.dry;
        weapon.PrimaryAttack();
        assert(fired==bullets && emitted==events && weapon.dry==dry+1 && weapon.reloads==0);
        assert(Near(weapon.m_flNextPrimaryAttack,UTIL_WeaponTimeBase()+(CLIENT_DLL ? 0.15f:0.75f)));
    }
    player.pev->waterlevel=0; weapon.m_iClip=0; weapon.m_fFireOnEmpty=0;
    weapon.PrimaryAttack(); assert(weapon.reloads==(CLIENT_DLL ? 1:0));
#if !CLIENT_DLL
    for(float damage : {0.0f,0.5f,1.0f,37.75f,-1.0f,2147483520.0f,2147483648.0f,
                        std::numeric_limits<float>::max(),std::numeric_limits<float>::infinity(),
                        -std::numeric_limits<float>::infinity(),std::numeric_limits<float>::quiet_NaN()}) {
        weapon.m_flDamageOverride=damage;
        expectedDamage=std::isfinite(damage) && damage>=1 && (double)damage<=INT_MAX ? (int)damage : 0;
        weapon.m_iClip=2; player.m_rgAmmo[1]=36;
        weapon.PrimaryAttack();
    }
    weapon.m_flDamageOverride=0; expectedDamage=0;
    for(callback=1;callback<=7;++callback) {
        CBasePlayer *owner=new CBasePlayer;
        CPython *item=new CPython; item->m_pPlayer=owner; active=item;
        item->PrimaryAttack();
        if(callback!=1) {
            assert(item->m_flNextPrimaryAttack==-10 && item->m_flTimeWeaponIdle==-20);
            delete item;
        }
        if(callback!=2) delete owner;
    }
#endif
}
