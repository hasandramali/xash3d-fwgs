#include <cassert>
#include <cmath>
#include <climits>
#include <limits>
#include <initializer_list>
#include <functional>
#define BOOL int
#define TRUE 1
#define FALSE 0
#define FL_KILLME (1<<30)
using ULONG=unsigned long;
enum {DMG_BULLET=2,DMG_CLUB=128,DMG_NEVERGIB=4096,DMG_ALWAYSGIB=8192,
      BULLET_NONE=0,BULLET_PLAYER_9MM=1,BULLET_PLAYER_MP5=2,BULLET_PLAYER_357=3,
      BULLET_PLAYER_BUCKSHOT=4,BULLET_PLAYER_EAGLE=9,BULLET_PLAYER_SNIPER=10,BULLET_PLAYER_556=11,BULLET_PLAYER_UZI=12,dont_ignore_monsters=0,DECAL_GLASSBREAK1=10};
struct Vector {
    float x,y,z;
    Vector(float first=0,float second=0,float third=0):x(first),y(second),z(third){}
    Vector operator+(Vector value)const{return Vector(x+value.x,y+value.y,z+value.z);}
    Vector operator*(float value)const{return Vector(x*value,y*value,z*value);}
};
Vector operator*(float value,Vector vector){return vector*value;}
class CBaseEntity;
class CBaseMonster;
struct edict_t;
struct Vars {float max_health=100;int rendermode=0,flags=0;edict_t *entity=nullptr;};
using entvars_t=Vars;
struct edict_t {int serialnumber=1;bool free=false;Vars v;void *pvPrivateData=nullptr;};
static edict_t *worldEdict=nullptr;
edict_t *INDEXENT(int index){assert(index==0);return worldEdict;}
struct TraceResult {float flFraction=0.5f;edict_t *pHit=nullptr;Vector vecEndPos;};
struct Globals {Vector v_right=Vector(0,1,0),v_up=Vector(0,0,1);} globals,*gpGlobals=&globals;
struct Skill {float plrDmg9MM=8,plrDmgMP5=12,plrDmgBuckshot=9,plrDmg357=66;} gSkillData;
struct {float value=100;} sk_plr_762_bullet;
struct {float value=25;} sk_556_bullet;
struct MultiDamage {int type=0;} gMultiDamage;
int applied=0,sounds=0,decals=0,bubbles=0;
void ClearMultiDamage(){gMultiDamage.type=0;}
void ApplyMultiDamage(Vars *,Vars *){++applied;}
float UTIL_SharedRandomFloat(int,float,float){return 0;}
int RANDOM_LONG(int low,int){return low;}
class CBaseEntity {
public:
    edict_t entity; Vars *pev=&entity.v;
    int hits=0,flags=0;float damage=0;
    std::function<void(TraceResult *)> attackHook;
    CBaseEntity(){entity.v.entity=&entity;entity.pvPrivateData=this;}
    virtual ~CBaseEntity(){}
    virtual CBaseMonster *MyMonsterPointer(){return nullptr;}
    static CBaseEntity *Instance(edict_t *entity){if(!entity)entity=worldEdict;return entity?(CBaseEntity *)entity->pvPrivateData:nullptr;}
    void TraceAttack(Vars *,float value,Vector,TraceResult *trace,int type){++hits;damage=value;flags=type;auto action=attackHook;if(action)action(trace);}
    Vector FireBulletsPlayer(ULONG,Vector,Vector,Vector,float,int,int,int,Vars *,int);
};
class CBaseMonster: public CBaseEntity {
public:
    int m_iMaxHealth=0;
    CBaseMonster *MyMonsterPointer(){return this;}
    void CaptureMaxHealth();
};
CBaseEntity *target=nullptr;
#define ENT(variables) ((variables)->entity)
#define VARS(entity) (&(entity)->v)
#define FNullEnt(entity) (!(entity))
static float traceFraction=.5f;
static std::function<void(TraceResult *)> soundHook;
void UTIL_TraceLine(Vector,Vector end,int,edict_t *,TraceResult *trace){trace->flFraction=traceFraction;trace->pHit=target?&target->entity:nullptr;trace->vecEndPos=end;}
void TEXTURETYPE_PlaySound(TraceResult *trace,Vector,Vector,int){++sounds;if(soundHook)soundHook(trace);}
void DecalGunshot(TraceResult *,int){++decals;}
void UTIL_DecalTrace(TraceResult *,int){++decals;}
void UTIL_BubbleTrail(Vector,Vector,int){++bubbles;}
ACTUAL_HANDLES
ACTUAL_METHODS
int main(){
    CBaseMonster monster;
    for(float health : {0.0f,-1.0f,0.5f,37.75f,100.0f,2147483648.0f,
                        std::numeric_limits<float>::infinity(),std::numeric_limits<float>::quiet_NaN()}){
        monster.pev->max_health=health;monster.CaptureMaxHealth();
        int expected=!std::isfinite(health)||health<1 ? 100 : (double)health>INT_MAX ? INT_MAX : (int)health;
        assert(monster.m_iMaxHealth==expected);
    }
    CBaseEntity shooter,brush;
    for(int maximum : {25,100,250}){
        monster.pev->max_health=maximum;monster.CaptureMaxHealth();
        monster.pev->max_health=5;
        for(int bullet : {BULLET_PLAYER_9MM,BULLET_PLAYER_MP5,BULLET_PLAYER_357,BULLET_PLAYER_EAGLE,BULLET_PLAYER_BUCKSHOT,BULLET_PLAYER_SNIPER,BULLET_PLAYER_556}){
            for(int amount : {1,16,17,maximum-1,maximum,maximum+1}){
                for(bool livingTarget : {false,true}){
                    target=livingTarget ? (CBaseEntity *)&monster : &brush;
                    int before=target->hits;
                    shooter.FireBulletsPlayer(1,Vector(),Vector(1,0,0),Vector(),1024,bullet,0,amount,nullptr,17);
                    assert(target->hits==before+1 && target->damage==amount);
                    int extra=bullet==BULLET_PLAYER_BUCKSHOT || bullet==BULLET_PLAYER_SNIPER || bullet==BULLET_PLAYER_556 ? SVEN_BUCKSHOT_DAMAGE_FLAG : 0;
                    int base=bullet==BULLET_PLAYER_SNIPER ? 1<<24 : DMG_BULLET;
                    assert(target->flags==(base|extra|((livingTarget && amount>=maximum)?DMG_ALWAYSGIB:DMG_NEVERGIB)));
                }
            }
        }
    }
    target=&monster;
    for(int amount : {0,-1}){
        shooter.FireBulletsPlayer(1,Vector(),Vector(1,0,0),Vector(),1024,BULLET_PLAYER_357,0,amount,nullptr,17);
        assert(monster.damage==66 && monster.flags==DMG_BULLET);
        shooter.FireBulletsPlayer(1,Vector(),Vector(1,0,0),Vector(),1024,BULLET_PLAYER_9MM,0,amount,nullptr,17);
        assert(monster.damage==8 && monster.flags==DMG_BULLET);
        shooter.FireBulletsPlayer(1,Vector(),Vector(1,0,0),Vector(),1024,BULLET_PLAYER_MP5,0,amount,nullptr,17);
        assert(monster.damage==12 && monster.flags==DMG_BULLET);
        shooter.FireBulletsPlayer(1,Vector(),Vector(1,0,0),Vector(),1024,BULLET_PLAYER_BUCKSHOT,0,amount,nullptr,17);
        assert(monster.damage==9 && monster.flags==(DMG_BULLET|SVEN_BUCKSHOT_DAMAGE_FLAG));
    }
    shooter.FireBulletsPlayer(1,Vector(),Vector(1,0,0),Vector(),1024,BULLET_PLAYER_EAGLE,0,0,nullptr,17);
    assert(monster.damage==44 && monster.flags==DMG_BULLET);
    shooter.FireBulletsPlayer(1,Vector(),Vector(1,0,0),Vector(),1024,BULLET_PLAYER_556,2,0,nullptr,17);
    assert(monster.damage==25 && monster.flags==DMG_BULLET);
    shooter.FireBulletsPlayer(1,Vector(),Vector(1,0,0),Vector(),1024,BULLET_PLAYER_SNIPER,2,0,nullptr,17);
    assert(monster.damage==100 && monster.flags==(1<<24));
    shooter.FireBulletsPlayer(1,Vector(),Vector(1,0,0),Vector(),1024,BULLET_PLAYER_SNIPER,2,250,nullptr,17);
    assert(monster.damage==250 && monster.flags==((1<<24)|SVEN_BUCKSHOT_DAMAGE_FLAG|DMG_ALWAYSGIB));
    shooter.FireBulletsPlayer(1,Vector(),Vector(1,0,0),Vector(),1024,BULLET_PLAYER_SNIPER,2,10,nullptr,17);
    assert(monster.damage==10 && monster.flags==((1<<24)|SVEN_BUCKSHOT_DAMAGE_FLAG|DMG_NEVERGIB));
    shooter.FireBulletsPlayer(1,Vector(),Vector(1,0,0),Vector(),1024,BULLET_PLAYER_BUCKSHOT,0,17,nullptr,17);
    assert(monster.damage==17 && monster.flags==(DMG_BULLET|DMG_NEVERGIB|SVEN_BUCKSHOT_DAMAGE_FLAG));
    for(int amount : {0,1,17,100,10000}){
        shooter.FireBulletsPlayer(1,Vector(),Vector(1,0,0),Vector(),1024,BULLET_PLAYER_UZI,2,amount,nullptr,17);
        assert(monster.damage==amount && monster.flags==DMG_BULLET);
    }
    assert(SvenBulletDamageType(nullptr,100)==(DMG_BULLET|DMG_NEVERGIB));
    monster.m_iMaxHealth=0;
    assert(SvenBulletDamageType(&monster,99)==(DMG_BULLET|DMG_NEVERGIB));
    assert(SvenBulletDamageType(&monster,100)==(DMG_BULLET|DMG_ALWAYSGIB));
    assert(applied==bubbles && sounds==decals && sounds>0);
    auto shoot=[&](int bullet,int amount){shooter.FireBulletsPlayer(1,Vector(),Vector(1,0,0),Vector(),1024,bullet,0,amount,nullptr,17);};
    for(int bullet : {BULLET_PLAYER_9MM,BULLET_NONE}){
        for(int mode=0;mode<7;++mode){
            CBaseEntity victim,replacement;
            victim.pev->rendermode=1;target=&victim;
            int beforeSounds=sounds,beforeDecals=decals,beforeBubbles=bubbles,beforeApplied=applied;
            victim.attackHook=[&](TraceResult *trace){
                switch(mode){
                    case 0:victim.entity.free=true;break;
                    case 1:victim.pev->flags|=FL_KILLME;break;
                    case 2:++victim.entity.serialnumber;break;
                    case 3:victim.entity.pvPrivateData=nullptr;break;
                    case 4:victim.entity.pvPrivateData=&replacement;break;
                    case 5:trace->pHit=&replacement.entity;break;
                    case 6:trace->pHit=nullptr;break;
                }
            };
            shoot(bullet,bullet==BULLET_NONE?0:20);
            assert(victim.hits==1 && sounds==beforeSounds && decals==beforeDecals);
            assert(bubbles==beforeBubbles+1 && applied==beforeApplied+1);
        }
        CBaseEntity victim;target=&victim;victim.pev->rendermode=1;
        int beforeSounds=sounds,beforeDecals=decals;
        soundHook=[&](TraceResult *){++victim.entity.serialnumber;};
        shoot(bullet,bullet==BULLET_NONE?0:20);
        soundHook={};assert(sounds==beforeSounds+1 && decals==beforeDecals);
    }
    for(int mode=0;mode<3;++mode){
        CBaseEntity invalid;target=&invalid;
        if(mode==0)invalid.entity.free=true;
        if(mode==1)invalid.entity.pvPrivateData=nullptr;
        if(mode==2)invalid.pev->flags=FL_KILLME;
        int beforeSounds=sounds,beforeDecals=decals;
        shoot(BULLET_PLAYER_9MM,20);
        assert(invalid.hits==0 && sounds==beforeSounds && decals==beforeDecals);
    }
    target=nullptr;int beforeSounds=sounds,beforeDecals=decals;
    shoot(BULLET_PLAYER_9MM,20);
    assert(sounds==beforeSounds && decals==beforeDecals);
    CBaseEntity world;worldEdict=&world.entity;
    shoot(BULLET_PLAYER_9MM,20);
    assert(world.hits==1 && sounds==beforeSounds+1 && decals==beforeDecals+1);
    target=&world;traceFraction=1;
    shoot(BULLET_PLAYER_9MM,20);assert(world.hits==1);
    traceFraction=.5f;worldEdict=nullptr;target=nullptr;
    CBaseEntity firstPellet,secondPellet;
    target=&firstPellet;
    firstPellet.attackHook=[&](TraceResult *){firstPellet.entity.free=true;target=&secondPellet;};
    beforeSounds=sounds;beforeDecals=decals;int beforeBubbles=bubbles,beforeApplied=applied;
    shooter.FireBulletsPlayer(2,Vector(),Vector(1,0,0),Vector(),1024,BULLET_PLAYER_9MM,0,20,nullptr,17);
    assert(firstPellet.hits==1 && secondPellet.hits==1);
    assert(sounds==beforeSounds+1 && decals==beforeDecals+1 && bubbles==beforeBubbles+2 && applied==beforeApplied+1);
}
