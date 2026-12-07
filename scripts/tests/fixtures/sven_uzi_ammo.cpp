#include <cassert>
#include <cstring>
#include <string>
#include <vector>
#include <memory>
#include <functional>
#include <algorithm>
#define BOOL int
#define TRUE 1
#define FALSE 0
#define FL_KILLME (1<<30)
#define CHAN_ITEM 3
#define ATTN_NORM 0.8f
#define _9MM_MAX_CARRY 250
#define STRING(value) (value)
#define LINK_ENTITY_TO_CLASS(...)
#define GET_PRIVATE(entry) ((entry)->pvPrivateData)
class CBaseEntity;
struct edict_t;
struct entvars_t {int flags=0;const char *model=nullptr;edict_t *home=nullptr;};
struct edict_t {int free=0,serialnumber=1;CBaseEntity *pvPrivateData=nullptr;entvars_t v;};
std::vector<std::unique_ptr<edict_t>> arena;
#define ENT(vars) ((vars)->home)
class CBaseEntity {
public:
    edict_t *entry;entvars_t *pev;
    CBaseEntity(){arena.emplace_back(new edict_t);entry=arena.back().get();entry->pvPrivateData=this;pev=&entry->v;pev->home=entry;}
    virtual ~CBaseEntity(){entry->free=1;entry->pvPrivateData=nullptr;entry->serialnumber++;}
    edict_t *edict(){return entry;}
    virtual bool IsPlayer(){return false;}
};
ACTUAL_HANDLES
int grants=0,sounds=0,baseSpawns=0;
edict_t *soundEntity=nullptr;
std::function<void()> grantHook;
class CBasePlayer : public CBaseEntity {
public:
    int ammo=0;
    bool IsPlayer()override{return true;}
    int GiveAmmo(int amount,const char *name,int maximum){
        assert(amount==32 && !std::strcmp(name,"9mm") && maximum==250);grants++;
        if(ammo>=maximum)return -1;ammo=std::min(ammo+amount,maximum);
        if(grantHook)grantHook();return 1;
    }
};
class CBasePlayerAmmo : public CBaseEntity {public:void Spawn(){baseSpawns++;}};
std::vector<std::string> models;
void PRECACHE_MODEL(const char *name){models.emplace_back(name);}
void PRECACHE_SOUND(const char *name){assert(!std::strcmp(name,"items/9mmclip1.wav"));}
void SET_MODEL(edict_t *entry,const char *name){entry->v.model=name;}
void EMIT_SOUND(edict_t *entry,int channel,const char *name,float volume,float attenuation){
    assert(!entry->free && channel==CHAN_ITEM && volume==1 && attenuation==0.8f);
    assert(!std::strcmp(name,"items/9mmclip1.wav"));soundEntity=entry;sounds++;
}
ACTUAL_VALIDATION
ACTUAL_AMMO
int main(){
    CSvenUziAmmo ammo;CBasePlayer player;CBaseEntity other;
    assert(!std::strcmp(ammo.Model(),"models/w_uzi_clip.mdl"));ammo.Spawn();
    assert(baseSpawns==1 && models.back()=="models/w_uzi_clip.mdl");
    assert(!ammo.AddAmmo(nullptr) && !ammo.AddAmmo(&other) && grants==0);
    for(int count=1;count<=7;++count){assert(ammo.AddAmmo(&player));assert(player.ammo==count*32);}
    assert(soundEntity==ammo.edict());assert(ammo.AddAmmo(&player) && player.ammo==250);
    int before=sounds;assert(!ammo.AddAmmo(&player) && sounds==before && player.ammo==250);
    for(int count=0;count<100;++count)assert(!ammo.AddAmmo(&player));assert(sounds==before);
    player.ammo=249;assert(ammo.AddAmmo(&player) && player.ammo==250);
    ammo.pev->model="models/map_override.mdl";ammo.Spawn();assert(models.back()=="models/map_override.mdl");
    {
        CSvenUziAmmo *temporary=new CSvenUziAmmo;player.ammo=0;before=sounds;
        grantHook=[&](){delete temporary;temporary=nullptr;};assert(temporary->AddAmmo(&player));
        assert(!temporary && player.ammo==32 && sounds==before);grantHook=nullptr;
    }
    {
        CSvenUziAmmo temporary;player.ammo=0;before=sounds;
        grantHook=[&](){temporary.entry->serialnumber++;};assert(temporary.AddAmmo(&player));
        assert(sounds==before);grantHook=nullptr;
    }
}
